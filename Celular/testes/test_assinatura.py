"""sync_assinatura: pareamento (chave comum sem trafegar) e assinatura dos pedidos. Arquivo igual no PC e no celular."""
import unittest

import sync_assinatura as a


class AssinaturaTests(unittest.TestCase):
    def test_os_dois_lados_chegam_a_mesma_chave_e_ela_muda_a_cada_pareamento(self):
        x, pub_x = a.novo_par()
        y, pub_y = a.novo_par()
        chave = a.chave_comum(x, pub_y)
        self.assertEqual(chave, a.chave_comum(y, pub_x))
        self.assertEqual(len(chave), 64)
        z, pub_z = a.novo_par()
        self.assertNotEqual(chave, a.chave_comum(z, pub_y))

    def test_numero_publico_invalido_e_recusado(self):
        x, _ = a.novo_par()
        for ruim in ("0", "1", "", "xyz", None, "%x" % (a._P - 1), "%x" % a._P):
            with self.assertRaises(ValueError):
                a.chave_comum(x, ruim)

    def test_prova_depende_do_codigo_e_do_papel(self):
        chave = "ab" * 32
        self.assertTrue(a.confere(a.prova(chave, "pc", "123456"), a.prova(chave, "pc", " 123456 ")))
        self.assertFalse(a.confere(a.prova(chave, "pc", "123456"), a.prova(chave, "pc", "123457")))
        self.assertFalse(a.confere(a.prova(chave, "pc", "123456"), a.prova(chave, "celular", "123456")))
        self.assertFalse(a.confere(a.prova(chave, "pc", "123456"), None))

    def test_assinatura_cobre_momento_caminho_e_corpo(self):
        chave = "cd" * 32
        base = a.assinar(chave, 10, "/sync", b"{}")
        self.assertEqual(base, a.assinar(chave, "10", "/sync", b"{}"))
        for outro in (a.assinar(chave, 11, "/sync", b"{}"), a.assinar(chave, 10, "/rev", b"{}"),
                      a.assinar(chave, 10, "/sync", b"{ }"), a.assinar("ef" * 32, 10, "/sync", b"{}")):
            self.assertNotEqual(base, outro)

    def test_marca_do_codigo_nao_revela_o_codigo(self):
        self.assertEqual(a.marca_do_codigo("123456"), a.marca_do_codigo(" 123456"))
        self.assertNotEqual(a.marca_do_codigo("123456"), a.marca_do_codigo("654321"))
        self.assertNotIn("123456", a.marca_do_codigo("123456"))


if __name__ == "__main__":
    unittest.main()
