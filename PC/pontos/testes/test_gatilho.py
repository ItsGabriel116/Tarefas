"""Tarefa complementar: abre depois de N conclusões de outra."""
import os
import tempfile
import unittest

import dados


class GatilhoTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.m = dados.Dados(os.path.join(self.tmp.name, "dados.json"))
        self.banho = self.m.adicionar_tarefa("Banho", "diaria", "facil", limite={"vezes": 9, "por": "dia"})
        self.toalha = self.m.adicionar_tarefa("Trocar toalha", "diaria", "facil")
        self.assertTrue(self.m.definir_gatilho(self.toalha["id"], self.banho["id"], 3)[0])

    def tearDown(self):
        self.tmp.cleanup()

    def aberta(self):
        return self.m.tarefa_visivel_hoje(self.toalha)

    def banhos(self, n):
        for _ in range(n):
            self.assertTrue(self.m.alternar_tarefa(self.banho["id"]) if not self.banho["concluida"] else False)

    def test_abre_no_terceiro_e_recomeca_depois_de_feita(self):
        self.banhos(2)
        self.assertFalse(self.aberta())
        self.assertEqual(self.m.texto_gatilho(self.toalha), "Após 3× Banho (2/3)")
        self.banhos(1)
        self.assertTrue(self.aberta())
        self.m.alternar_tarefa(self.toalha["id"])
        self.assertTrue(self.m.resgatar_tarefa(self.toalha["id"])[0])
        self.assertEqual(self.m.texto_gatilho(self.toalha), "Após 3× Banho (0/3)")

    def test_origem_marcada_conta_antes_do_resgate_e_nao_conta_duas_vezes(self):
        outro = self.m.adicionar_tarefa("Treino", "diaria", "facil")
        self.assertTrue(self.m.definir_gatilho(self.toalha["id"], outro["id"], 1)[0])
        self.m.alternar_tarefa(outro["id"])  # marcada, aguardando resgate
        self.assertTrue(self.aberta())
        self.m.alternar_tarefa(self.toalha["id"])
        self.assertTrue(self.m.resgatar_tarefa(self.toalha["id"])[0])
        self.assertTrue(self.m.resgatar_tarefa(outro["id"])[0])
        self.assertEqual(self.m.texto_gatilho(self.toalha), "Após 1× Treino (0/1)")

    def test_sem_a_origem_vira_recorrente_comum_e_nao_aceita_ela_mesma(self):
        self.assertFalse(self.m.definir_gatilho(self.toalha["id"], self.toalha["id"], 1)[0])
        self.m.remover_tarefa(self.banho["id"])
        self.assertTrue(self.aberta())


if __name__ == "__main__":
    unittest.main()
