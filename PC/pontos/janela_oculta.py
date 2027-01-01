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

MINIMIZAR: o quadro preto também aparece ao minimizar e restaurar pelo botão da barra de tarefas (vídeo de
28/11/2026: dois cliques seguidos no botão, janela de volta preta e pintada aos pedaços por ~0,25 s). Minimizar de
verdade faz o Windows descartar o desenho, como o withdraw(). Por isso o InterceptadorMinimizar pega o pedido de
minimizar (WM_SYSCOMMAND/SC_MINIMIZE, que a barra de tarefas e o botão da janela mandam) e, em vez de minimizar,
leva a janela para fora da tela sem deixá-la de existir (medido: sem quadro ruim). O botão continua na barra;
clicar nele ativa a janela (WM_ACTIVATE), e aí ela volta para a posição de antes.
"""
import logging
import sys
import time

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


# --- minimizar sem descartar o desenho --------------------------------------------------------------------------
WM_SYSCOMMAND = 0x0112
SC_MINIMIZE = 0xF020
WM_ACTIVATE = 0x0006
GWLP_WNDPROC = -4
RASTRO_APOS_ATIVAR_S = 3.0
_MENSAGENS_RASTREADAS = {0x0010: "WM_CLOSE", 0x0002: "WM_DESTROY", 0x0082: "WM_NCDESTROY", 0x0112: "WM_SYSCOMMAND",
                         0x0006: "WM_ACTIVATE", 0x0018: "WM_SHOWWINDOW", 0x0016: "WM_ENDSESSION"}


class _ApiSubclasse:
    """Troca o procedimento da janela (WNDPROC) por uma função Python que pode engolir mensagens."""

    def __init__(self):
        import ctypes
        from ctypes import wintypes
        self._ct = ctypes
        lresult = ctypes.c_ssize_t
        self._tipo = ctypes.WINFUNCTYPE(lresult, wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM)
        u = self._user32 = ctypes.windll.user32
        u.GetParent.restype = wintypes.HWND
        u.GetParent.argtypes = [wintypes.HWND]
        u.FindWindowW.restype = wintypes.HWND
        u.FindWindowW.argtypes = [wintypes.LPCWSTR, wintypes.LPCWSTR]
        u.SetForegroundWindow.argtypes = [wintypes.HWND]
        u.CallWindowProcW.restype = lresult
        u.CallWindowProcW.argtypes = [ctypes.c_void_p, wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
        self._definir = getattr(u, "SetWindowLongPtrW", None) or u.SetWindowLongW
        self._definir.restype = ctypes.c_void_p
        self._definir.argtypes = [wintypes.HWND, ctypes.c_int, ctypes.c_void_p]
        self._hwnd = None
        self._antigo = None
        self._callback = None  # precisa ficar guardado, senão o Python o descarta e o Windows chama o vazio

    def instalar(self, winfo_id, processar, rastrear=None):
        hwnd = self._user32.GetParent(winfo_id) or winfo_id
        user32, antigo = self._user32, [None]

        def procedimento(h, msg, wparam, lparam):
            try:
                tudo = bool(rastrear and rastrear())
            except Exception:
                tudo = False
            nome = _MENSAGENS_RASTREADAS.get(msg) or ("%#06x" % msg)
            rastreada = tudo or msg in _MENSAGENS_RASTREADAS
            if rastreada:  # diagnóstico do fechamento ao restaurar: o que chegou antes de morrer
                logging.info("WNDPROC %s wparam=%#x lparam=%#x", nome, wparam, lparam & 0xFFFFFFFFFFFFFFFF)
            try:
                if processar(msg, wparam):
                    return 0
            except Exception:  # uma exceção aqui engoliria a mensagem: sempre cai no procedimento de antes
                logging.exception("Erro ao tratar a mensagem %#x da janela", msg)
            resultado = user32.CallWindowProcW(antigo[0], h, msg, wparam, lparam)
            if rastreada:  # sem esta linha depois da de cima, o processo morreu DENTRO do tratamento dessa mensagem
                logging.info("WNDPROC %s concluído (retorno %s)", nome, resultado)
            return resultado

        callback = self._tipo(procedimento)
        anterior = self._definir(hwnd, GWLP_WNDPROC, self._ct.cast(callback, self._ct.c_void_p))
        if not anterior:
            raise OSError("SetWindowLongPtr não devolveu o procedimento anterior da janela")
        antigo[0] = anterior
        self._hwnd, self._antigo, self._callback = hwnd, anterior, callback

    def remover(self):
        if self._hwnd and self._antigo:
            self._definir(self._hwnd, GWLP_WNDPROC, self._antigo)

    def foco_na_barra(self):
        barra = self._user32.FindWindowW("Shell_TrayWnd", None)
        if barra:
            self._user32.SetForegroundWindow(barra)


class InterceptadorMinimizar:
    """Troca "minimizar" por "levar para fora da tela" (feito por ao_minimizar) e volta quando a janela é ativada."""

    def __init__(self, app, ao_minimizar, ao_ativar, api=None, argv=None):
        self._app = app
        self._ao_minimizar = ao_minimizar
        self._ao_ativar = ao_ativar
        self.instalado = False
        self.tentou = False
        self.rastrear_ate = 0.0  # até esse instante (time.monotonic) toda mensagem da janela vai para o log
        self._api = None
        if any(a in ("--sem-cloak", "--sem-minimizar-falso") for a in (sys.argv if argv is None else argv)):
            return
        if api is not None:
            self._api = api
        elif sys.platform.startswith("win"):
            try:
                self._api = _ApiSubclasse()
            except Exception:
                logging.info("Interceptar o minimizar não é possível neste Windows", exc_info=True)

    def instalar(self):
        """Só uma tentativa por execução (a janela precisa já ter aparecido, senão não há janela-mãe do Tk ainda)."""
        if self.tentou or self._api is None:
            return self.instalado
        self.tentou = True
        try:
            self._api.instalar(self._app.winfo_id(), self.processar, self.rastreando)
            self.instalado = True
            logging.info("Minimizar sem o quadro preto: ativo")
        except Exception:
            logging.info("Não foi possível interceptar o minimizar; vale o do Windows", exc_info=True)
        return self.instalado

    def rastreando(self):
        return time.monotonic() < self.rastrear_ate

    def processar(self, msg, wparam):
        """True = a mensagem foi tratada aqui e não deve seguir para o Windows."""
        if msg == WM_SYSCOMMAND and (wparam & 0xFFF0) == SC_MINIMIZE:
            if self._ao_minimizar():
                try:
                    self._api.foco_na_barra()  # a janela não pode seguir ativa, invisível, engolindo o teclado
                except Exception:
                    logging.info("Não foi possível passar o foco para a barra de tarefas", exc_info=True)
                return True
            return False
        if msg == WM_ACTIVATE and (wparam & 0xFFFF) != 0:  # WA_ACTIVE ou WA_CLICKACTIVE
            if self._ao_ativar():  # a janela estava minimizada: nos próximos segundos, toda mensagem vai para o log
                self.rastrear_ate = time.monotonic() + RASTRO_APOS_ATIVAR_S
        return False

    def remover(self):
        if self.instalado:
            try:
                self._api.remover()
            except Exception:
                logging.info("Não foi possível devolver o procedimento original da janela", exc_info=True)
            self.instalado = False
