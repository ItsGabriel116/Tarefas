"""Esconder a janela na bandeja sem descartar o desenho (janela_oculta.py e o uso dele em ui_core.py)."""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from janela_oculta import (InterceptadorMinimizar, JanelaOculta, SC_MINIMIZE, WM_ACTIVATE, WM_SYSCOMMAND)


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


class ApiDeSubclasseFalsa:
    def __init__(self, falha=False):
        self.instalou, self.focos, self.removeu, self._falha = None, 0, False, falha

    def instalar(self, winfo_id, processar, rastrear=None):
        self.rastrear = rastrear
        if self._falha:
            raise OSError("SetWindowLongPtr")
        self.instalou = (winfo_id, processar)

    def remover(self):
        self.removeu = True

    def foco_na_barra(self):
        self.focos += 1


class InterceptadorMinimizarTests(unittest.TestCase):
    def novo(self, minimiza=True, api=None, argv=()):
        self.eventos = []

        def ao_minimizar():
            self.eventos.append("minimizar")
            return minimiza

        def ao_ativar():
            self.eventos.append("ativar")

        self.api = api or ApiDeSubclasseFalsa()
        return InterceptadorMinimizar(AppFalsa(), ao_minimizar, ao_ativar, api=self.api, argv=list(argv))

    def test_pedido_de_minimizar_e_engolido_e_o_foco_sai_da_janela(self):
        i = self.novo()
        self.assertTrue(i.processar(WM_SYSCOMMAND, SC_MINIMIZE))
        self.assertEqual(self.eventos, ["minimizar"])
        self.assertEqual(self.api.focos, 1)

    def test_o_windows_junta_bits_no_wparam_e_so_conta_o_comando(self):
        i = self.novo()
        self.assertTrue(i.processar(WM_SYSCOMMAND, SC_MINIMIZE | 0x2))  # os 4 bits de baixo são do Windows

    def test_outros_comandos_seguem_para_o_windows(self):
        i = self.novo()
        for comando in (0xF030, 0xF120, 0xF060, 0xF010):  # maximizar, restaurar, fechar, mover
            self.assertFalse(i.processar(WM_SYSCOMMAND, comando), hex(comando))
        self.assertFalse(i.processar(0x000F, 0))  # WM_PAINT
        self.assertEqual(self.eventos, [])

    def test_quando_a_janela_diz_que_nao_trata_o_windows_minimiza(self):
        i = self.novo(minimiza=False)
        self.assertFalse(i.processar(WM_SYSCOMMAND, SC_MINIMIZE))
        self.assertEqual(self.api.focos, 0)

    def test_ativacao_que_restaura_liga_o_rastro_completo_por_uns_segundos(self):
        """Para descobrir em que mensagem o programa morre ao restaurar: a última linha do log aponta a culpada."""
        eventos = []
        i = InterceptadorMinimizar(AppFalsa(), lambda: True, lambda: eventos.append("ativar") or True,
                                   api=ApiDeSubclasseFalsa(), argv=[])
        self.assertFalse(i.rastreando())
        i.processar(WM_ACTIVATE, 1)
        self.assertTrue(i.rastreando())
        i.rastrear_ate = 0.0
        self.assertFalse(i.rastreando())

    def test_ativacao_sem_restaurar_nao_liga_o_rastro(self):
        i = self.novo()  # a ativação de mentira devolve None: a janela não estava minimizada
        i.processar(WM_ACTIVATE, 1)
        self.assertFalse(i.rastreando())

    def test_instalar_entrega_a_funcao_de_rastro_para_a_api(self):
        i = self.novo()
        i.instalar()
        self.assertEqual(self.api.rastrear, i.rastreando)

    def test_ativacao_avisa_a_janela_mas_nao_engole_a_mensagem(self):
        i = self.novo()
        self.assertFalse(i.processar(WM_ACTIVATE, 1))  # WA_ACTIVE
        self.assertFalse(i.processar(WM_ACTIVATE, 2))  # WA_CLICKACTIVE
        self.assertFalse(i.processar(WM_ACTIVATE, 0))  # WA_INACTIVE: não é ativação
        self.assertEqual(self.eventos, ["ativar", "ativar"])

    def test_falha_do_foco_nao_desfaz_o_minimizar(self):
        i = self.novo()
        self.api.foco_na_barra = lambda: (_ for _ in ()).throw(OSError("foco"))
        self.assertTrue(i.processar(WM_SYSCOMMAND, SC_MINIMIZE))

    def test_instala_uma_vez_e_remove(self):
        i = self.novo()
        self.assertTrue(i.instalar())
        self.assertTrue(i.instalar())  # segunda chamada: não instala de novo
        self.assertEqual(self.api.instalou[0], 7)
        self.assertTrue(i.instalado)
        i.remover()
        self.assertTrue(self.api.removeu)
        self.assertFalse(i.instalado)

    def test_falha_ao_instalar_nao_derruba_e_nao_repete(self):
        i = self.novo(api=ApiDeSubclasseFalsa(falha=True))
        self.assertFalse(i.instalar())
        self.assertTrue(i.tentou)
        self.assertFalse(i.instalar())

    def test_opcoes_de_linha_de_comando_desligam(self):
        for opcao in ("--sem-cloak", "--sem-minimizar-falso"):
            i = self.novo(argv=["main.py", opcao])
            self.assertFalse(i.instalar(), opcao)
            self.assertIsNone(self.api.instalou, opcao)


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
            self._minimizada_falsa = False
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
