"""Abertura da janela sem o quadro meio desenhado: a janela só fica visível depois de o Tk terminar de pintar."""
import sys
import time
import types
import unittest
from unittest import mock

try:
    import ui_core
    from janela_oculta import InterceptadorMinimizar, JanelaOculta
    from ui_core import AppCoreMixin, FORA_DA_TELA, INTERVALO_FILA_MS
except ImportError as erro:  # sem tkinter/customtkinter/Pillow neste ambiente
    raise unittest.SkipTest(f"interface indisponível: {erro}")


class ApiDeCloakFalsa:
    def __init__(self, cloak=True):
        self.chamadas, self._cloak = [], cloak

    def hwnd(self, winfo_id):
        return 99

    def cloak(self, hwnd, ligado):
        self.chamadas.append(("cloak", ligado))
        return self._cloak

    def aba_da_barra(self, hwnd, mostrar):
        self.chamadas.append(("aba", mostrar))
        return True

    def foco_na_barra(self):
        self.chamadas.append(("foco",))


class JanelaFalsa:
    def __init__(self, titulo_pronto=(True,), estado="normal", calma=(True,)):
        self.titulo_pronto, self.estado, self.calma = list(titulo_pronto), estado, list(calma)
        self.chamadas, self.agendadas = [], []
        self._inicio_abertura = 0.0
        self._posicao_janela = None
        self._janela_oculta = JanelaOculta(self, argv=["--sem-cloak"])  # o caminho do withdraw; o do cloak tem testes próprios
        self._minimizada_falsa = False
        self._ativacao_pendente = False
        self._encerrando = False
        self._interceptador = InterceptadorMinimizar(self, self._minimizar_sem_preto, self._ao_ativar_janela, argv=["--sem-cloak"])
        self.x, self.y, self.largura, self.altura, self.tela = 120, 80, 1080, 720, (1920, 1080)

    def _barra_de_titulo_pronta(self):
        return self.titulo_pronto.pop(0) if len(self.titulo_pronto) > 1 else self.titulo_pronto[0]

    def _janela_calma(self):
        return self.calma.pop(0) if len(self.calma) > 1 else self.calma[0]

    def state(self):
        return self.estado

    def deiconify(self):
        self.chamadas.append("deiconify")
        self.estado = "normal"

    def update(self):
        self.chamadas.append("update")

    def update_idletasks(self):
        self.chamadas.append("update_idletasks")

    def winfo_id(self):
        return 7

    def winfo_viewable(self):
        return self.estado == "normal"

    def attributes(self, nome, valor=None):  # o programa não pode mexer na transparência
        raise AssertionError("a janela não deve usar -alpha")

    def wm_geometry(self, texto):
        self.chamadas.append(("pos", texto))
        x, y = texto[1:].replace("+-", "+ -").split("+")
        self.x, self.y = int(x), int(y)

    def winfo_x(self):
        return self.x

    def winfo_y(self):
        return self.y

    def winfo_width(self):
        return self.largura

    def winfo_height(self):
        return self.altura

    def winfo_screenwidth(self):
        return self.tela[0]

    def winfo_screenheight(self):
        return self.tela[1]

    def after(self, ms, func):
        self.agendadas.append((ms, func))

    def after_idle(self, func):
        self.agendadas.append(("idle", func))

    def withdraw(self):
        self.chamadas.append("withdraw")
        self.estado = "withdrawn"

    def _sair(self):
        self.chamadas.append("sair")

    def _registrar_estado_da_abertura(self):
        self.chamadas.append("diagnostico")

    _revelar_janela = AppCoreMixin._revelar_janela
    _fora_da_tela = AppCoreMixin._fora_da_tela
    _esta_fora_da_tela = AppCoreMixin._esta_fora_da_tela
    _na_tela = AppCoreMixin._na_tela
    _terminar_revelacao = AppCoreMixin._terminar_revelacao
    _exibir_pintada = AppCoreMixin._exibir_pintada
    _fechar = AppCoreMixin._fechar
    _instalar_interceptador = AppCoreMixin._instalar_interceptador
    _minimizar_sem_preto = AppCoreMixin._minimizar_sem_preto
    _restaurar_minimizacao_falsa = AppCoreMixin._restaurar_minimizacao_falsa
    _ao_ativar_janela = AppCoreMixin._ao_ativar_janela
    _vigiar_ativacao = AppCoreMixin._vigiar_ativacao
    _esconder_na_bandeja = AppCoreMixin._esconder_na_bandeja
    _visivel_para_o_usuario = AppCoreMixin._visivel_para_o_usuario
    _intervalo_fila_ui = AppCoreMixin._intervalo_fila_ui


