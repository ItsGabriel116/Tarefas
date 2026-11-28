"""Esconde a janela na bandeja SEM descartar o desenho dela, para reabrir sem o quadro preto.

Medido no Windows 11 do usuário (medicao_reabertura.py, 26/11/2026): esconder com withdraw() e reabrir deixava a
janela ~1 s à vista e incompleta (26 quadros ruins de 26 por segundo). Já "encobrir" a janela pelo DWM (cloak), com a
janela continuando existindo e pintada, reabria em 1 a 8 ms, sem nenhum quadro ruim; o mesmo vale para só movê-la para
fora da tela. Aqui os dois se juntam:

  - cloak (DWMWA_CLOAK): some da tela e do Alt+Tab, mas segue pintada;
  - a janela também vai para fora da tela (quem chama faz isso): um cloak sozinho deixaria uma área invisível que
    pode interceptar cliques;
  - ITaskbarList.DeleteTab: tira o botão da barra de tarefas (o withdraw fazia isso; o cloak sozinho não garante).

Se algo disso falhar (Windows antigo, sem DWM, outro sistema), esconder() devolve False e quem chama volta ao
withdraw() de sempre. Com --sem-cloak na linha de comando o recurso fica desligado.
"""
import logging
import sys

CLOAK = 13  # DWMWA_CLOAK


class _ApiWindows:
    """As chamadas ao Windows (ctypes), separadas para os testes poderem trocá-las por uma falsa."""

    def __init__(self):
        import ctypes
        from ctypes import wintypes
        self._ct = ctypes
        self._wt = wintypes
        self._user32 = ctypes.windll.user32
        self._user32.GetParent.restype = wintypes.HWND
        self._user32.GetParent.argtypes = [wintypes.HWND]
        self._user32.FindWindowW.restype = wintypes.HWND
        self._user32.FindWindowW.argtypes = [wintypes.LPCWSTR, wintypes.LPCWSTR]
        self._user32.SetForegroundWindow.argtypes = [wintypes.HWND]
        self._dwm = ctypes.windll.dwmapi
        self._dwm.DwmSetWindowAttribute.argtypes = [wintypes.HWND, wintypes.DWORD, ctypes.c_void_p, wintypes.DWORD]
        self._lista = None  # ITaskbarList
        self._tabela = None

    def hwnd(self, winfo_id):
        return self._user32.GetParent(winfo_id) or winfo_id

    def cloak(self, hwnd, ligado):
        valor = self._ct.c_int(1 if ligado else 0)
        hr = self._dwm.DwmSetWindowAttribute(hwnd, CLOAK, self._ct.byref(valor), 4)
        if hr:
            logging.info("O DWM recusou o cloak (HRESULT %#x)", hr & 0xFFFFFFFF)
        return hr == 0

    def _taskbar_list(self):
        if self._lista is not None:
            return self._lista
        ct = self._ct

        class GUID(ct.Structure):
            _fields_ = [("a", ct.c_ulong), ("b", ct.c_ushort), ("c", ct.c_ushort), ("d", ct.c_ubyte * 8)]

        def guid(texto):
            p = texto.strip("{}").split("-")
            g = GUID()
            g.a, g.b, g.c = int(p[0], 16), int(p[1], 16), int(p[2], 16)
            resto = bytes.fromhex(p[3] + p[4])
            for i in range(8):
                g.d[i] = resto[i]
            return g

        ole32 = ct.windll.ole32
        ole32.CoInitializeEx(None, 2)  # COINIT_APARTMENTTHREADED; "já iniciado" também serve
        ole32.CoCreateInstance.argtypes = [ct.c_void_p, ct.c_void_p, ct.c_ulong, ct.c_void_p, ct.c_void_p]
        ponteiro = ct.c_void_p()
        clsid = guid("{56FDF344-FD6D-11d0-958A-006097C9A090}")  # CLSID_TaskbarList
        iid = guid("{56FDF342-FD6D-11d0-958A-006097C9A090}")  # IID_ITaskbarList
        hr = ole32.CoCreateInstance(ct.byref(clsid), None, 1, ct.byref(iid), ct.byref(ponteiro))
        if hr or not ponteiro.value:
            raise OSError(f"CoCreateInstance(TaskbarList) falhou ({hr & 0xFFFFFFFF:#x})")
        self._tabela = ct.cast(ponteiro, ct.POINTER(ct.POINTER(ct.c_void_p))).contents
        sem_args = ct.WINFUNCTYPE(ct.c_long, ct.c_void_p)
        if sem_args(self._tabela[3])(ponteiro):  # HrInit
            raise OSError("ITaskbarList.HrInit falhou")
        self._lista = ponteiro
        return ponteiro

    def aba_da_barra(self, hwnd, mostrar):
        """AddTab / DeleteTab: põe ou tira o botão da janela na barra de tarefas."""
        ct = self._ct
        ponteiro = self._taskbar_list()
        com_hwnd = ct.WINFUNCTYPE(ct.c_long, ct.c_void_p, self._wt.HWND)
        metodo = com_hwnd(self._tabela[4 if mostrar else 5])  # 4 = AddTab, 5 = DeleteTab
        return metodo(ponteiro, hwnd) == 0

    def foco_na_barra(self):
        """Tira o foco da janela encoberta (senão ela seguiria 'ativa' e engoliria o teclado)."""
        barra = self._user32.FindWindowW("Shell_TrayWnd", None)
        if barra:
            self._user32.SetForegroundWindow(barra)


class JanelaOculta:
    def __init__(self, app, api=None, argv=None):
        self._app = app
        self.escondida = False
        self._api = None
        if "--sem-cloak" in (sys.argv if argv is None else argv):
            return
        if api is not None:
            self._api = api
        elif sys.platform.startswith("win"):
            try:
                self._api = _ApiWindows()
            except Exception:
                logging.info("Cloak indisponível neste Windows; a janela volta a ser escondida com withdraw", exc_info=True)

    @property
    def disponivel(self):
        return self._api is not None

    def _hwnd(self):
        return self._api.hwnd(self._app.winfo_id())

    def esconder(self):
        """Encobre a janela. True se encobriu (quem chama a leva para fora da tela); False: use withdraw()."""
        if self._api is None or self.escondida:
            return False
        try:
            hwnd = self._hwnd()
            if not self._api.cloak(hwnd, True):
                return False
        except Exception:
            logging.info("Não foi possível encobrir a janela", exc_info=True)
            self._api = None  # não insiste: a falha se repetiria a cada vez
            return False
        self.escondida = True
        for passo in (lambda: self._api.aba_da_barra(hwnd, False), self._api.foco_na_barra):
            try:
                passo()  # tirar o botão e o foco é um complemento: se falhar, a janela já está encoberta
            except Exception:
                logging.info("Não foi possível tirar o botão ou o foco da janela encoberta", exc_info=True)
        return True

    def mostrar(self):
        """Desfaz o cloak e devolve o botão à barra de tarefas. Sem efeito se a janela não estava encoberta."""
        if not self.escondida:
            return
        self.escondida = False
        hwnd = self._hwnd()
        try:
            self._api.cloak(hwnd, False)
        except Exception:
            logging.exception("Não foi possível reexibir a janela encoberta")
        try:
            self._api.aba_da_barra(hwnd, True)
        except Exception:
            logging.info("Não foi possível devolver o botão da janela à barra de tarefas", exc_info=True)
