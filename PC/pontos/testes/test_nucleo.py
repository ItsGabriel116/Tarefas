"""O núcleo (regras, dados, sincronização) tem de ser IDÊNTICO no PC e no celular.

Cada projeto traz o mesmo NUCLEO.sha256. Se um arquivo do núcleo mudou aqui e o hash não foi atualizado, ou se o
hash foi atualizado num projeto e o arquivo não foi copiado para o outro, este teste falha."""
import os
import sys
import unittest

import dados

PASTA = os.path.dirname(os.path.abspath(dados.__file__))
RAIZ = os.path.dirname(PASTA) if os.path.basename(PASTA) == "src" else PASTA
for caminho in (RAIZ, PASTA):
    if caminho not in sys.path:
        sys.path.insert(0, caminho)
import atualizar_nucleo  # noqa: E402


class NucleoIgualNosDoisProjetosTests(unittest.TestCase):
    def test_arquivos_do_nucleo_batem_com_o_hash(self):
        atuais = atualizar_nucleo.calcular(PASTA)
        esperados = atualizar_nucleo.ler(PASTA)
        self.assertTrue(esperados, "NUCLEO.sha256 não encontrado em " + PASTA)
        diferentes = sorted(n for n in set(atuais) | set(esperados) if atuais.get(n) != esperados.get(n))
        self.assertEqual(
            diferentes, [],
            "Arquivos do núcleo diferentes do NUCLEO.sha256: %s. Se a mudança foi proposital, rode "
            "python atualizar_nucleo.py e copie estes arquivos para o OUTRO projeto (PC <-> celular)." % diferentes,
        )

    def test_todo_arquivo_listado_existe(self):
        faltam = [n for n in atualizar_nucleo.ler(PASTA) if not os.path.exists(os.path.join(PASTA, n))]
        self.assertEqual(faltam, [])


if __name__ == "__main__":
    unittest.main()
