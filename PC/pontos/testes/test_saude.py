"""Água e academia: pontos com teto, desfazer e sincronização sem pontuar duas vezes."""
import os
import tempfile
import unittest
from datetime import date

import dados
import sync
from dados_saude import texto_exercicio


class SaudeTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.m = self.novo("a.json")

    def tearDown(self):
        self.tmp.cleanup()

    def novo(self, nome):
        os.makedirs(os.path.join(self.tmp.name, nome), exist_ok=True)
        return dados.Dados(os.path.join(self.tmp.name, nome, "dados.json"))

    def test_agua_pontua_por_degrau_e_tem_teto(self):
        self.m.registrar_agua(300)
        self.assertEqual(self.m.pontos, 0)
        self.m.registrar_agua(300)
        self.assertEqual(self.m.pontos, 2)
        for _ in range(4):
            self.m.registrar_agua(1000)
        self.assertEqual(self.m.pontos, 10)

    def test_desfazer_agua_tira_os_pontos_e_permite_ganhar_de_novo(self):
        self.m.registrar_agua(500)
        self.assertTrue(self.m.desfazer_agua())
        self.assertEqual((self.m.pontos, self.m.agua_do_dia()), (0, 0))
        self.m.registrar_agua(500)
        self.assertEqual(self.m.pontos, 2)

    def test_dois_aparelhos_nao_pontuam_o_mesmo_degrau_e_desfazer_vale_para_os_dois(self):
        b = self.novo("b.json")
        self.m.registrar_agua(500)
        b.registrar_agua(500)
        r = sync.mesclar(self.m.d, b.d)
        self.assertEqual(r["pontos"], 2)
        self.m.d = r
        self.m.registrar_agua(1)  # acerta o degrau dos 1000 ml, somados os dois
        self.assertEqual(self.m.pontos, 4)
        for _ in range(3):
            self.m.desfazer_agua()
        self.assertEqual(self.m.pontos, 0)

    def test_treino_ficha_pontos_e_evolucao(self):
        t = self.m.salvar_treino(None, "A", [date.today().weekday()])
        self.assertTrue(self.m.salvar_exercicio(t, None, {"nome": "Supino", "series": "3", "reps": "12",
                                                          "peso": "22,5"})[0])
        ex = self.m.treinos_de_hoje()[0]["exercicios"][0]
        self.assertEqual(texto_exercicio(ex), "3 × 12 · 22,5 kg")
        self.assertFalse(self.m.concluir_treino(t)[0])  # nada marcado
        self.m.marcar_exercicio(t, ex["id"], True)
        self.assertTrue(self.m.concluir_treino(t)[0])
        self.assertFalse(self.m.concluir_treino(t)[0])
        self.assertEqual(self.m.pontos, 30)
        self.assertEqual(self.m.evolucao_do_exercicio(ex["id"])[0][1]["peso"], 22.5)
        self.assertTrue(self.m.desfazer_treino())
        self.assertEqual(self.m.pontos, 0)

    def test_ficha_sincroniza_e_remocao_tambem(self):
        b = self.novo("b.json")
        t = self.m.salvar_treino(None, "A", [0])
        b.d = sync.mesclar(b.d, self.m.d)
        self.assertEqual([x["nome"] for x in b.d["treinos"]], ["A"])
        b.remover_treino(t)
        self.assertEqual(sync.mesclar(self.m.d, b.d)["treinos"], [])


if __name__ == "__main__":
    unittest.main()
