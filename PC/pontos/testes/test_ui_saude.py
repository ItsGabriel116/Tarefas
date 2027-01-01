"""Fumaça da aba Saúde do PC."""
import unittest
from datetime import date

import test_ui_fumaca


class SaudeUiTests(unittest.TestCase):
    setUp = test_ui_fumaca.InterfaceFumacaTests.setUp
    tearDown = test_ui_fumaca.InterfaceFumacaTests.tearDown
    _abrir = test_ui_fumaca.InterfaceFumacaTests._abrir

    def test_aba_saude_agua_e_academia(self):
        app = self._abrir()
        app._selecionar_aba_navegacao("Saúde")
        app._beber(500)
        self.assertEqual((app.dados.agua_do_dia(), app.dados.pontos), (500, 2))
        t = app.dados.salvar_treino(None, "A", [date.today().weekday()])
        app.dados.salvar_exercicio(t, None, {"nome": "Supino", "series": "3", "reps": "10", "peso": "20"})
        app._trocar_parte_saude("Academia")
        ex = app.dados.treinos()[0]["exercicios"][0]
        for janela in (app._janela_treino(app.dados.treinos()[0]), app._janela_exercicio(t, ex),
                       app._janela_evolucao(ex)):
            app.update()
            janela.destroy()
        app.dados.marcar_exercicio(t, ex["id"], True)
        app._concluir_treino(t)
        self.assertEqual(app.dados.pontos, 32)


if __name__ == "__main__":
    unittest.main()
