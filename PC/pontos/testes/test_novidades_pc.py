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


@unittest.skipUnless(TEM_TELA, "sem tela disponível para abrir a janela")
class GeraisInterfaceTests(InterfaceFumacaTests):
    def test_fixar_e_pausar_pelo_menu_da_tarefa(self):
        from datetime import date, timedelta
        self._criar_tarefas(2)
        app = self._abrir()
        a, b = app.dados.d["tarefas"][0], app.dados.d["tarefas"][1]
        menu = app._menu_tarefa(b["id"])
        self.assertEqual(menu.entrycget(0, "label"), "Fixar no topo")
        app._fixar(b["id"])
        self.assertTrue(app.dados._achar("tarefas", b["id"])["fixada"])
        self.assertEqual(app.dados.tarefas_em_ordem(app.dados.d["tarefas"])[0]["id"], b["id"])
        janela = app._janela_pausa(a["id"])
        janela._data.insert(0, (date.today() + timedelta(days=3)).strftime("%d/%m/%Y"))
        janela._pela_data()
        self.assertEqual(app.dados._achar("tarefas", a["id"])["pausada_ate"],
                         (date.today() + timedelta(days=3)).isoformat())
        app._filtro_estado = "Futuras"
        app.atualizar_tarefas()
        app.update_idletasks()
        self.assertTrue(app._pausar(a["id"], None))
        self.assertIsNone(app.dados._achar("tarefas", a["id"])["pausada_ate"])
        detalhes = app._detalhes_tarefa(a["id"])
        detalhes.destroy()

    def test_colar_uma_lista_cria_varias(self):
        app = self._abrir()
        with mock.patch("ui_avisos.confirmar", return_value=True):
            self.assertEqual(app._colar_varias(texto="Beber água\nAlongar\n\nLer"), "break")
        self.assertEqual(sorted(t["nome"] for t in app.dados.d["tarefas"]), ["Alongar", "Beber água", "Ler"])
        self.assertIsNone(app._colar_varias(texto="Uma só"))  # uma linha: cola normalmente

    def test_resumo_da_semana_abre_e_aparece_uma_vez(self):
        self._criar_tarefas(1)
        app = self._abrir()
        janela = app._janela_resumo_semana()
        self.assertTrue(janela._linhas[0].startswith("Semana de"))
        janela.destroy()
        app.dados.alternar_tarefa(app.dados.d["tarefas"][0]["id"])
        app.dados.resgatar_tarefa(app.dados.d["tarefas"][0]["id"])
        inicio = app.dados._inicio_semana_de(__import__("datetime").date.today())
        with mock.patch.object(type(app.dados), "semana_do_resumo", return_value=inicio), \
                mock.patch.object(app, "winfo_viewable", return_value=True):
            primeira = app._conferir_resumo_semana()
            self.assertIsNotNone(primeira)
            primeira.destroy()
            self.assertIsNone(app._conferir_resumo_semana())  # já visto nesta semana


@unittest.skipUnless(TEM_TELA, "sem tela disponível para abrir a janela")
class QuantidadeMesesDesfazerInterfaceTests(InterfaceFumacaTests):
    def test_quantidade_pela_janela_e_barra(self):
        app = self._abrir()
        app.dados.adicionar_tarefa("Beber água", "diaria", "facil", quantidade={"meta": 2000, "unidade": "ml"})
        t = app.dados.d["tarefas"][-1]
        app.atualizar_tarefas()
        app.update_idletasks()
        janela = app._janela_quantidade(t["id"])
        janela._campo.insert(0, "abc")
        self.assertFalse(janela._somar())
        janela._campo.delete(0, "end")
        janela._campo.insert(0, "500")
        self.assertTrue(janela._somar())
        self.assertEqual(app.dados._achar("tarefas", t["id"])["progresso"], 500)
        app._desfazer_progresso(t["id"])
        self.assertEqual(app.dados._achar("tarefas", t["id"])["progresso"], 0)
        janela = app._janela_quantidade(t["id"])
        janela._somar(2000)
        self.assertTrue(app.dados._achar("tarefas", t["id"])["resgate_pendente"])
        app.update_idletasks()

    def test_dialogo_de_edicao_guarda_a_meta(self):
        import ui_dialogos
        self._criar_tarefas(1)
        app = self._abrir()
        t = app.dados.d["tarefas"][0]
        dlg = ui_dialogos.DialogoTarefa(app, t)
        dlg.ent_meta.insert(0, "20")
        dlg.ent_unidade.insert(0, "páginas")
        dlg._ok()
        self.assertEqual(dlg.resultado["quantidade"], {"meta": 20.0, "unidade": "páginas"})

    def test_grafico_por_mes(self):
        app = self._abrir()
        app._selecionar_aba_navegacao("Estatísticas")
        app.update_idletasks()
        with mock.patch.object(app.canvas, "winfo_width", return_value=600), \
                mock.patch.object(app.canvas, "winfo_height", return_value=300):
            app._mudar_grafico("Meses")
        self.assertIn("mês", app.lbl_titulo_grafico.cget("text"))
        self.assertTrue(app.canvas.find_all())

    def test_ctrl_z_desfaz_qualquer_acao(self):
        self._criar_tarefas(1)
        app = self._abrir()
        t = app.dados.d["tarefas"][0]
        app._alternar(t["id"])
        self.assertTrue(app.dados._achar("tarefas", t["id"]).get("resgate_pendente"))
        menu = app._menu_mais_tarefas()
        self.assertIn("Desfazer a marcação", menu.entrycget(0, "label"))
        app.focus_set()
        self.assertEqual(app._atalho_desfazer(), "break")
        self.assertFalse(app.dados._achar("tarefas", t["id"]).get("resgate_pendente"))


@unittest.skipUnless(TEM_TELA, "sem tela disponível para abrir a janela")
class ListaVirtualInterfaceTests(InterfaceFumacaTests):
    def test_so_cria_as_linhas_que_aparecem(self):
        import ui_tarefas
        self._criar_tarefas(60, "outra")
        with mock.patch.object(ui_tarefas.TarefasMixin, "_linhas_em_lotes", True):
            app = self._abrir()
            app._mudar_filtro_tipo("Outras")
            self.assertEqual(len(app._linhas_tarefas), app.LOTE_LINHAS)
            with mock.patch.object(app, "_precisa_de_mais_linhas", return_value=False):  # a tela já está cheia
                app._talvez_proximo_lote()
            self.assertEqual(len(app._linhas_tarefas), app.LOTE_LINHAS)  # nada novo enquanto não rolar
            self.assertIsNotNone(app._job_lotes)  # continua de olho na rolagem
            with mock.patch.object(app, "_precisa_de_mais_linhas", return_value=True):  # rolou até o fim
                app._talvez_proximo_lote()
            self.assertEqual(len(app._linhas_tarefas), 2 * app.LOTE_LINHAS)
            app._concluir_lotes_de_linhas()
            self.assertEqual(len(app._linhas_tarefas), 60)


# a classe herdada traz os testes da fumaça: tira-os daqui para não rodarem duas vezes
for _nome in [n for n in dir(InterfaceFumacaTests) if n.startswith("test_")]:
    for _classe in (NovidadesInterfaceTests, GeraisInterfaceTests, QuantidadeMesesDesfazerInterfaceTests,
                    ListaVirtualInterfaceTests):
        if _nome not in _classe.__dict__:
            setattr(_classe, _nome, None)
del _classe, _nome
del InterfaceFumacaTests  # o descobridor não roda a fumaça de novo a partir deste módulo
