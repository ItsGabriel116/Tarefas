"""O núcleo, os testes compartilhados e o atualizar_nucleo.py existem só em PC/pontos e são levados para a pasta do
celular (python PC/pontos/atualizar_nucleo.py --levar Celular)."""
import os
import sys
import tempfile
import unittest

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RAIZ)
import atualizar_nucleo  # noqa: E402


class LevarNucleoTests(unittest.TestCase):
    def test_leva_nucleo_testes_e_o_script(self):
        with tempfile.TemporaryDirectory() as destino:
            self.assertEqual(atualizar_nucleo.levar(RAIZ, destino), 2)  # sem a subpasta src: não é a pasta Celular
            os.makedirs(os.path.join(destino, "src"))
            os.makedirs(os.path.join(destino, "testes"))
            self.assertEqual(atualizar_nucleo.levar(RAIZ, destino), 0)
            for nome in atualizar_nucleo.NUCLEO + (atualizar_nucleo.ARQUIVO_HASH,):
                self.assertTrue(os.path.exists(os.path.join(destino, "src", nome)), nome)
            for nome in atualizar_nucleo.TESTES_COMPARTILHADOS:
                self.assertTrue(os.path.exists(os.path.join(destino, "testes", nome)), nome)
            self.assertTrue(os.path.exists(os.path.join(destino, "atualizar_nucleo.py")))

    def test_os_testes_compartilhados_existem(self):
        faltam = [n for n in atualizar_nucleo.TESTES_COMPARTILHADOS
                  if not os.path.exists(os.path.join(RAIZ, "testes", n))]
        self.assertEqual(faltam, [])

    def test_levar_para_a_propria_pasta_e_recusado(self):
        self.assertEqual(atualizar_nucleo.levar(RAIZ, RAIZ), 2)


if __name__ == "__main__":
    unittest.main()
