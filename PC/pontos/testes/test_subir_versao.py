"""subir_versao.py muda a versão em todos os lugares de uma vez (numa cópia temporária, sem tocar nos arquivos reais)."""
import os
import shutil
import sys
import tempfile
import unittest

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RAIZ)
import subir_versao  # noqa: E402


class SubirVersaoTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        for nome in ("versao.py", "LEIA-ME.md", "HISTORICO.md"):
            shutil.copy(os.path.join(RAIZ, nome), self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def test_sobe_os_tres_lugares_e_abre_a_secao_nova(self):
        subir_versao.subir("9.8.7", self.tmp.name)
        self.assertEqual(set(subir_versao.situacao(self.tmp.name).values()), {"9.8.7"})
        with open(os.path.join(self.tmp.name, "HISTORICO.md"), encoding="utf-8") as f:
            self.assertIn("## PC 9.8.7 — (descreva", f.read())
        with open(os.path.join(self.tmp.name, "LEIA-ME.md"), encoding="utf-8") as f:
            self.assertNotIn("9.8.7 — (descreva", f.read())  # o LEIA-ME só muda no título

    def test_recusa_versao_igual_ou_menor_e_formato_ruim(self):
        atual = subir_versao.versao_atual(self.tmp.name)
        with self.assertRaises(ValueError):
            subir_versao.subir(atual, self.tmp.name)
        with self.assertRaises(ValueError):
            subir_versao.subir("1.2", self.tmp.name)
        subir_versao.subir(atual, self.tmp.name, forcar=True)

    def test_regra_de_numeracao_depois_do_9_sobe_o_numero_anterior(self):
        self.assertEqual(subir_versao.proxima("1.3.8"), "1.3.9")
        self.assertEqual(subir_versao.proxima("1.3.9"), "1.4.0")
        self.assertEqual(subir_versao.proxima("1.9.9"), "2.0.0")
        atual = subir_versao.versao_atual(self.tmp.name)
        a, b, _ = atual.split(".")
        for forcar in (False, True):  # x.y.10 é recusado mesmo com --forcar, e a mensagem diz qual é a certa
            with self.assertRaises(ValueError) as erro:
                subir_versao.subir(f"{a}.{b}.10", self.tmp.name, forcar=forcar)
            self.assertIn(subir_versao.proxima(atual), str(erro.exception))
        self.assertEqual(subir_versao.versao_atual(self.tmp.name), atual)

    def test_os_arquivos_reais_concordam(self):
        self.assertEqual(len(set(subir_versao.situacao().values())), 1)


if __name__ == "__main__":
    unittest.main()