FORA_POS = ("pos", f"+{FORA_DA_TELA}+{FORA_DA_TELA}")


class RevelarJanelaTests(unittest.TestCase):
    def test_pinta_fora_da_tela_e_so_entra_na_tela_na_segunda_etapa(self):
        j = JanelaFalsa()
        j._revelar_janela()
        # etapa 1: garante que está fora da tela e pinta; ainda NÃO entra na tela
        self.assertEqual(j.chamadas, ["diagnostico", FORA_POS, "update"])
        self.assertEqual([ms for ms, _ in j.agendadas], [ui_core.PINTURA_FINAL_MS])
        j.agendadas.pop()[1]()  # etapa 2
        self.assertEqual(j.chamadas[3:], ["update", "update_idletasks", ("pos", "+420+180")])  # centralizada

    def test_espera_o_customtkinter_terminar_a_barra_de_titulo(self):
        j = JanelaFalsa(titulo_pronto=(False, False, True))
        j._revelar_janela()
        self.assertEqual(j.chamadas, [])  # barra ainda sendo pintada: nada de pintar nem revelar
        self.assertEqual(j.agendadas[0][0], ui_core.INTERVALO_REVELAR_MS)
        j.agendadas.pop()[1]()  # segunda tentativa: ainda não
        j.agendadas.pop()[1]()  # terceira: pronta
        self.assertEqual(j.chamadas, ["diagnostico", FORA_POS, "update"])

    def test_espera_a_janela_ficar_calma_depois_de_ser_reexibida(self):
        j = JanelaFalsa(calma=(False, False, True))  # a janela foi escondida/reexibida há pouco
        j._revelar_janela()
        self.assertEqual(j.chamadas, [])
        j.agendadas.pop()[1]()
        self.assertEqual(j.chamadas, [])
        j.agendadas.pop()[1]()
        self.assertEqual(j.chamadas, ["diagnostico", FORA_POS, "update"])

    def test_desiste_de_esperar_depois_de_cerca_de_um_segundo_e_meio(self):
        j = JanelaFalsa(titulo_pronto=(False,), calma=(False,))
        j._revelar_janela(tentativas=ui_core.TENTATIVAS_REVELAR)
        self.assertEqual(j.chamadas, ["diagnostico", FORA_POS, "update"])

    def test_reexibe_se_o_ajuste_da_barra_a_deixou_escondida(self):
        j = JanelaFalsa(estado="withdrawn")
        j._revelar_janela()
        self.assertEqual(j.chamadas, ["diagnostico", FORA_POS, "deiconify", "update"])

    def test_inicio_na_bandeja_nao_espera_nem_pinta(self):
        j = JanelaFalsa(estado="withdrawn")
        j._revelar_janela(pintar=False)
        self.assertEqual(j.chamadas, ["update_idletasks"])  # continua transparente: _exibir_pintada a revela
        self.assertEqual(j.agendadas, [])


