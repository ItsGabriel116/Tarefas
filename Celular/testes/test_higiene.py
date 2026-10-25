"""Higiene do código: nenhum import sem uso (o Python não avisa sozinho e eles se acumulam a cada divisão de arquivo).
Roda junto com os outros testes (no GitHub, antes de gerar o APK). Para silenciar um caso de propósito, ponha
`# noqa` na linha do import (como as reexportações do dados.py)."""
import ast
import os
import re
import unittest

AQUI = os.path.dirname(os.path.abspath(__file__))
PASTAS = ("../src", "../testes")


def _arquivos():
    for pasta in PASTAS:
        base = os.path.normpath(os.path.join(AQUI, pasta))
        for nome in sorted(os.listdir(base)):
            if nome.endswith(".py"):
                yield os.path.join(base, nome)


def _lido(caminho):
    with open(caminho, encoding="utf-8") as f:
        return f.read()


class HigieneTests(unittest.TestCase):
    def test_nenhum_import_sem_uso(self):
        arquivos = {c: _lido(c) for c in _arquivos()}
        modulo = lambda c: os.path.splitext(os.path.basename(c))[0]
        info = {}
        for caminho, texto in arquivos.items():
            arv = ast.parse(texto)
            explicitos, estrelas = set(), set()
            for n in arv.body:
                if isinstance(n, ast.ImportFrom) and n.module:
                    for a in n.names:
                        (estrelas.add(n.module) if a.name == "*" else explicitos.add((n.module, a.name)))
            info[caminho] = (explicitos, estrelas, {x.id for x in ast.walk(arv) if isinstance(x, ast.Name)})

        def usado_por_outro(mod, nome, origem, visto=()):
            if mod in visto:
                return False
            for caminho, texto in arquivos.items():
                if caminho == origem:
                    continue
                explicitos, estrelas, nomes = info[caminho]
                if (mod, nome) in explicitos or re.search(r"(?<![\w])%s\.%s(?![\w])" % (re.escape(mod), re.escape(nome)), texto):
                    return True
                if mod in estrelas and (nome in nomes or usado_por_outro(modulo(caminho), nome, caminho, visto + (mod,))):
                    return True
            return False

        sobras = []
        for caminho, texto in arquivos.items():
            if os.path.basename(caminho) == "dados.py":  # reexporta as regras de propósito
                continue
            linhas = texto.split("\n")
            usados = info[caminho][2]
            for n in ast.parse(texto).body:
                if not isinstance(n, (ast.Import, ast.ImportFrom)) or "noqa" in "\n".join(linhas[n.lineno - 1:n.end_lineno]):
                    continue
                if isinstance(n, ast.ImportFrom) and n.names[0].name == "*":
                    continue
                for a in n.names:
                    nome = (a.asname or a.name).split(".")[0]
                    if nome not in usados and nome != "annotations" and not usado_por_outro(modulo(caminho), nome, caminho):
                        sobras.append(f"{os.path.basename(caminho)}:{n.lineno} {nome}")
        self.assertEqual(sobras, [], "imports sem uso (apague-os ou marque com # noqa se for de propósito)")


if __name__ == "__main__":
    unittest.main()
