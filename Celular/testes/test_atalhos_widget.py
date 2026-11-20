"""Atalhos do ícone e widget: rota -> ação, textos do widget, gravação pelo pyjnius (falso) e o ajuste do Android."""
import os
import re
import sys
import tempfile
import types
import unittest
from datetime import date
from unittest import mock

import atalhos_app
import dados

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(RAIZ, "android"))
sys.path.insert(0, os.path.join(RAIZ, "icones"))
import aplicar_extras  # noqa: E402

MANIFESTO = """<manifest xmlns:android="http://schemas.android.com/apk/res/android">
    <application android:label="Tarefas">
        <activity android:name=".MainActivity" android:exported="true">
            <intent-filter>
                <action android:name="android.intent.action.MAIN"/>
                <category android:name="android.intent.category.LAUNCHER"/>
            </intent-filter>
        </activity>
    </application>
</manifest>
"""


class RotaTests(unittest.TestCase):
    def test_acao_da_rota(self):
        for rota, acao in (("/nova", "nova"), ("listatarefas://atalho/resgatar", "resgatar"),
                           ("/atalho/sincronizar?x=1", "sincronizar"), ("/", None), ("", None), ("/outra", None)):
            self.assertEqual(atalhos_app.acao_da_rota(rota), acao, rota)

    def test_mesmo_esquema_nos_tres_lugares(self):
        self.assertEqual((atalhos_app.ESQUEMA, atalhos_app.HOST), (aplicar_extras.ESQUEMA, aplicar_extras.HOST))
        pyproject = open(os.path.join(RAIZ, "pyproject.toml"), encoding="utf-8").read()
        self.assertIn(f'scheme = "{atalhos_app.ESQUEMA}"', pyproject)
        self.assertIn(f'host = "{atalhos_app.HOST}"', pyproject)
        self.assertEqual(set(atalhos_app.ACOES), {a[0] for a in aplicar_extras.ATALHOS})


class WidgetTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.m = dados.Dados(os.path.join(self.tmp.name, "dados.json"))

    def tearDown(self):
        self.tmp.cleanup()

    def test_textos(self):
        self.assertEqual(atalhos_app.textos_widget(self.m)["linha"], "Nenhuma recorrente hoje")
        self.m.adicionar_tarefa("Varrer", "diaria", "facil")
        self.m.adicionar_tarefa("Lavar", "diaria", "facil")
        textos = atalhos_app.textos_widget(self.m)
        self.assertEqual(textos["linha"], "Faltam 2 recorrentes hoje")
        self.assertEqual(textos["dia"], date.today().isoformat())
        self.assertEqual(textos["pontos"], "0 pontos")
        self.m.adicionar_recompensa("Pizza", 100.0)
        self.m.definir_meta(self.m.d["recompensas"][0]["id"])
        self.assertEqual(atalhos_app.textos_widget(self.m)["meta"], "Meta: Pizza · faltam 100")

    def test_fora_do_android_nao_faz_nada(self):
        with mock.patch.dict(os.environ, {"MAIN_ACTIVITY_HOST_CLASS_NAME": ""}):
            self.assertFalse(atalhos_app.Widget().publicar(self.m))

    def test_grava_preferencias_e_pede_redesenho(self):
        gravado, redesenhos = {}, []
        editor = types.SimpleNamespace(putString=lambda k, v: gravado.__setitem__(k, v), apply=lambda: None)
        atividade = types.SimpleNamespace(getSharedPreferences=lambda nome, modo: types.SimpleNamespace(edit=lambda: editor))
        classes = {"Host": types.SimpleNamespace(mActivity=atividade),
                   "android.content.Context": types.SimpleNamespace(MODE_PRIVATE=0),
                   atalhos_app.CLASSE_WIDGET: types.SimpleNamespace(atualizar=lambda ctx: redesenhos.append(ctx))}
        jnius = types.SimpleNamespace(autoclass=lambda nome: classes[nome])
        with mock.patch.dict(os.environ, {"MAIN_ACTIVITY_HOST_CLASS_NAME": "Host"}), \
                mock.patch.dict(sys.modules, {"jnius": jnius}):
            w = atalhos_app.Widget()
            self.assertTrue(w.publicar(self.m))
            self.assertFalse(w.publicar(self.m))  # nada mudou: não grava de novo
        self.assertEqual(gravado["pontos"], "0 pontos")
        self.assertEqual(redesenhos, [atividade])


