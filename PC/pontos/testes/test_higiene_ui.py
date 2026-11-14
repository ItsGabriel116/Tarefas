"""Higiene da interface do PC: imports explícitos, avisos centralizados e (se o pyflakes estiver instalado) nenhum
nome inexistente. Com `from ui_base import *` um nome errado só aparecia ao executar aquela linha."""
import glob
import os
import re
import unittest

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ARQUIVOS = sorted(glob.glob(os.path.join(RAIZ, "ui_*.py"))) + [os.path.join(RAIZ, n) for n in ("app.py", "main.py")]


def _ler(caminho):
    with open(caminho, encoding="utf-8") as f:
        return f.read()


class HigieneDaInterfaceTests(unittest.TestCase):
    def test_sem_import_estrela(self):
        com = [os.path.basename(a) for a in ARQUIVOS if re.search(r"^from \S+ import \*", _ler(a), re.M)]
        self.assertEqual(com, [])

    def test_avisos_so_pelo_ui_avisos(self):
        fora = [os.path.basename(a) for a in ARQUIVOS
                if os.path.basename(a) != "ui_avisos.py" and re.search(r"\bmessagebox\.", _ler(a))]
        self.assertEqual(fora, [], "use avisos.aviso/info/confirmar (ui_avisos.py) em vez do messagebox")

    def test_nenhum_nome_inexistente(self):
        try:
            from pyflakes import checker, messages
        except ImportError:
            self.skipTest("pyflakes não instalado (pip install pyflakes); o GitHub roda este teste")
        import ast
        problemas = []
        for arq in ARQUIVOS + sorted(glob.glob(os.path.join(RAIZ, "*.py"))):
            for m in checker.Checker(ast.parse(_ler(arq)), arq).messages:
                if isinstance(m, messages.UndefinedName):
                    problemas.append(f"{os.path.basename(arq)}:{m.lineno} {m.message_args[0]}")
        self.assertEqual(sorted(set(problemas)), [])


if __name__ == "__main__":
    unittest.main()
