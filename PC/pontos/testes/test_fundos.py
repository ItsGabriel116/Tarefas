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

    def test_cor_ja_convertida_nao_e_convertida_de_novo(self):
        # um CTkLabel dentro de um quadro_leve (tk.Frame) herda o "bg" já convertido; converter de novo
        # deixava o fundo do nome e da bolinha das tarefas preto até passar o mouse
        for fundo in ui_base.FUNDOS:
            for cor in ("gray17", "gray24", "gray29", "#2b2b2b"):
                uma = ui_base.cor_no_fundo(cor, fundo)
                self.assertEqual(ui_base.cor_no_fundo(uma, fundo), uma, (fundo, cor))

    def test_rotulo_dentro_de_quadro_leve_tem_o_fundo_do_cartao(self):
        import customtkinter as ctk
        try:
            raiz = ctk.CTk()
        except Exception as erro:  # sem tela
            self.skipTest(str(erro))
        try:
            ctk.set_appearance_mode("dark")
            for fundo in ui_base.FUNDOS:
                ui_base.definir_fundo(fundo)
                cartao = ctk.CTkFrame(raiz, fg_color=("gray93", "gray24"))
                linha = ui_base.quadro_leve(cartao)
                rotulo = ctk.CTkLabel(linha, text="tarefa")
                ui_base.descarregar_desenhos()  # o desenho é adiado até o Tk ficar ocioso
                esperado = cartao._apply_appearance_mode(cartao.cget("fg_color"))
                self.assertEqual(linha.cget("bg"), esperado, fundo)
                self.assertEqual(rotulo._canvas.cget("bg"), esperado, fundo)
                cartao.destroy()
        finally:
            raiz.destroy()
            import gc
            gc.collect()  # lixo do Tk coletado na linha principal (ver test_ui_fumaca.tearDown)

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


class DesenhoAdiadoTests(unittest.TestCase):
    def test_desenha_menos_vezes_que_sem_adiar_e_nada_fica_sem_desenho(self):
        import customtkinter as ctk
        try:
            raiz = ctk.CTk()
        except Exception as erro:  # sem tela
            self.skipTest(str(erro))
        original = ctk.CTkLabel.__dict__["_draw"].__wrapped__

        def montar(adiar):
            contagem = {}

            def contar(self, no_color_updates=False):
                contagem[self] = contagem.get(self, 0) + 1
                return original(self, no_color_updates)
            ctk.CTkLabel._draw = ui_base._adiar_desenho(contar) if adiar else contar
            try:
                quadro = ctk.CTkFrame(raiz)
                quadro.pack(fill="both", expand=True)
                rotulos = [ctk.CTkLabel(quadro, text=f"r{i}") for i in range(5)]
                for r in rotulos:
                    r.configure(text="outro", text_color=("gray10", "gray90"))  # mais pedidos de desenho
                    r.pack(fill="x")
                raiz.update()
                self.assertTrue(all(r._canvas.find_all() for r in rotulos))  # todos desenhados
                quadro.destroy()
                return sum(contagem.values())
            finally:
                ctk.CTkLabel._draw = ui_base._adiar_desenho(original)

        try:
            direto, adiado = montar(False), montar(True)
            self.assertLess(adiado, direto)
        finally:
            raiz.destroy()
            import gc
            gc.collect()  # lixo do Tk coletado na linha principal (ver test_ui_fumaca.tearDown)


class DesenhoPendenteDeJanelaFechadaTests(unittest.TestCase):
    def test_fechar_a_janela_tira_os_desenhos_pendentes_dela(self):
        import customtkinter as ctk
        try:
            raiz = ctk.CTk()
        except Exception as erro:  # sem tela
            self.skipTest(str(erro))
        for _ in range(3):
            ctk.CTkLabel(raiz, text="x").pack()
        self.assertGreater(ui_base.desenhos_pendentes(), 0)
        raiz.destroy()  # antes de o Tk ficar ocioso: os desenhos ainda estavam na fila
        self.assertEqual(ui_base.desenhos_pendentes(), 0)  # no Windows, sobrar aqui derrubava o processo depois
        import gc
        gc.collect()
