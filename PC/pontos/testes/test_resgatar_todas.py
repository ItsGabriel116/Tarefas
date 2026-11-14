"""Botão "Resgatar todas": credita de uma vez as tarefas aguardando resgate (arquivo igual no PC e no celular)."""
import os
import tempfile
import unittest
from datetime import date, timedelta

import dados


class ResgatarTodasTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.m = dados.Dados(os.path.join(self.tmp.name, "dados.json"))

    def tearDown(self):
        self.tmp.cleanup()

    def tarefa(self, nome, tipo="outra"):
        self.m.adicionar_tarefa(nome, tipo, "facil")
        return next(t for t in self.m.d["tarefas"] if t["nome"] == nome)

    def eventos_concluir(self):
        return [e for e in self.m.d["eventos"] if e["tipo"] == "concluir"]

    def test_sem_pendentes_nao_faz_nada(self):
        self.tarefa("A")
        self.assertEqual(self.m.quantas_aguardando_resgate(), 0)
        ok, msg = self.m.resgatar_todas()
        self.assertFalse(ok)
        self.assertIn("Não há tarefas", msg)
        self.assertEqual(self.m.pontos, 0)

    def test_resgata_todas_as_marcadas_de_uma_vez(self):
        ts = [self.tarefa(n) for n in ("A", "B", "C")]
        for t in ts:
            self.m.alternar_tarefa(t["id"])
        self.assertEqual(self.m.quantas_aguardando_resgate(), 3)
        self.assertEqual(self.m.pontos, 0)
        esperado = sum(self.m.pontos_da_tarefa(t) for t in ts)
        ok, msg = self.m.resgatar_todas()
        self.assertTrue(ok, msg)
        self.assertIn("3 tarefas resgatadas", msg)
        self.assertEqual(self.m.pontos, esperado)
        self.assertEqual(len(self.eventos_concluir()), 3)
        self.assertEqual(self.m.quantas_aguardando_resgate(), 0)
        self.assertTrue(all(t["concluida"] and not t.get("resgate_pendente") for t in self.m.d["tarefas"]))

    def test_repetir_nao_duplica_pontos(self):
        t = self.tarefa("A")
        self.m.alternar_tarefa(t["id"])
        self.m.resgatar_todas()
        pontos = self.m.pontos
        ok, _ = self.m.resgatar_todas()
        self.assertFalse(ok)
        self.assertEqual(self.m.pontos, pontos)

    def test_tarefa_ja_resgatada_e_nao_marcada_ficam_de_fora(self):
        a, b, c = self.tarefa("A"), self.tarefa("B"), self.tarefa("C")
        self.m.alternar_tarefa(a["id"])
        self.m.resgatar_tarefa(a["id"])
        self.m.alternar_tarefa(b["id"])
        pontos = self.m.pontos
        ok, msg = self.m.resgatar_todas()
        self.assertTrue(ok)
        self.assertIn("1 tarefa resgatada", msg)
        self.assertEqual(self.m.pontos, pontos + self.m.pontos_da_tarefa(b))
        self.assertFalse(c["concluida"])

    def test_uma_so_gravacao(self):
        for n in ("A", "B", "C"):
            self.m.alternar_tarefa(self.tarefa(n)["id"])
        antes = self.m.alteracoes
        self.m.resgatar_todas()
        self.assertEqual(self.m.alteracoes, antes + 1)

    def test_pendencia_de_dia_anterior_vira_resgate_automatico_do_dia(self):
        a, b = self.tarefa("A"), self.tarefa("B")
        self.m.alternar_tarefa(a["id"])
        a["resgate_pendente_em"] = (date.today() - timedelta(days=1)).isoformat()
        self.m.alternar_tarefa(b["id"])
        ok, _ = self.m.resgatar_todas()
        self.assertTrue(ok)
        self.assertEqual(self.m.quantas_aguardando_resgate(), 0)
        eventos = self.eventos_concluir()
        self.assertEqual(len(eventos), 2)
        self.assertEqual(sum(1 for e in eventos if e.get("resgate_automatico")), 1)

    def test_fecha_a_sequencia_uma_vez(self):
        self.m.d["config"]["sequencia"].update({"ativa": True, "bonus_por_dia": 5, "teto_dias": 7})
        ts = [self.tarefa(n, "diaria") for n in ("A", "B")]
        for t in ts:
            self.m.alternar_tarefa(t["id"])
        ok, msg = self.m.resgatar_todas()
        self.assertTrue(ok, msg)
        self.assertIn("Sequência de 1 dia", msg)
        self.assertEqual(len([e for e in self.m.d["eventos"] if e["tipo"] == "bonus"]), 1)

    def test_persiste_ao_reabrir(self):
        for n in ("A", "B"):
            self.m.alternar_tarefa(self.tarefa(n)["id"])
        self.m.resgatar_todas()
        novo = dados.Dados(os.path.join(self.tmp.name, "dados.json"))
        self.assertEqual(novo.pontos, self.m.pontos)
        self.assertEqual(novo.quantas_aguardando_resgate(), 0)


if __name__ == "__main__":
    unittest.main()
