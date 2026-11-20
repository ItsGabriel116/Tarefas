"""Histórico/detalhes da tarefa, modelos de rotina, lixeira, som, atalho global e QR code do pareamento (PC)."""
import os
import sys
import tempfile
import unittest
import wave
from unittest import mock

import atalho_global
import som

sys.path.insert(0, os.path.dirname(__file__))
from test_ui_fumaca import InterfaceFumacaTests, TEM_TELA  # noqa: E402


class SomTests(unittest.TestCase):
    def test_gera_um_wav_valido_e_desligado_nao_toca(self):
        with tempfile.TemporaryDirectory() as pasta:
            s = som.Som(pasta)
            self.assertFalse(s.tocar("marcar"))  # desligado de início
            s.ligado = True
            caminho = s._arquivo("resgatar")
            with wave.open(caminho) as w:
                self.assertEqual(w.getframerate(), som.TAXA)
                self.assertGreater(w.getnframes(), 1000)
            self.assertFalse(s.tocar("nao-existe"))
            if sys.platform != "win32":
                self.assertFalse(s.tocar("marcar"))  # fora do Windows fica em silêncio, sem erro

    def test_falha_ao_gravar_nao_levanta_erro(self):
        s = som.Som("/caminho/que/nao/existe")
        s.ligado = True
        self.assertFalse(s.tocar("marcar"))


class AtalhoGlobalTests(unittest.TestCase):
    @unittest.skipIf(sys.platform == "win32", "só fora do Windows")
    def test_fora_do_windows_nao_liga_e_explica(self):
        self.assertFalse(atalho_global.disponivel())
        a = atalho_global.AtalhoGlobal(lambda: None)
        self.assertFalse(a.iniciar())
        self.assertTrue(a.erro)
        a.parar()  # sem erro


@unittest.skipUnless(TEM_TELA, "sem tela disponível para abrir a janela")
class NovidadesInterfaceTests(InterfaceFumacaTests):

    def test_detalhes_mostram_quantas_vezes_e_a_hora(self):
        self._criar_tarefas(1)
        app = self._abrir()
        t = app.dados.d["tarefas"][0]
        app.dados.alternar_tarefa(t["id"])
        app.atualizar_tarefas()
        app.update_idletasks()
        self.assertTrue(app.dados._achar("tarefas", t["id"]).get("marcada_as"))
        app.dados.resgatar_tarefa(t["id"])
        self.assertTrue(app.dados._achar("tarefas", t["id"]).get("feita_as"))
        janela = app._detalhes_tarefa(t["id"])
        textos = []

        def juntar(w):
            try:
                textos.append(str(w.cget("text")))
            except Exception:
                pass
            for f in w.winfo_children():
                juntar(f)
        juntar(janela)
        self.assertTrue(any("1x no total" in x for x in textos), textos)
        janela.destroy()

    def test_modelo_salvo_e_aplicado_pela_janela(self):
        self._criar_tarefas(2)
        app = self._abrir()
        janela = app._janela_modelos()
        janela._nome_modelo.insert(0, "Manhã")
        for v in janela._marcadas.values():
            v.set(True)
        janela._salvar_modelo()
        self.assertEqual([m["nome"] for m in app.dados.modelos()], ["Manhã"])
        janela.destroy()
        for t in list(app.dados.d["tarefas"]):
            app.dados.remover_tarefa(t["id"])
        ok, msg = app.dados.aplicar_modelo(app.dados.modelos()[0]["id"])
        self.assertTrue(ok, msg)
        self.assertEqual(len(app.dados.d["tarefas"]), 2)

    def test_lixeira_restaura_pela_janela(self):
        self._criar_tarefas(1)
        app = self._abrir()
        t = app.dados.d["tarefas"][0]
        app.dados.remover_tarefa(t["id"])
        self.assertEqual(len(app.dados.lixeira()), 1)
        janela = app._janela_lixeira()
        janela._restaurar("tarefas", t["id"])
        self.assertTrue(app.dados._achar("tarefas", t["id"]))
        self.assertEqual(app.dados.lixeira(), [])
        janela.destroy()

    def test_som_e_atalho_ficam_guardados(self):
        app = self._abrir()
        app._selecionar_aba_navegacao("Configurações")
        app.update_idletasks()
        app.var_som.set(True)
        app._alternar_som()
        self.assertTrue(app.som.ligado)
        self.assertTrue(app._wifi_cfg["som"])
        if hasattr(app, "var_atalho_global"):
            with mock.patch.object(atalho_global.AtalhoGlobal, "iniciar", return_value=True), \
                    mock.patch.object(atalho_global.AtalhoGlobal, "parar") as parar:
                app.var_atalho_global.set(True)
                app._alternar_atalho_global()
                self.assertIsNotNone(app._atalho_global)
                self.assertTrue(app._wifi_cfg["atalho_global"])
                app.var_atalho_global.set(False)
                app._alternar_atalho_global()
                parar.assert_called_once()
                self.assertFalse(app._wifi_cfg["atalho_global"])

    def test_qr_code_leva_codigo_e_ip(self):
        try:
            import qrcode  # noqa: F401
        except ImportError:
            self.skipTest("qrcode não instalado")
        from urllib.parse import parse_qs, urlparse
        app = self._abrir()
        app._selecionar_aba_navegacao("Configurações")
        app.update_idletasks()
        url = urlparse(app._endereco_qr())
        self.assertEqual((url.scheme, url.netloc, url.path), ("listatarefas", "atalho", "/conectar"))
        q = parse_qs(url.query)
        self.assertEqual(q["codigo"], [str(app._wifi_cfg["token"])])
        self.assertEqual(q["ip"], [app._wifi_ip or ""] if app._wifi_ip else q.get("ip", [""]))
        janela = app._mostrar_qr_pareamento()
        self.assertIsNotNone(janela)
        janela.destroy()


# a classe herdada traz os testes da fumaça: tira-os daqui para não rodarem duas vezes
for _nome in [n for n in dir(InterfaceFumacaTests) if n.startswith("test_")]:
    if _nome not in NovidadesInterfaceTests.__dict__:
        setattr(NovidadesInterfaceTests, _nome, None)
del InterfaceFumacaTests  # o descobridor não roda a fumaça de novo a partir deste módulo
