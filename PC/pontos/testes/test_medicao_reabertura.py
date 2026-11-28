"""A medição do quadro preto (medicao_reabertura.py): as contas e o relatório, sem precisar de tela nem de Windows."""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import medicao_reabertura as m


class ClassificarTests(unittest.TestCase):
    def test_tres_estados(self):
        self.assertEqual(m.classificar_quadro(dif_referencia=60, dif_fundo=1), "oculta")
        self.assertEqual(m.classificar_quadro(dif_referencia=1, dif_fundo=60), "ok")
        self.assertEqual(m.classificar_quadro(dif_referencia=40, dif_fundo=40), "ruim")


class ResumoTests(unittest.TestCase):
    def quadros(self, *estados, passo=20):
        return [(i * passo, e) for i, e in enumerate(estados)]

    def test_reabertura_limpa(self):
        r = m.resumir_rodada(self.quadros("oculta", "oculta", "ok", "ok", "ok"))
        self.assertEqual((r["ruins"], r["incompleta_ms"], r["primeiro_ms"], r["pronto_ms"]), (0, 0, 40, 40))
        self.assertEqual(m.veredito([r]), "SEM PISCA")

    def test_o_pisca_do_video(self):
        """Um quadro completo, depois preto e meio pintado, depois completo de novo (o que a gravação mostrou)."""
        r = m.resumir_rodada(self.quadros("oculta", "ok", "ruim", "ruim", "ruim", "ruim", "ok", "ok"))
        self.assertEqual(r["ruins"], 4)
        self.assertEqual(r["primeiro_ms"], 20)
        self.assertEqual(r["pronto_ms"], 120)
        self.assertEqual(r["incompleta_ms"], 100)
        self.assertEqual(m.veredito([r]), "pisca")

    def test_ok_no_meio_nao_conta_como_pronta(self):
        r = m.resumir_rodada(self.quadros("ok", "ruim", "ok", "ok"))
        self.assertEqual(r["pronto_ms"], 40)

    def test_nunca_aparece(self):
        r = m.resumir_rodada(self.quadros("oculta", "oculta", "oculta"))
        self.assertIsNone(r["primeiro_ms"])
        self.assertIsNone(r["pronto_ms"])
        self.assertEqual(m.veredito([r]), "não chegou a aparecer")

    def test_sem_quadros(self):
        r = m.resumir_rodada([])
        self.assertEqual((r["ruins"], r["quadros"]), (0, 0))
        self.assertEqual(m.veredito([]), "sem dados")

    def test_estrategia_que_nao_escondeu_nao_vale_como_sem_pisca(self):
        """Se a janela nem sumiu da tela, todos os quadros saem 'ok' e pareceria perfeito sem ser."""
        r = m.resumir_rodada(self.quadros("ok", "ok", "ok"), escondeu=False)
        self.assertFalse(r["escondeu"])
        self.assertIn("NÃO ESCONDEU", m.veredito([r]))

    def test_uma_rodada_ruim_basta_para_pisca(self):
        limpa = m.resumir_rodada(self.quadros("oculta", "ok", "ok"))
        ruim = m.resumir_rodada(self.quadros("oculta", "ruim", "ok", "ok"))
        self.assertEqual(m.veredito([limpa, limpa, ruim]), "pisca")


class RelatorioTests(unittest.TestCase):
    def test_relatorio_lista_as_estrategias_medidas_com_o_veredito(self):
        limpa = m.resumir_rodada([(0, "oculta"), (30, "ok"), (60, "ok")])
        ruim = m.resumir_rodada([(0, "oculta"), (30, "ruim"), (60, "ok"), (90, "ok")])
        texto = m.montar_relatorio({"atual": [ruim], "cloak": [limpa]}, {"Versão do programa": "9.9.9"})
        self.assertIn("Versão do programa: 9.9.9", texto)
        self.assertIn("atual: pisca", texto)
        self.assertIn("cloak: SEM PISCA", texto)
        self.assertNotIn("minimizar", texto)  # não medida: não aparece
        self.assertTrue(set(m.ESTRATEGIAS) >= {"atual", "withdraw", "cloak", "alfa"})

    def test_alfa_e_a_ultima_estrategia(self):
        """Ela liga o estilo de janela transparente; medida antes, estragaria as outras."""
        self.assertEqual(m.ESTRATEGIAS[-1], "alfa")


if __name__ == "__main__":
    unittest.main()