class ReabrirDaBandejaTests(unittest.TestCase):
    def test_janela_escondida_volta_fora_da_tela_e_so_depois_entra(self):
        j = JanelaFalsa(estado="withdrawn")
        j._posicao_janela = (300, 200)
        j._exibir_pintada()
        self.assertEqual(j.chamadas, [FORA_POS, "deiconify", "update"])  # ainda sem entrar na tela
        self.assertEqual([ms for ms, _ in j.agendadas], [60])
        j.agendadas.pop()[1]()
        self.assertEqual(j.chamadas[3:], ["update", ("pos", "+300+200")])

    def test_janela_ja_visivel_nao_pisca(self):
        j = JanelaFalsa(estado="normal")
        j._exibir_pintada()
        self.assertEqual(j.chamadas, ["deiconify"])  # nada de mover
        self.assertEqual(j.agendadas, [])

    def test_janela_reaberta_no_meio_da_abertura_nao_fica_fora_da_vista(self):
        j = JanelaFalsa(estado="normal")
        j.x = j.y = FORA_DA_TELA
        j._exibir_pintada()
        self.assertEqual(j.chamadas[-1], ("pos", "+420+180"))


class FecharParaABandejaTests(unittest.TestCase):
    def test_guarda_a_posicao_e_esconde_sem_transparencia(self):
        j = JanelaFalsa()
        j._bandeja = types.SimpleNamespace(ativa=True)
        j._fechar()
        self.assertEqual(j.chamadas, ["withdraw"])
        self.assertEqual(j._posicao_janela, (120, 80))

    def test_fechada_antes_de_entrar_na_tela_nao_guarda_a_posicao_de_fora(self):
        j = JanelaFalsa()
        j.x = j.y = FORA_DA_TELA
        j._bandeja = types.SimpleNamespace(ativa=True)
        j._fechar()
        self.assertIsNone(j._posicao_janela)

    def test_sem_bandeja_encerra_o_programa(self):
        j = JanelaFalsa()
        j._bandeja = None
        j._fechar()
        self.assertEqual(j.chamadas, ["sair"])

    def test_reabrir_depois_de_fechar_volta_no_mesmo_lugar(self):
        j = JanelaFalsa()
        j._bandeja = types.SimpleNamespace(ativa=True)
        j._fechar()
        j.chamadas.clear()
        j._exibir_pintada()
        self.assertEqual(j.chamadas, [FORA_POS, "deiconify", "update"])
        j.agendadas.pop()[1]()
        self.assertEqual(j.chamadas[-1], ("pos", "+120+80"))

    def test_com_cloak_fechar_guarda_a_posicao_leva_para_fora_e_nao_faz_withdraw(self):
        api = ApiDeCloakFalsa()
        j = JanelaFalsa()
        j._janela_oculta = JanelaOculta(j, api=api, argv=[])
        j._bandeja = types.SimpleNamespace(ativa=True)
        j._fechar()
        self.assertEqual(j.chamadas, [FORA_POS])  # sem withdraw: o Windows não descarta o desenho
        self.assertEqual(j._posicao_janela, (120, 80))
        self.assertIn(("cloak", True), api.chamadas)
        self.assertFalse(j._visivel_para_o_usuario())

    def test_com_cloak_reabrir_poe_na_posicao_e_so_depois_descobre(self):
        api = ApiDeCloakFalsa()
        j = JanelaFalsa()
        j._janela_oculta = JanelaOculta(j, api=api, argv=[])
        j._bandeja = types.SimpleNamespace(ativa=True)
        j._fechar()
        j.chamadas.clear()
        api.chamadas.clear()
        j._exibir_pintada()
        self.assertEqual(j.chamadas, [("pos", "+120+80"), "update_idletasks"])
        self.assertEqual(api.chamadas, [("cloak", False), ("aba", True)])
        self.assertEqual(j.agendadas, [])  # nada de esperar 60 ms nem de repintar
        self.assertTrue(j._visivel_para_o_usuario())

    def test_cloak_recusado_volta_ao_withdraw(self):
        j = JanelaFalsa()
        j._janela_oculta = JanelaOculta(j, api=ApiDeCloakFalsa(cloak=False), argv=[])
        j._bandeja = types.SimpleNamespace(ativa=True)
        j._fechar()
        self.assertEqual(j.chamadas, ["withdraw"])

    def test_minimizar_leva_para_fora_da_tela_sem_minimizar_de_verdade(self):
        """Vídeo de 28/11/2026: minimizar e restaurar pela barra de tarefas deixava a janela preta e pintada aos pedaços."""
        j = JanelaFalsa()
        self.assertTrue(j._minimizar_sem_preto())
        self.assertEqual(j.chamadas, [FORA_POS])  # sem iconify nem withdraw: o Windows não descarta o desenho
        self.assertEqual(j._posicao_janela, (120, 80))
        self.assertTrue(j._minimizada_falsa)
        self.assertEqual(j.estado, "normal")
        self.assertFalse(j._visivel_para_o_usuario())

    def test_minimizar_duas_vezes_nao_perde_a_posicao(self):
        j = JanelaFalsa()
        j._minimizar_sem_preto()
        self.assertTrue(j._minimizar_sem_preto())
        self.assertEqual(j._posicao_janela, (120, 80))  # não guardou a posição de fora da tela

    def test_janela_maximizada_ou_ja_escondida_fica_com_o_windows(self):
        for estado in ("zoomed", "iconic", "withdrawn"):
            j = JanelaFalsa(estado=estado)
            self.assertFalse(j._minimizar_sem_preto(), estado)
            self.assertEqual(j.chamadas, [], estado)
            self.assertFalse(j._minimizada_falsa, estado)

    def test_ativar_a_janela_minimizada_volta_para_a_posicao_ja_pintada(self):
        j = JanelaFalsa()
        j._minimizar_sem_preto()
        j.chamadas.clear()
        self.assertTrue(j._ao_ativar_janela())  # o clique no botão da barra de tarefas (WM_ACTIVATE)
        # De dentro do WNDPROC não se chama o Tk (nem after_idle): isso derrubava o programa (0xc0000409, 28/11/2026).
        self.assertEqual((j.chamadas, j.agendadas), ([], []))
        self.assertTrue(j._ativacao_pendente)
        j._vigiar_ativacao()  # o laço comum do Tk, fora do WNDPROC
        self.assertEqual(j.chamadas, [("pos", "+120+80"), "update_idletasks"])
        self.assertFalse(j._minimizada_falsa)
        self.assertFalse(j._ativacao_pendente)
        self.assertTrue(j._visivel_para_o_usuario())
        self.assertEqual([ms for ms, _ in j.agendadas], [ui_core.VIGIA_ATIVACAO_MS])  # segue vigiando

    def test_vigia_sem_ativacao_pendente_so_reagenda(self):
        j = JanelaFalsa()
        j._vigiar_ativacao()
        self.assertEqual(j.chamadas, [])
        self.assertEqual([ms for ms, _ in j.agendadas], [ui_core.VIGIA_ATIVACAO_MS])

    def test_vigia_para_quando_o_programa_encerra(self):
        j = JanelaFalsa()
        j._encerrando = True
        j._vigiar_ativacao()
        self.assertEqual(j.agendadas, [])

    def test_ativar_sem_estar_minimizada_nao_faz_nada(self):
        j = JanelaFalsa()
        j._ao_ativar_janela()
        self.assertEqual((j.chamadas, j.agendadas), ([], []))

    def test_reabrir_pela_bandeja_ou_atalho_tambem_restaura_a_minimizada(self):
        j = JanelaFalsa()
        j._minimizar_sem_preto()
        j.chamadas.clear()
        j._exibir_pintada()
        self.assertEqual(j.chamadas, [("pos", "+120+80"), "update_idletasks"])
        self.assertFalse(j._minimizada_falsa)

    def test_pedido_de_abrir_nao_espera_mais_que_100_ms(self):
        j = JanelaFalsa(estado="withdrawn")
        self.assertEqual(j._intervalo_fila_ui(), INTERVALO_FILA_MS)
        self.assertLessEqual(INTERVALO_FILA_MS, 100)


