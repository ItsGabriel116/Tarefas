"""Troca do ícone do app: escolha pelo tema, troca pelo pyjnius (falso aqui) e o ajuste do projeto Android."""
import os
import sys
import tempfile
import types
import unittest
from unittest import mock

import icone_app

try:
    import tela_base  # precisa do Flet
except ImportError:
    tela_base = None

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(RAIZ, "icones"))
import aplicar_android  # noqa: E402

MANIFESTO = """<manifest xmlns:android="http://schemas.android.com/apk/res/android">
    <application android:label="Lista de tarefas" android:icon="@mipmap/ic_launcher">
        <activity
            android:name=".MainActivity"
            android:exported="true"
            android:launchMode="singleTop">
            <meta-data android:name="io.flutter.embedding.android.NormalTheme" android:resource="@style/NormalTheme"/>
            <intent-filter>
                <action android:name="android.intent.action.VIEW"/>
                <category android:name="android.intent.category.DEFAULT"/>
            </intent-filter>
            <intent-filter>
                <action android:name="android.intent.action.MAIN"/>
                <category android:name="android.intent.category.LAUNCHER"/>
            </intent-filter>
        </activity>
        <receiver android:exported="false" android:name="com.dexterous.flutterlocalnotifications.ScheduledNotificationReceiver"/>
    </application>
</manifest>
"""


@unittest.skipIf(tela_base is None, "sem o Flet")
class EscolhaTests(unittest.TestCase):
    def tearDown(self):
        tela_base.definir_cyberpunk(False)

    def test_padrao_e_escolha_fixa(self):
        self.assertEqual(icone_app.desejado({}), "padrao")
        self.assertEqual(icone_app.desejado({"icone": "halloween"}), "halloween")
        self.assertEqual(icone_app.desejado({"icone": "inventado"}), "padrao")

    def test_automatico_segue_o_tema(self):
        with mock.patch.object(tela_base, "halloween_ativo", return_value=False):
            self.assertEqual(icone_app.desejado({"icone": "auto"}), "padrao")
            tela_base.definir_cyberpunk(True)
            self.assertEqual(icone_app.desejado({"icone": "auto"}), "cyberpunk")
        tela_base.definir_cyberpunk(False)
        with mock.patch.object(tela_base, "halloween_ativo", return_value=True):
            self.assertEqual(icone_app.desejado({"icone": "auto"}), "halloween")


class _PM:
    """PackageManager falso: guarda o estado de cada apelido."""

    def __init__(self, existentes):
        self.estados = {a: 0 for a in existentes}
        self.chamadas = []

    def getComponentEnabledSetting(self, cn):
        if cn.nome not in self.estados:
            raise Exception("componente não existe")
        return self.estados[cn.nome]

    def setComponentEnabledSetting(self, cn, estado, flags):
        self.chamadas.append((cn.nome, estado, flags))
        self.estados[cn.nome] = estado


def _jnius(pm):
    atividade = types.SimpleNamespace(getPackageManager=lambda: pm, getPackageName=lambda: "com.lista")
    classes = {"Host": types.SimpleNamespace(mActivity=atividade),
               "android.content.ComponentName": lambda pacote, nome: types.SimpleNamespace(nome=nome)}
    return types.SimpleNamespace(autoclass=lambda nome: classes[nome])


