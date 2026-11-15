"""subir_versao.py muda a versão nos três lugares de uma vez (numa cópia temporária, sem tocar nos arquivos reais)."""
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
        self.raiz = os.path.join(self.tmp.name, "Celular")
        os.makedirs(os.path.join(self.raiz, "src"))
        shutil.copy(os.path.join(RAIZ, "pyproject.toml"), self.raiz)
        shutil.copy(os.path.join(RAIZ, "src", "tela_base.py"), os.path.join(self.raiz, "src"))
        shutil.copy(os.path.join(os.path.dirname(RAIZ), "LEIA-ME.md"), self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def test_sobe_os_tres_lugares_e_abre_a_secao_nova(self):
        subir_versao.subir("9.8.7", self.raiz)
        valores = subir_versao.situacao(self.raiz)
        self.assertEqual(set(valores.values()), {"9.8.7"})
        with open(os.path.join(self.tmp.name, "LEIA-ME.md"), encoding="utf-8") as f:
            self.assertIn("## 9.8.7\n\n- (descreva", f.read())

    def test_recusa_versao_igual_ou_menor_e_formato_ruim(self):
        atual = subir_versao.situacao(self.raiz)["pyproject.toml"]
        with self.assertRaises(ValueError):
            subir_versao.subir(atual, self.raiz)
        with self.assertRaises(ValueError):
            subir_versao.subir("1.2", self.raiz)
        subir_versao.subir(atual, self.raiz, forcar=True)  # de propósito: aceita

    def test_regra_de_numeracao_depois_do_9_sobe_o_numero_anterior(self):
        self.assertEqual(subir_versao.proxima("1.3.8"), "1.3.9")
        self.assertEqual(subir_versao.proxima("1.3.9"), "1.4.0")
        self.assertEqual(subir_versao.proxima("1.9.9"), "2.0.0")
        atual = subir_versao.situacao(self.raiz)["pyproject.toml"]
        a, b, _ = atual.split(".")
        for forcar in (False, True):  # x.y.10 é recusado mesmo com --forcar, e a mensagem diz qual é a certa
            with self.assertRaises(ValueError) as erro:
                subir_versao.subir(f"{a}.{b}.10", self.raiz, forcar=forcar)
            self.assertIn(subir_versao.proxima(atual), str(erro.exception))
        self.assertEqual(subir_versao.situacao(self.raiz)["pyproject.toml"], atual)

    def test_os_arquivos_reais_concordam(self):
        self.assertEqual(len(set(subir_versao.situacao().values())), 1)


if __name__ == "__main__":
    unittest.main()