class JanelaCalmaTests(unittest.TestCase):
    def _janela(self, ultimo_mapa):
        return types.SimpleNamespace(_ultimo_mapa=ultimo_mapa, _mapas=0)

    def test_calma_so_depois_do_silencio(self):
        agora = time.perf_counter()
        self.assertFalse(AppCoreMixin._janela_calma(self._janela(agora - ui_core.SILENCIO_JANELA_S / 3)))
        self.assertTrue(AppCoreMixin._janela_calma(self._janela(agora - 0.5)))

    def test_so_os_eventos_da_propria_janela_contam(self):
        j = self._janela(0.0)
        AppCoreMixin._anotar_mapa(j, types.SimpleNamespace(widget=object()))  # um widget filho
        self.assertEqual((j._mapas, j._ultimo_mapa), (0, 0.0))
        AppCoreMixin._anotar_mapa(j, types.SimpleNamespace(widget=j))
        self.assertEqual(j._mapas, 1)
        self.assertGreater(j._ultimo_mapa, 0.0)


class BarraDeTituloProntaTests(unittest.TestCase):
    def _janela(self, **atributos):
        j = types_simples(**atributos)
        return AppCoreMixin._barra_de_titulo_pronta(j)

    def test_fora_do_windows_nao_espera(self):
        with mock.patch.object(sys, "platform", "linux"):
            self.assertTrue(self._janela())

    def test_no_windows_espera_o_customtkinter_guardar_o_estado(self):
        with mock.patch.object(sys, "platform", "win32"):
            base = dict(_deactivate_windows_window_header_manipulation=False)
            self.assertFalse(self._janela(**base, _state_before_windows_set_titlebar_color=None))
            self.assertTrue(self._janela(**base, _state_before_windows_set_titlebar_color="normal"))
            self.assertTrue(self._janela(**base, _state_before_windows_set_titlebar_color="withdrawn"))

    def test_ajuste_desligado_no_customtkinter_nao_espera(self):
        with mock.patch.object(sys, "platform", "win32"):
            self.assertTrue(self._janela(_deactivate_windows_window_header_manipulation=True))


