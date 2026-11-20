"""Atalho global do Windows (opcional, em Configurações): Ctrl+Alt+T abre o programa no campo de nova tarefa, de
qualquer lugar, mesmo com ele escondido na bandeja.

Usa RegisterHotKey da API do Windows numa linha de execução própria, que espera a tecla com GetMessage. Se outro
programa já usa a mesma combinação, o Windows recusa e o motivo fica em `erro`. Fora do Windows, não faz nada.
"""
import ctypes
import logging
import sys
import threading

MOD_ALT, MOD_CONTROL, MOD_NOREPEAT = 0x0001, 0x0002, 0x4000
VK_T = 0x54
WM_HOTKEY, WM_QUIT = 0x0312, 0x0012
TECLAS = "Ctrl+Alt+T"
_ID = 0x4C54  # "LT"


def disponivel():
    return sys.platform == "win32"


class AtalhoGlobal:
    def __init__(self, ao_apertar, modificadores=MOD_CONTROL | MOD_ALT, tecla=VK_T):
        self.ao_apertar = ao_apertar
        self.modificadores = modificadores | MOD_NOREPEAT
        self.tecla = tecla
        self.erro = None
        self._thread = None
        self._thread_id = None
        self._pronto = threading.Event()

    def iniciar(self, espera=2.0):
        """Registra o atalho. True se o Windows aceitou (senão, `erro` diz por quê)."""
        if not disponivel():
            self.erro = "só no Windows"
            return False
        self._thread = threading.Thread(target=self._laco, daemon=True, name="atalho-global")
        self._thread.start()
        self._pronto.wait(espera)
        return self.erro is None and self._thread_id is not None

    def _laco(self):
        from ctypes import wintypes
        user32 = ctypes.windll.user32
        kernel32 = ctypes.windll.kernel32
        self._thread_id = kernel32.GetCurrentThreadId()
        if not user32.RegisterHotKey(None, _ID, self.modificadores, self.tecla):
            self.erro = f"o Windows não deixou usar {TECLAS} (outro programa pode estar usando)"
            self._thread_id = None
            self._pronto.set()
            return
        self._pronto.set()
        msg = wintypes.MSG()
        try:
            while user32.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
                if msg.message == WM_HOTKEY and msg.wParam == _ID:
                    try:
                        self.ao_apertar()
                    except Exception:
                        logging.exception("Falha no atalho global")
        finally:
            user32.UnregisterHotKey(None, _ID)

    def parar(self):
        if self._thread_id is not None and disponivel():
            ctypes.windll.user32.PostThreadMessageW(self._thread_id, WM_QUIT, 0, 0)
        self._thread_id = None
