"""A versão mostrada no app (tela_base.VERSAO_APP) tem de ser a do pyproject.toml, que é a do APK e do Release.
Já houve uma entrega em que as duas ficaram diferentes e o app dizia estar numa versão antiga."""
import os
import re
import unittest

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _ler(*partes):
    with open(os.path.join(RAIZ, *partes), encoding="utf-8") as f:
        return f.read()


class VersaoTests(unittest.TestCase):
    def test_versao_do_app_igual_a_do_pyproject(self):
        app = re.search(r'^VERSAO_APP = "([^"]+)"', _ler("src", "tela_base.py"), re.M).group(1)
        projeto = re.search(r'^version = "([^"]+)"', _ler("pyproject.toml"), re.M).group(1)
        self.assertEqual(app, projeto)

    def test_leia_me_comeca_pela_versao_atual(self):
        projeto = re.search(r'^version = "([^"]+)"', _ler("pyproject.toml"), re.M).group(1)
        with open(os.path.join(os.path.dirname(RAIZ), "LEIA-ME.md"), encoding="utf-8") as f:
            leia = f.read()
        self.assertEqual(re.search(r"^## (\d+\.\d+\.\d+)", leia, re.M).group(1), projeto)


if __name__ == "__main__":
    unittest.main()
