"""Esconder a janela na bandeja sem descartar o desenho (janela_oculta.py e o uso dele em ui_core.py)."""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from janela_oculta import JanelaOculta


class ApiFalsa:
    def __init__(self, cloak=True, aba=True):
        self.chamadas = []
        self._cloak, self._aba = cloak, aba

    def hwnd(self, winfo_id):
        self.chamadas.append(("hwnd", winfo_id))
        return 4242

    def cloak(self, hwnd, ligado):
        self.chamadas.append(("cloak", hwnd, ligado))
        return self._cloak

    def aba_da_barra(self, hwnd, mostrar):
        self.chamadas.append(("aba", hwnd, mostrar))
        if self._aba is Exception:
            raise OSError("sem COM")
        return self._aba

    def foco_na_barra(self):
        self.chamadas.append(("foco",))


class AppFalsa:
    def winfo_id(self):
        return 7


def nomes(api):
    return [c[0] for c in api.chamadas if c[0] != "hwnd"]


class JanelaOcultaTests(unittest.TestCase):
    def test_esconder_encobre_tira_o_botao_e_o_foco(self):
        api = ApiFalsa()
        j = JanelaOculta(AppFalsa(), api=api, argv=[])
        self.assertTrue(j.esconder())
        self.assertTrue(j.escondida)
        self.assertEqual(nomes(api), ["cloak", "aba", "foco"])
        self.assertIn(("cloak", 4242, True), api.chamadas)
        self.assertIn(("aba", 4242, False), api.chamadas)

    def test_mostrar_desfaz_na_ordem_inversa(self):
        api = ApiFalsa()
        j = JanelaOculta(AppFalsa(), api=api, argv=[])
        j.esconder()
        api.chamadas.clear()
        j.mostrar()
        self.assertFalse(j.escondida)
        self.assertEqual(nomes(api), ["cloak", "aba"])
        self.assertIn(("cloak", 4242, False), api.chamadas)
        self.assertIn(("aba", 4242, True), api.chamadas)

    def test_se_o_dwm_recusar_o_cloak_quem_chama_usa_withdraw(self):
        api = ApiFalsa(cloak=False)
        j = JanelaOculta(AppFalsa(), api=api, argv=[])
        self.assertFalse(j.esconder())
        self.assertFalse(j.escondida)
        self.assertEqual(nomes(api), ["cloak"])  # nada de tirar botão ou foco de uma janela que continua à vista

    def test_falha_ao_tirar_o_botao_nao_desfaz_o_encobrimento(self):
        api = ApiFalsa(aba=Exception)
        j = JanelaOculta(AppFalsa(), api=api, argv=[])
        self.assertTrue(j.esconder())
        self.assertIn("foco", nomes(api))  # o passo seguinte ainda roda
        j.mostrar()  # e reexibir também sobrevive à falha do botão
        self.assertFalse(j.escondida)

    def test_excecao_no_cloak_desliga_o_recurso_para_nao_repetir(self):
        class Quebrada(ApiFalsa):
            def cloak(self, hwnd, ligado):
                raise OSError("dwmapi")
        j = JanelaOculta(AppFalsa(), api=Quebrada(), argv=[])
        self.assertFalse(j.esconder())
        self.assertFalse(j.disponivel)

    def test_sem_cloak_na_linha_de_comando_desliga(self):
        j = JanelaOculta(AppFalsa(), api=ApiFalsa(), argv=["main.py", "--sem-cloak"])
        self.assertFalse(j.disponivel)
        self.assertFalse(j.esconder())

    def test_sem_api_nao_escondeu(self):
        j = JanelaOculta(AppFalsa(), api=None, argv=[])
        if not sys.platform.startswith("win"):
            self.assertFalse(j.disponivel)
        self.assertFalse(JanelaOculta(AppFalsa(), api=None, argv=["--sem-cloak"]).esconder())

    def test_mostrar_sem_estar_encoberta_nao_faz_nada(self):
        api = ApiFalsa()
        j = JanelaOculta(AppFalsa(), api=api, argv=[])
        j.mostrar()
        self.assertEqual(api.chamadas, [])

    def test_esconder_duas_vezes_nao_encobre_de_novo(self):
        api = ApiFalsa()
        j = JanelaOculta(AppFalsa(), api=api, argv=[])
        self.assertTrue(j.esconder())
        self.assertFalse(j.esconder())


try:
    import ui_core
except Exception:  # sem tkinter/customtkinter (ambiente sem tela)
    ui_core = None


@unittest.skipIf(ui_core is None, "interface indisponível neste ambiente")
class UsoNaJanelaTests(unittest.TestCase):
    """Os dois métodos de ui_core que decidem entre cloak e withdraw, sobre uma janela de mentira."""

    class Janela:
        def __init__(self, oculta):
            self._janela_oculta = oculta
            self.eventos = []

        def withdraw(self):
            self.eventos.append("withdraw")

        def _fora_da_tela(self):
            self.eventos.append("fora_da_tela")

        def _na_tela(self):
            self.eventos.append("na_tela")

        def update_idletasks(self):
            self.eventos.append("update_idletasks")

        def winfo_viewable(self):
            return True

        _esconder_na_bandeja = ui_core.AppCoreMixin._esconder_na_bandeja if ui_core else None
        _exibir_pintada = ui_core.AppCoreMixin._exibir_pintada if ui_core else None
        _visivel_para_o_usuario = ui_core.AppCoreMixin._visivel_para_o_usuario if ui_core else None

    def test_com_cloak_a_janela_vai_para_fora_da_tela_e_nao_e_escondida(self):
        j = self.Janela(JanelaOculta(AppFalsa(), api=ApiFalsa(), argv=[]))
        j._esconder_na_bandeja()
        self.assertEqual(j.eventos, ["fora_da_tela"])
        self.assertFalse(j._visivel_para_o_usuario())  # encoberta: para avisos e animações ela está escondida

    def test_sem_cloak_cai_no_withdraw(self):
        j = self.Janela(JanelaOculta(AppFalsa(), api=ApiFalsa(cloak=False), argv=[]))
        j._esconder_na_bandeja()
        self.assertEqual(j.eventos, ["withdraw"])
        self.assertTrue(j._visivel_para_o_usuario())

    def test_reabrir_poe_na_tela_antes_de_aparecer(self):
        api = ApiFalsa()
        j = self.Janela(JanelaOculta(AppFalsa(), api=api, argv=[]))
        j._esconder_na_bandeja()
        j.eventos.clear()
        api.chamadas.clear()
        j._exibir_pintada()
        self.assertEqual(j.eventos, ["na_tela", "update_idletasks"])
        self.assertEqual(nomes(api), ["cloak", "aba"])  # o cloak só sai depois de a janela estar na posição
        self.assertTrue(j._visivel_para_o_usuario())


if __name__ == "__main__":
    unittest.main()
