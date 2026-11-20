"""Lembrete diário do PC (regras puras) e o texto do ícone da bandeja."""
import os
import sys
import tempfile
import unittest
from datetime import date, datetime

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import bandeja  # noqa: E402
import dados  # noqa: E402
import lembrete_pc  # noqa: E402


class LembreteTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.d = dados.Dados(os.path.join(self.tmp.name, "dados.json"))

    def tearDown(self):
        self.tmp.cleanup()

    def test_sem_nada_pendente_nao_avisa(self):
        self.assertIsNone(lembrete_pc.texto(self.d, date.today()))

    def test_texto_com_recorrentes_e_resgate(self):
        self.d.adicionar_tarefa("Varrer", "diaria", "facil")
        self.d.adicionar_tarefa("Lavar", "diaria", "facil")
        self.assertIn("Faltam 2 tarefas recorrentes hoje.", lembrete_pc.texto(self.d, date.today()))

    def test_hora_e_uma_vez_por_dia(self):
        cfg = {"lembrete": True, "hora_lembrete": 19}
        self.assertFalse(lembrete_pc.esta_na_hora(cfg, datetime(2026, 11, 19, 18, 59)))
        self.assertTrue(lembrete_pc.esta_na_hora(cfg, datetime(2026, 11, 19, 19, 0)))
        cfg["lembrete_dia"] = "2026-11-19"
        self.assertFalse(lembrete_pc.esta_na_hora(cfg, datetime(2026, 11, 19, 22, 0)))
        self.assertTrue(lembrete_pc.esta_na_hora(cfg, datetime(2026, 11, 20, 19, 30)))
        self.assertFalse(lembrete_pc.esta_na_hora({"hora_lembrete": 6}, datetime(2026, 11, 20, 19, 30)))  # desligado
        self.assertEqual(lembrete_pc.hora({"hora_lembrete": "lixo"}), 19)

    def test_lembretes_das_tarefas(self):
        self.d.adicionar_tarefa("Remédio", "diaria", "facil", lembrete="08:00")
        self.d.adicionar_tarefa("Ligar", "outra", "facil", lembrete="20:00")
        cfg = {}
        hoje = date.today()
        cedo = datetime.combine(hoje, datetime.min.time()).replace(hour=7)
        self.assertEqual(lembrete_pc.tarefas_na_hora(self.d, cfg, cedo), [])
        manha = cedo.replace(hour=9)
        tarefas = lembrete_pc.tarefas_na_hora(self.d, cfg, manha)
        self.assertEqual([t["nome"] for t in tarefas], ["Remédio"])
        lembrete_pc.anotar_avisados(cfg, tarefas, hoje)
        self.assertEqual(lembrete_pc.tarefas_na_hora(self.d, cfg, manha), [])  # uma vez por dia
        noite = lembrete_pc.tarefas_na_hora(self.d, cfg, cedo.replace(hour=21))
        self.assertEqual([t["nome"] for t in noite], ["Ligar"])
        self.assertEqual(lembrete_pc.texto_tarefas(tarefas + noite), "Lembretes: Remédio e Ligar")
        self.assertEqual(lembrete_pc.tarefas_na_hora(self.d, {"lembretes_tarefas": False}, manha), [])

    def test_resumo_da_bandeja(self):
        self.assertEqual(bandeja.resumo("Lista de tarefas", 1, 0, 0), "Lista de tarefas: 1 ponto")
        self.assertEqual(bandeja.resumo("Lista de tarefas", 120, 2, 1),
                         "Lista de tarefas: 120 pontos · faltam 2 recorrentes hoje · 1 aguardando resgate")


if __name__ == "__main__":
    unittest.main()