class ProjetoAndroidTests(unittest.TestCase):
    def test_atalhos_widget_e_deep_link_no_manifesto(self):
        import aplicar_android
        com_icones = aplicar_android.manifesto(MANIFESTO)
        novo = aplicar_extras.manifesto(com_icones)
        self.assertEqual(novo.count("android.app.shortcuts"), 3)  # um por apelido de ícone
        for bloco in re.findall(r"<activity-alias\b.*?</activity-alias>", novo, re.S):
            self.assertIn("android.app.shortcuts", bloco)
        self.assertIn("flutter_deeplinking_enabled", novo)
        self.assertIn(aplicar_extras.WIDGET, novo)
        self.assertEqual(aplicar_extras.manifesto(novo), novo)  # rodar de novo não muda nada

    def test_sem_apelidos_os_atalhos_vao_na_activity(self):
        novo = aplicar_extras.manifesto(MANIFESTO)
        atividade = novo[novo.index("<activity"):novo.index("</activity>")]
        self.assertIn("android.app.shortcuts", atividade)

    def test_ids_e_xml_dos_atalhos(self):
        with tempfile.TemporaryDirectory() as app:
            with open(os.path.join(app, "build.gradle.kts"), "w") as f:
                f.write('android {\n    namespace = "com.lista.app"\n    defaultConfig {\n'
                        '        applicationId = "com.listadetarefas.lista_de_tarefas"\n    }\n}\n')
            app_id, classe = aplicar_extras.ids_do_projeto(app, MANIFESTO)
        self.assertEqual(app_id, "com.listadetarefas.lista_de_tarefas")
        self.assertEqual(classe, "com.lista.app.MainActivity")
        xml = aplicar_extras.xml_atalhos(app_id, classe)
        self.assertEqual(xml.count("<shortcut "), 3)
        self.assertIn('android:data="listatarefas://atalho/nova"', xml)
        self.assertIn(f'android:targetClass="{classe}"', xml)

    def test_arquivos_nativos_existem(self):
        base = os.path.join(RAIZ, "android")
        for rel in ("java/lista/widget/WidgetTarefas.java", "res/layout/widget_tarefas.xml",
                    "res/xml/widget_tarefas_info.xml", "res/values/extras_textos.xml"):
            self.assertTrue(os.path.exists(os.path.join(base, rel)), rel)
        for _, icone, curto, longo in aplicar_extras.ATALHOS:
            self.assertTrue(os.path.exists(os.path.join(base, "res", "drawable", icone + ".xml")))
            textos = open(os.path.join(base, "res", "values", "extras_textos.xml"), encoding="utf-8").read()
            self.assertIn(f'name="{curto}"', textos)
            self.assertIn(f'name="{longo}"', textos)
        layout = open(os.path.join(base, "res", "layout", "widget_tarefas.xml"), encoding="utf-8").read()
        java = open(os.path.join(base, "java", "lista", "widget", "WidgetTarefas.java"), encoding="utf-8").read()
        for nome in re.findall(r'id\(context, "(\w+)", "id"\)', java):
            self.assertIn(f"@+id/{nome}", layout)  # todo id usado no Java existe no layout


if __name__ == "__main__":
    unittest.main()


class ConectarPeloQrTests(unittest.TestCase):
    def test_le_codigo_e_ip_do_endereco_do_qr(self):
        self.assertEqual(atalhos_app.acao_da_rota("listatarefas://atalho/conectar?codigo=1&ip=2"), "conectar")
        self.assertEqual(atalhos_app.conexao_da_rota("listatarefas://atalho/conectar?codigo=482913&ip=192.168.1.5&porta=8765"),
                         {"token": "482913", "ip": "192.168.1.5"})
        self.assertEqual(atalhos_app.conexao_da_rota("/conectar?codigo=482%20913"), {"token": "482913", "ip": ""})

    def test_recusa_o_que_nao_e_um_qr_valido(self):
        self.assertIsNone(atalhos_app.conexao_da_rota("/conectar"))
        self.assertIsNone(atalhos_app.conexao_da_rota("/nova?codigo=1"))
        self.assertIsNone(atalhos_app.conexao_da_rota("/conectar?codigo=<script>"))
        self.assertEqual(atalhos_app.conexao_da_rota("/conectar?codigo=12&ip=evil.com")["ip"], "")
        self.assertEqual(atalhos_app.conexao_da_rota("/conectar?codigo=12&ip=999.1.1.1")["ip"], "")