class TrocaTests(unittest.TestCase):
    def _troca(self, pm):
        with mock.patch.dict(os.environ, {"MAIN_ACTIVITY_HOST_CLASS_NAME": "Host"}), \
                mock.patch.dict(sys.modules, {"jnius": _jnius(pm)}):
            return icone_app.TrocaIcone()

    def test_fora_do_android_fica_indisponivel(self):
        with mock.patch.dict(os.environ, {"MAIN_ACTIVITY_HOST_CLASS_NAME": ""}):
            t = icone_app.TrocaIcone()
        self.assertFalse(t.disponivel)
        self.assertFalse(t.aplicar("cyberpunk"))
        self.assertIsNone(t.atual())

    def test_apk_sem_os_apelidos_fica_indisponivel(self):
        self.assertFalse(self._troca(_PM(["outra.coisa"])).disponivel)

    def test_troca_liga_o_novo_antes_de_desligar_os_outros(self):
        pm = _PM(icone_app.APELIDOS.values())
        t = self._troca(pm)
        self.assertTrue(t.disponivel)
        self.assertEqual(t.atual(), "padrao")  # padrão do manifesto
        self.assertFalse(t.aplicar("padrao"))  # já está
        self.assertTrue(t.aplicar("cyberpunk"))
        self.assertEqual(pm.chamadas[0], ("lista.icone.Cyberpunk", 1, 1))  # ligado primeiro, sem fechar o app
        self.assertEqual(sorted(c[0] for c in pm.chamadas[1:]), ["lista.icone.Halloween", "lista.icone.Padrao"])
        self.assertEqual(t.atual(), "cyberpunk")
        self.assertTrue(t.aplicar("padrao"))
        self.assertEqual(t.atual(), "padrao")


class ProjetoAndroidTests(unittest.TestCase):
    def test_manifesto_ganha_um_apelido_por_icone(self):
        novo = aplicar_android.manifesto(MANIFESTO)
        self.assertEqual(novo.count("android.intent.category.LAUNCHER"), 3)
        atividade = novo[novo.index("<activity\n"):novo.index("</activity>")]
        self.assertNotIn("LAUNCHER", atividade)  # só os apelidos aparecem na gaveta
        self.assertIn("android.intent.action.VIEW", atividade)  # o resto da activity fica
        for nome, apelido in icone_app.APELIDOS.items():
            self.assertIn(f'android:name="{apelido}"', novo)
        self.assertEqual(novo.count('android:targetActivity=".MainActivity"'), 3)
        self.assertEqual(novo.count('android:enabled="true"'), 1)
        self.assertIn('android:icon="@mipmap/ic_icone_cyberpunk"', novo)
        self.assertIn("ScheduledNotificationReceiver", novo)
        self.assertEqual(aplicar_android.manifesto(novo), novo)  # rodar de novo não muda nada

    def test_recursos_e_camada_monocromatica(self):
        with tempfile.TemporaryDirectory() as res:
            os.makedirs(os.path.join(res, "mipmap-anydpi-v26"))
            with open(os.path.join(res, "mipmap-anydpi-v26", "ic_launcher.xml"), "w", encoding="utf-8") as f:
                f.write('<adaptive-icon xmlns:android="http://schemas.android.com/apk/res/android">\n'
                        '    <background android:drawable="@color/ic_launcher_background"/>\n'
                        '    <foreground android:drawable="@mipmap/ic_launcher_foreground"/>\n</adaptive-icon>\n')
            aplicar_android.recursos(res)
            aplicar_android.recursos(res)  # de novo: sem duplicar
            padrao = open(os.path.join(res, "mipmap-anydpi-v26", "ic_launcher.xml"), encoding="utf-8").read()
            self.assertEqual(padrao.count("<monochrome"), 1)
            for nome in ("cyberpunk", "halloween"):
                self.assertTrue(os.path.exists(os.path.join(res, "drawable-nodpi", f"ic_icone_{nome}_frente.png")))
                self.assertTrue(os.path.exists(os.path.join(res, "mipmap-xxxhdpi", f"ic_icone_{nome}.png")))
                xml = open(os.path.join(res, "mipmap-anydpi-v26", f"ic_icone_{nome}.xml"), encoding="utf-8").read()
                self.assertIn(f"@color/ic_icone_{nome}_fundo", xml)
            cores = open(os.path.join(res, "values", "icones_alternativos.xml"), encoding="utf-8").read()
            self.assertIn("#0A0A0D", cores)

    def test_previas_existem_para_a_tela_de_configuracoes(self):
        for nome in icone_app.APELIDOS:
            self.assertTrue(os.path.exists(os.path.join(RAIZ, "src", "assets", "icones", f"{nome}.png")), nome)


if __name__ == "__main__":
    unittest.main()
