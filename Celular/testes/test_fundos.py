"""Fundos do modo escuro do celular (fundos.py): mesmas chaves e matizes do PC, hierarquia de superfícies e a escolha
guardada no tema."""
import colorsys
import unittest

import fundos


def luz(cor):
    r, g, b = (int(cor[i:i + 2], 16) / 255 for i in (1, 3, 5))
    return colorsys.rgb_to_hls(r, g, b)[1]


ORDEM = ["surface_container_lowest", "surface", "surface_container_low", "surface_container",
         "surface_container_high", "surface_container_highest"]


class FundosTests(unittest.TestCase):
    def test_padrao_nao_muda_nada(self):
        self.assertEqual(fundos.esquema("padrao"), {})
        self.assertEqual(fundos.esquema(None), {})
        self.assertEqual(fundos.fundo_valido("nao_existe"), "padrao")

    def test_onix_e_preto_total_e_neutro(self):
        e = fundos.esquema("onix")
        self.assertEqual(e["surface"], "#000000")
        for cor in e.values():
            self.assertEqual(cor[1:3], cor[3:5])  # cinzas: r == g == b
            self.assertEqual(cor[3:5], cor[5:7])

    def test_a_hierarquia_das_superficies_e_a_mesma_em_todos_os_fundos(self):
        for chave in fundos.FUNDOS:
            if chave == "padrao":
                continue
            e = fundos.esquema(chave)
            niveis = [luz(e[campo]) for campo in ORDEM]
            self.assertEqual(niveis, sorted(niveis), chave)
            self.assertLess(max(niveis), 0.25, f"{chave} deixou de ser escuro")

    def test_fundos_coloridos_tem_cor_e_sao_diferentes_entre_si(self):
        amostras = {chave: fundos.amostra(chave) for chave in fundos.FUNDOS}
        self.assertEqual(len(set(amostras.values())), len(amostras))
        for chave, (_, matiz) in fundos.FUNDOS.items():
            if matiz is not None:
                cor = fundos.esquema(chave)["surface_container_high"]
                self.assertNotEqual(cor[1:3], cor[5:7], f"{chave} ficou sem cor")


if __name__ == "__main__":
    unittest.main()
