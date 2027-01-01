"""Fumaça: o formulário do PC liga a tarefa complementar."""
import unittest

import test_ui_fumaca
from ui_dialogos import DialogoTarefa


class GatilhoUiTests(unittest.TestCase):
    setUp = test_ui_fumaca.InterfaceFumacaTests.setUp
    tearDown = test_ui_fumaca.InterfaceFumacaTests.tearDown
    _abrir = test_ui_fumaca.InterfaceFumacaTests._abrir

    def test_dialogo_guarda_a_complementar(self):
        app = self._abrir()
        banho = app.dados.adicionar_tarefa("Banho", "diaria", "facil")
        toalha = app.dados.adicionar_tarefa("Trocar toalha", "diaria", "facil")
        dialogo = DialogoTarefa(app, toalha)
        dialogo.menu_origem.set("Banho")
        dialogo.ent_vezes_gatilho.delete(0, "end")
        dialogo.ent_vezes_gatilho.insert(0, "3")
        dialogo._ok()
        self.assertEqual(dialogo.gatilho, (banho["id"], "3"))
        self.assertTrue(app.dados.definir_gatilho(toalha["id"], *dialogo.gatilho)[0])
        app.atualizar_tarefas()
        app.update()


if __name__ == "__main__":
    unittest.main()
