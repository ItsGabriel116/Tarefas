"""Testes do núcleo do app do celular (sem Flet, sem rede). Rode de dentro de Celular/:
    PYTHONPATH=src python -m unittest discover -s testes -v"""
import json
import os
import tempfile
import unittest

import dados
import sync
import wifi_cliente


class NucleoCelularTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.caminho = os.path.join(self.tmp.name, "dados.json")

    def tearDown(self):
        self.tmp.cleanup()

    def test_concluir_tarefa_pontua(self):
        m = dados.Dados(self.caminho)
        m.adicionar_tarefa("Ler", "outra", "facil")
        tid = m.d["tarefas"][0]["id"]
        ok, _ = m.alternar_tarefa(tid)  # no celular, concluir só deixa o resgate pendente...
        self.assertTrue(ok)
        self.assertEqual(m.pontos, 0)
        ok, _ = m.resgatar_tarefa(tid)  # ...e os pontos entram ao resgatar
        self.assertTrue(ok)
        self.assertEqual(m.pontos, 10)

    def test_salvar_e_reabrir(self):
        m = dados.Dados(self.caminho)
        m.adicionar_tarefa("Ler", "outra", "facil")
        m.salvar()
        self.assertEqual(len(dados.Dados(self.caminho).d["tarefas"]), 1)
        self.assertFalse(os.path.exists(self.caminho + ".tmp"))

    def test_arquivo_corrompido_avisa_e_guarda_copia(self):
        with open(self.caminho, "w") as f:
            f.write("{isto não é json")
        m = dados.Dados(self.caminho)
        self.assertTrue(m.aviso_recuperacao)
        self.assertTrue(os.path.exists(self.caminho + ".corrompido"))
        self.assertEqual(m.d["tarefas"], [])

    def test_segundo_arquivo_corrompido_nao_sobrescreve_o_primeiro(self):
        for texto in ("primeiro ruim", "segundo ruim"):
            with open(self.caminho, "w") as f:
                f.write(texto)
            dados.Dados(self.caminho)
        with open(self.caminho + ".corrompido") as f:
            self.assertEqual(f.read(), "primeiro ruim")
        extras = [n for n in os.listdir(self.tmp.name) if ".corrompido-" in n]
        self.assertEqual(len(extras), 1)

    def test_arquivo_bom_nao_gera_aviso(self):
        dados.Dados(self.caminho).salvar()
        self.assertEqual(dados.Dados(self.caminho).aviso_recuperacao, "")

    def test_copia_antes_de_mesclar_uma_por_dia_e_so_as_ultimas(self):
        m = dados.Dados(self.caminho)
        m.salvar()
        for dia in ("2026-10-01", "2026-10-02", "2026-10-03", "2026-10-04"):
            open(os.path.join(self.tmp.name, f"dados.antes-da-sinc-{dia}.json"), "w").close()
        destino = m.copia_antes_de_mesclar(manter=3)
        self.assertTrue(os.path.exists(destino))
        copias = [n for n in os.listdir(self.tmp.name) if n.startswith("dados.antes-da-sinc-")]
        self.assertEqual(len(copias), 3)
        with open(destino) as f:  # segunda chamada no mesmo dia não sobrescreve
            antes = f.read()
        m.adicionar_tarefa("X", "outra", "facil")
        m.salvar()
        m.copia_antes_de_mesclar(manter=3)
        with open(destino) as f:
            self.assertEqual(f.read(), antes)

    def test_mesclar_dois_aparelhos_soma_sem_duplicar(self):
        a = dados.Dados(self.caminho)
        a.adicionar_tarefa("Ler", "outra", "facil")
        a.salvar()
        b_caminho = os.path.join(self.tmp.name, "b.json")
        b = dados.Dados(b_caminho)
        b.d = sync.novo_aparelho_a_partir_de(a.d)
        tid = a.d["tarefas"][0]["id"]
        a.alternar_tarefa(tid)
        b.adicionar_tarefa("Correr", "outra", "media")
        r1 = sync.mesclar(a.d, b.d)
        r2 = sync.mesclar(b.d, a.d)
        self.assertEqual(len(r1["tarefas"]), 2)
        self.assertEqual(r1["pontos"], r2["pontos"])
        self.assertEqual(sync.mesclar(r1, r2)["pontos"], r1["pontos"])  # idempotente

    def test_tema_aceita_preferencia_de_halloween(self):
        m = dados.Dados(self.caminho)
        m.definir_tema(halloween=False)
        self.assertFalse(m.d["config"]["tema"]["halloween"])


class ClienteWifiTests(unittest.TestCase):
    def test_config_ausente_devolve_padrao(self):
        cfg = wifi_cliente.carregar_config("/caminho/que/nao/existe.json")
        self.assertEqual(cfg["token"], "")

    def test_config_salva_e_le(self):
        with tempfile.TemporaryDirectory() as t:
            c = os.path.join(t, "w", "wifi.json")
            wifi_cliente.salvar_config(c, {"ip": "1.2.3.4", "token": "123456", "ativa": True})
            self.assertEqual(wifi_cliente.carregar_config(c)["ip"], "1.2.3.4")

    def test_lotes_respeitam_o_limite(self):
        imgs = {f"imagens/{i}.jpg": "x" * 1_500_000 for i in range(5)}
        lotes = list(wifi_cliente._lotes(imgs))
        self.assertEqual(sum(len(l) for l in lotes), 5)
        self.assertTrue(all(len(l) <= 2 for l in lotes))


if __name__ == "__main__":
    unittest.main()