class OpacidadeTests(unittest.TestCase):
    def test_nenhum_codigo_do_programa_usa_transparencia_da_janela(self):
        """-alpha liga WS_EX_LAYERED no Windows: superfície preta repintada aos poucos (1.3.2, mesmo com 0,99)."""
        import glob
        import os
        import re
        raiz = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        for caminho in glob.glob(os.path.join(raiz, "*.py")):
            if os.path.basename(caminho) == "medicao_reabertura.py":  # exceção: ver o teste abaixo
                continue
            with open(caminho, encoding="utf-8") as f:
                texto = f.read()
            codigo = "\n".join(l for l in texto.splitlines() if not l.lstrip().startswith("#"))
            self.assertIsNone(re.search(r'["\']-alpha["\']', codigo), os.path.basename(caminho))

    def test_so_a_medicao_usa_transparencia_e_so_com_a_opcao_de_diagnostico(self):
        """O modo --medir-reabertura testa o -alpha de propósito (é uma das estratégias medidas). A exceção só vale
        enquanto esse módulo for chamado apenas pelo main.py, atrás da opção; no uso normal nada o importa."""
        import glob
        import os
        import re
        raiz = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        for caminho in glob.glob(os.path.join(raiz, "*.py")):
            nome = os.path.basename(caminho)
            if nome in ("medicao_reabertura.py", "main.py"):
                continue
            with open(caminho, encoding="utf-8") as f:
                self.assertIsNone(re.search(r"^\s*(import|from)\s+medicao_reabertura\b", f.read(), re.M), nome)
        with open(os.path.join(raiz, "main.py"), encoding="utf-8") as f:
            main = f.read()
        self.assertIn('if "--medir-reabertura" in sys.argv', main)
        self.assertLess(main.index('if "--medir-reabertura" in sys.argv'), main.index("import medicao_reabertura"))


class BaseFalsaDoCustomTkinter:
    """Faz o papel do CTk: guarda as chamadas ao ajuste original (que esconde e reexibe a janela)."""
    def _windows_set_titlebar_color(self, modo):
        self.originais.append(modo)


class JanelaDoTitulo(AppCoreMixin, BaseFalsaDoCustomTkinter):
    def __init__(self):  # não chama o __init__ do mixin (precisa de Tk)
        self.originais = []

    def winfo_id(self):
        return 77


