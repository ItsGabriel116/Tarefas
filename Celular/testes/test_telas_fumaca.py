"""Fumaça das telas do celular sem o Flet: com um Flet de mentira (que aceita qualquer chamada), abre cada tela e
confere que não falta nenhum nome nem método depois da divisão de tela.py em módulos. Não testa a aparência."""
import asyncio
import os
import sys
import tempfile
import unittest
from unittest import mock

try:
    import flet  # noqa: F401
    TEM_FLET = True
except ImportError:
    TEM_FLET = False


class FletFalso(mock.MagicMock):
    pass


@unittest.skipIf(TEM_FLET, "com o Flet de verdade a fumaça é outra (rodar no aparelho)")
class TelasFumacaTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        os.environ["LT_DADOS"] = self.tmp.name
        self.antes = {k: sys.modules.get(k) for k in ("flet", "tela", "tela_base", "tela_tarefas", "tela_recompensas", "tela_mais", "tela_dados")}
        sys.modules["flet"] = FletFalso()
        for k in ("tela", "tela_base", "tela_tarefas", "tela_recompensas", "tela_mais", "tela_dados"):
            sys.modules.pop(k, None)
        import tela
        self.tela_mod = tela
        pagina = mock.MagicMock()
        pagina.services = []
        self.tela = tela.Tela(pagina, tela.caminho_dados())

    def tearDown(self):
        for k, v in self.antes.items():
            if v is None:
                sys.modules.pop(k, None)
            else:
                sys.modules[k] = v
        os.environ.pop("LT_DADOS", None)
        self.tmp.cleanup()

    def test_abre_todas_as_abas_e_sub_telas(self):
        t = self.tela
        t.dados.adicionar_tarefa("Ler", "outra", "facil")
        for aba in range(4):
            t.aba, t.sub = aba, None
            t.render()
        t.aba = 3
        for sub in ("historico", "config", "dados"):
            t.sub = sub
            t.render()
        t.sub = None

    def test_marcar_com_e_sem_resgate_automatico(self):
        t = self.tela
        t.dados.adicionar_tarefa("Ler", "outra", "facil")
        tid = t.dados.d["tarefas"][0]["id"]
        t.alternar(tid)
        self.assertTrue(t.dados.d["tarefas"][0]["resgate_pendente"])
        t.alternar(tid)  # desmarca
        t.prefs["resgate_automatico"] = True
        t.alternar(tid)
        self.assertFalse(t.dados.d["tarefas"][0].get("resgate_pendente"))
        self.assertGreater(t.dados.pontos, 0)

    def test_resgatar_todas_pela_tela(self):
        t = self.tela
        for nome in ("Ler", "Correr"):
            t.dados.adicionar_tarefa(nome, "outra", "facil")
        for tarefa in list(t.dados.d["tarefas"]):
            t.alternar(tarefa["id"])
        self.assertEqual(t.dados.quantas_aguardando_resgate(), 2)
        t.aba, t.sub = 0, None
        t.render()  # com tarefas aguardando, a faixa "Resgatar todas" aparece
        t.resgatar_todas()
        self.assertEqual(t.dados.quantas_aguardando_resgate(), 0)
        self.assertGreater(t.dados.pontos, 0)

    def test_fundo_escuro_escolhido_vira_tema_e_a_tela_de_configuracao_abre(self):
        t = self.tela
        for chave in ("onix", "ameixa", "padrao", "invalido"):
            t.trocar_fundo(chave)
            self.assertIn(t.tema["fundo"], ("onix", "ameixa", "padrao"))
        t.trocar_fundo("onix")
        escuro, bg = t._tema_escuro("#2f80ed", halloween=False)
        self.assertIsNone(bg)  # com o Flet de verdade o fundo vai no esquema de cores, não na cor da página
        t.sub, t.aba = "config", 3
        t.render()
        t.sub = None

    def test_fundo_cai_para_a_cor_da_pagina_se_o_flet_nao_aceitar_o_esquema(self):
        t = self.tela
        t.trocar_fundo("onix")
        with mock.patch.object(self.tela_mod.ft, "ColorScheme", side_effect=TypeError("campo desconhecido")), \
                self.assertLogs(level="WARNING"):
            t.page.theme_mode = self.tela_mod.ft.ThemeMode.DARK
            _, bg = t._tema_escuro("#2f80ed", halloween=False)
            self.assertEqual(bg, "#000000")
            _, bg = t._tema_escuro("#2f80ed", halloween=True)  # Halloween tem o seu próprio fundo
            self.assertEqual(bg, self.tela_mod.HALLOWEEN_FUNDO)

    def test_abrir_endereco_usa_o_servico_de_url(self):
        chamadas = []

        async def lancar(url, mode=None):
            chamadas.append((url, mode))

        self.tela.lancador = mock.MagicMock()
        self.tela.lancador.launch_url = lancar
        asyncio.run(self.tela.abrir_endereco("https://exemplo.test/x"))
        self.assertEqual(chamadas[0][0], "https://exemplo.test/x")
        self.assertIsNotNone(chamadas[0][1])  # pede o navegador de verdade, não a janela interna
        self.tela.lancador = None
        self.tela.page.launch_url = mock.MagicMock(return_value=None)
        asyncio.run(self.tela.abrir_endereco("https://exemplo.test/y"))
        self.tela.page.launch_url.assert_called_once_with("https://exemplo.test/y")

    def test_atrasadas_sobem_e_o_filtro_de_estado_troca(self):
        from datetime import date, timedelta
        t = self.tela
        inicio = (date.today() - timedelta(days=5)).isoformat()
        t.dados.adicionar_tarefa("Pneus", "diaria", "facil", [], {"cada": 10, "unidade": "dias", "inicio": inicio}, None)
        t.dados.adicionar_tarefa("B", "diaria", "facil")
        por_nome = {x["nome"]: x for x in t.dados.d["tarefas"]}
        self.assertTrue(t._esta_atrasada(por_nome["Pneus"]))
        self.assertFalse(t._esta_atrasada(por_nome["B"]))
        t.aba, t.sub = 0, None
        t.render()  # com atrasadas, a lista ganha os blocos "Atrasadas" e "Em dia"
        for estado in ("futuras", "concluidas", "abertas"):
            t.escolher_estado(estado)
            self.assertEqual(t.estado_tarefas, estado)

    def test_aviso_de_sincronizacao_parada(self):
        from datetime import datetime, timedelta
        t = self.tela
        t.wifi_config = {"token": "123456", "ativa": True}
        t.ultima_sinc = datetime.now() - timedelta(days=4)
        self.assertIn("4 dias", t.aviso_sinc_parada())
        t.ultima_sinc = datetime.now()
        self.assertEqual(t.aviso_sinc_parada(), "")
        t.wifi_config = {}
        t.ultima_sinc = datetime.now() - timedelta(days=9)
        self.assertEqual(t.aviso_sinc_parada(), "")

    def test_ultima_sincronizacao_sobrevive_a_reabertura(self):
        t = self.tela
        t._guardar_pref(ultima_sinc_ok="2026-10-20T08:00:00")
        outra = self.tela_mod.Tela(mock.MagicMock(services=[]), t.caminho)
        self.assertEqual(outra.ultima_sinc.day, 20)


if __name__ == "__main__":
    unittest.main()
