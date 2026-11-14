"""Fundos do modo escuro (Padrão, Ônix e os coloridos): só os cinzas de fundo mudam; texto, destaque e o modo claro não."""
import os
import tempfile
import unittest

import dados

try:
    import ui_base
except ImportError as erro:  # sem tkinter/customtkinter/Pillow neste ambiente: o módulo todo é pulado
    raise unittest.SkipTest(f"interface indisponível: {erro}")


def _nivel(hexa):
    return round(sum(int(hexa[i:i + 2], 16) for i in (1, 3, 5)) / 3)


class FundosTests(unittest.TestCase):
    def tearDown(self):
        ui_base.definir_fundo(ui_base.FUNDO_PADRAO)

    def test_padrao_nao_muda_nada(self):
        for cor in ("gray14", "gray24", "#343638", "gray90", "#1f6aa5", "transparent"):
            self.assertEqual(ui_base.cor_no_fundo(cor, "padrao"), cor)

    def test_onix_deixa_a_janela_preta_e_mantem_a_hierarquia(self):
        f = lambda c: ui_base.cor_no_fundo(c, "onix")
        self.assertEqual(f("gray14"), "#000000")  # fundo da janela
        painel, cartao, hover, botao = (_nivel(f(c)) for c in ("gray17", "gray24", "gray29", "gray32"))
        self.assertLess(painel, cartao)  # o cartão continua mais claro que o painel
        self.assertLess(cartao, hover)
        self.assertLess(hover, botao)
        self.assertLessEqual(max(painel, cartao, hover, botao), 40)  # tudo bem escuro

    def test_texto_claro_e_cores_com_matiz_ficam_iguais(self):
        for fundo in ui_base.FUNDOS:
            for cor in ("gray70", "gray90", "gray80", "gray", "#dce4ee", "#1f6aa5", "#e0a030", "transparent", "white"):
                self.assertEqual(ui_base.cor_no_fundo(cor, fundo), cor, (fundo, cor))

    def test_fundos_coloridos_tem_matiz_e_continuam_escuros(self):
        for fundo, (_nome, matiz) in ui_base.FUNDOS.items():
            if matiz is None:
                continue
            janela = ui_base.cor_no_fundo("gray14", fundo)
            r, g, b = (int(janela[i:i + 2], 16) for i in (1, 3, 5))
            self.assertGreater(max(r, g, b) - min(r, g, b), 6, fundo)  # tem cor
            self.assertLess(max(r, g, b), 70, fundo)  # e ainda é um fundo escuro
            self.assertLess(_nivel(janela), _nivel(ui_base.cor_no_fundo("gray24", fundo)), fundo)

    def test_fundo_desconhecido_vira_padrao(self):
        self.assertEqual(ui_base.fundo_valido("nao_existe"), "padrao")
        self.assertEqual(ui_base.fundo_valido(None), "padrao")
        self.assertEqual(ui_base.cor_no_fundo("gray14", "nao_existe"), "gray14")

    def test_amostra_da_paleta_ignora_o_fundo_ativo(self):
        ui_base.definir_fundo("meia_noite")
        amostra = ui_base.cor_da_amostra(14, "padrao")
        self.assertIn(amostra, ui_base._FIXAS)
        self.assertLessEqual(max(abs(int(amostra[i:i + 2], 16) - 36) for i in (1, 3, 5)), 1)  # continua o cinza original

    def test_o_fundo_escolhido_e_guardado_com_o_tema(self):
        with tempfile.TemporaryDirectory() as pasta:
            caminho = os.path.join(pasta, "dados.json")
            modelo = dados.Dados(caminho)
            modelo.definir_tema(fundo="onix")
            modelo.salvar()
            self.assertEqual(dados.Dados(caminho).d["config"]["tema"].get("fundo"), "onix")


if __name__ == "__main__":
    unittest.main()