class TituloSemEsconderTests(unittest.TestCase):
    def _windll_falso(self, dwm_retorno=0):
        user32, dwmapi = mock.Mock(), mock.Mock()
        user32.GetParent.return_value = 900
        dwmapi.DwmSetWindowAttribute.return_value = dwm_retorno
        return types.SimpleNamespace(user32=user32, dwmapi=dwmapi)

    def test_no_windows_pinta_a_barra_sem_esconder_a_janela(self):
        j, windll = JanelaDoTitulo(), self._windll_falso()
        with mock.patch.object(sys, "platform", "win32"), mock.patch("ctypes.windll", windll, create=True):
            j._windows_set_titlebar_color("Dark")
        self.assertEqual(j.originais, [])  # o ajuste original (withdraw/deiconify) não rodou
        self.assertEqual(windll.dwmapi.DwmSetWindowAttribute.call_count, 1)
        self.assertEqual(windll.dwmapi.DwmSetWindowAttribute.call_args[0][:2], (900, 20))
        windll.user32.SetWindowPos.assert_called_once()
        self.assertTrue(j._titulo_pintado_sem_esconder)

    def test_modo_claro_usa_valor_zero(self):
        j, windll = JanelaDoTitulo(), self._windll_falso()
        with mock.patch.object(sys, "platform", "win32"), mock.patch("ctypes.windll", windll, create=True):
            j._windows_set_titlebar_color("light")
        valor = windll.dwmapi.DwmSetWindowAttribute.call_args[0][2]._obj.value
        self.assertEqual(valor, 0)

    def test_windows_antigo_tenta_o_atributo_19(self):
        j, windll = JanelaDoTitulo(), self._windll_falso(dwm_retorno=1)
        with mock.patch.object(sys, "platform", "win32"), mock.patch("ctypes.windll", windll, create=True):
            j._windows_set_titlebar_color("dark")
        atributos = [c[0][1] for c in windll.dwmapi.DwmSetWindowAttribute.call_args_list]
        self.assertEqual(atributos, [20, 19])

    def test_se_falhar_cai_no_ajuste_original(self):
        j = JanelaDoTitulo()
        quebrado = types.SimpleNamespace(user32=mock.Mock(GetParent=mock.Mock(side_effect=OSError("sem dwm"))), dwmapi=mock.Mock())
        with mock.patch.object(sys, "platform", "win32"), mock.patch("ctypes.windll", quebrado, create=True):
            j._windows_set_titlebar_color("dark")
        self.assertEqual(j.originais, ["dark"])
        self.assertFalse(getattr(j, "_titulo_pintado_sem_esconder", False))

    def test_fora_do_windows_usa_o_original(self):
        j = JanelaDoTitulo()
        with mock.patch.object(sys, "platform", "linux"):
            j._windows_set_titlebar_color("dark")
        self.assertEqual(j.originais, ["dark"])

    def test_barra_pintada_sem_esconder_nao_precisa_esperar(self):
        with mock.patch.object(sys, "platform", "win32"):
            j = types_simples(_deactivate_windows_window_header_manipulation=False,
                              _state_before_windows_set_titlebar_color=None, _titulo_pintado_sem_esconder=True)
            self.assertTrue(AppCoreMixin._barra_de_titulo_pronta(j))

    def test_tempos_da_abertura_ficam_curtos(self):
        import ui_core
        espera_maxima_s = ui_core.ATRASO_REVELAR_MS / 1000 + ui_core.PINTURA_FINAL_MS / 1000 + ui_core.SILENCIO_JANELA_S
        self.assertLess(espera_maxima_s, 0.25)  # antes da 1.3.0 só as esperas fixas somavam 0,68 s
        self.assertGreaterEqual(ui_core.TENTATIVAS_REVELAR * ui_core.INTERVALO_REVELAR_MS, 1400)  # teto de ~1,5 s mantido


def types_simples(**atributos):
    class Objeto:
        pass
    o = Objeto()
    for k, v in atributos.items():
        setattr(o, k, v)
    return o


if __name__ == "__main__":
    unittest.main()
