"""Fluxo "marcar → resgatar" (igual ao do celular): marcar não pontua; resgatar sim."""
import os
import tempfile
import unittest
from datetime import date, timedelta

import dados
import sync


class ResgateTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.m = dados.Dados(os.path.join(self.tmp.name, "dados.json"))

    def tearDown(self):
        self.tmp.cleanup()

    def nova(self, nome, tipo="outra", **extra):
        self.m.adicionar_tarefa(nome, tipo, "facil", **extra)
        return next(t for t in self.m.d["tarefas"] if t["nome"] == nome)

    def test_marcar_nao_pontua_e_fica_pendente(self):
        t = self.nova("A")
        ok, msg = self.m.alternar_tarefa(t["id"])
        self.assertTrue(ok)
        self.assertIn("Resgate", msg)
        self.assertTrue(t["resgate_pendente"])
        self.assertFalse(t["concluida"])
        self.assertEqual(self.m.pontos, 0)
        self.assertEqual(self.m.d["eventos"], [])

    def test_desmarcar_pendente_so_tira_a_marca(self):
        t = self.nova("A")
        self.m.alternar_tarefa(t["id"])
        ok, _ = self.m.alternar_tarefa(t["id"])
        self.assertTrue(ok)
        self.assertFalse(t.get("resgate_pendente"))
        self.assertEqual(self.m.pontos, 0)

    def test_resgatar_paga_uma_vez_so(self):
        t = self.nova("A")
        self.m.alternar_tarefa(t["id"])
        ok, msg = self.m.resgatar_tarefa(t["id"])
        self.assertTrue(ok)
        self.assertIn("+10", msg)
        self.assertEqual(self.m.pontos, 10)
        self.assertTrue(t["concluida"])
        ok, _ = self.m.resgatar_tarefa(t["id"])  # repetir não duplica
        self.assertFalse(ok)
        self.assertEqual(self.m.pontos, 10)

    def test_resgatar_sem_pendencia_recusa(self):
        t = self.nova("A")
        ok, _ = self.m.resgatar_tarefa(t["id"])
        self.assertFalse(ok)

    def test_desfazer_depois_de_resgatar_tira_os_pontos(self):
        t = self.nova("A")
        self.m.alternar_tarefa(t["id"])
        self.m.resgatar_tarefa(t["id"])
        ok, _ = self.m.alternar_tarefa(t["id"])
        self.assertTrue(ok)
        self.assertEqual(self.m.pontos, 0)
        self.assertFalse(t["concluida"])

    def test_resgatar_recorrente_fecha_o_dia_e_paga_bonus(self):
        t = self.nova("R", "diaria")
        self.m.alternar_tarefa(t["id"])
        ok, msg = self.m.resgatar_tarefa(t["id"])
        self.assertTrue(ok)
        self.assertIn("Sequência de 1 dia", msg)
        self.assertEqual(self.m.info_sequencia()["dias"], 1)

    def test_pendencia_nao_conta_para_fechar_o_dia(self):
        a, b = self.nova("A", "diaria"), self.nova("B", "diaria")
        self.m.alternar_tarefa(a["id"])
        self.m.resgatar_tarefa(a["id"])
        self.m.alternar_tarefa(b["id"])  # marcada, mas sem resgatar
        self.assertEqual(self.m.info_sequencia()["dias"], 0)
        self.assertEqual(self.m.info_sequencia()["faltam"], 1)

    def test_tarefa_com_limite_registra_direto(self):
        t = self.nova("L", "diaria", limite={"vezes": 2, "por": "dia"})
        ok, _ = self.m.alternar_tarefa(t["id"])
        self.assertTrue(ok)
        self.assertFalse(t.get("resgate_pendente"))
        self.assertEqual(self.m.pontos, self.m.pontos_da_tarefa(t))

    def test_pendencia_de_ontem_e_resgatada_sozinha_no_dia_dela(self):
        t = self.nova("R", "diaria")
        ontem = (date.today() - timedelta(days=1)).isoformat()
        t["resgate_pendente"], t["resgate_pendente_em"] = True, ontem
        self.assertTrue(self.m.verificar_resets())
        self.assertFalse(t.get("resgate_pendente"))
        self.assertEqual(self.m.pontos, self.m.pontos_da_tarefa(t))
        ev = self.m.d["eventos"][-1]
        self.assertEqual(ev["periodo"], "d:" + ontem)  # vale para ontem...
        self.assertTrue(ev["ts"].startswith(ontem))
        self.assertFalse(t["concluida"])  # ...e a de hoje continua em aberto
        self.assertFalse(self.m.verificar_resets())  # repetir não duplica
        self.assertEqual(self.m.pontos, self.m.pontos_da_tarefa(t))

    def test_pendencia_de_hoje_nao_e_resgatada_sozinha(self):
        t = self.nova("A")
        self.m.alternar_tarefa(t["id"])
        self.m.verificar_resets()
        self.assertTrue(t["resgate_pendente"])
        self.assertEqual(self.m.pontos, 0)

    def test_pendencia_atravessa_a_sincronizacao(self):
        t = self.nova("A")
        self.m.alternar_tarefa(t["id"])
        outro = dados.Dados(os.path.join(self.tmp.name, "outro.json"))
        outro.d = sync.novo_aparelho_a_partir_de(self.m.d)
        self.assertTrue(outro.d["tarefas"][0]["resgate_pendente"])
        vazio = dados.Dados(os.path.join(self.tmp.name, "vazio.json"))
        vazio.adicionar_tarefa("Outra", "outra", "facil")
        r = sync.mesclar(vazio.d, self.m.d)
        copia = next(x for x in r["tarefas"] if x["nome"] == "A")
        self.assertTrue(copia["resgate_pendente"])
        self.assertEqual(copia["resgate_pendente_em"], date.today().isoformat())


if __name__ == "__main__":
    unittest.main()
