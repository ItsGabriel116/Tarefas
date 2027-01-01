"""Regressões da fila de carregamento gradual das imagens, sem abrir a GUI real."""
import importlib
import sys
import unittest
from collections import deque
from unittest import mock


# A mixin não precisa de Tkinter para testar a fila. Módulos de mentira no lugar dos gráficos evitam que este teste
# dependa de CustomTkinter, do Pillow ou de uma sessão gráfica (o ui_recompensas importa cada nome que usa).
_FALSOS = ("ui_base", "ui_dialogos", "ui_avisos", "customtkinter", "tkinter", "PIL")
_originais = {nome: sys.modules.get(nome) for nome in _FALSOS + ("ui_recompensas",)}
for _nome in _FALSOS:
    sys.modules[_nome] = mock.MagicMock(name=_nome)
sys.modules["ui_base"].medir_tempo_ui = lambda func: func
sys.modules.pop("ui_recompensas", None)
try:
    RecompensasMixin = importlib.import_module("ui_recompensas").RecompensasMixin
finally:
    # Nada carregado com os módulos de mentira pode vazar para os outros testes (que usam a interface real).
    for _nome, _original in _originais.items():
        if _original is not None:
            sys.modules[_nome] = _original
        else:
            sys.modules.pop(_nome, None)


class WidgetFake:
    def __init__(self):
        self.configuracoes = []

    def winfo_exists(self):
        return True

    def configure(self, **kwargs):
        self.configuracoes.append(kwargs)


class Harness(RecompensasMixin):
    def __init__(self):
        # Reproduz exatamente a inicialização que causava o erro em v0.9.2.
        self._imagens_pendentes = []
        self._imagens_job = None
        self.jobs = []
        self._id_job = 0

    def after(self, atraso, callback):
        self._id_job += 1
        self.jobs.append((self._id_job, atraso, callback))
        return self._id_job

    def _poster(self, rel, apagado=False):
        return f"imagem:{rel}:{apagado}"


class ImagensDiferidasTests(unittest.TestCase):
    def test_lista_inicial_e_normalizada_e_as_imagens_sao_processadas_em_lotes(self):
        app = Harness()
        widgets = [WidgetFake(), WidgetFake(), WidgetFake()]

        for i, widget in enumerate(widgets, start=1):
            app._agendar_imagem_diferida(widget, f"imagens/{i}.jpg", "poster", botao=True)

        self.assertIsInstance(app._imagens_pendentes, deque)
        self.assertEqual(len(app._imagens_pendentes), 3)

        # Primeiro lote carrega duas imagens e agenda a continuação.
        app._processar_imagens_diferidas()
        self.assertTrue(widgets[0].configuracoes)
        self.assertTrue(widgets[1].configuracoes)
        self.assertFalse(widgets[2].configuracoes)
        self.assertEqual(len(app._imagens_pendentes), 1)
        self.assertIsNotNone(app._imagens_job)

        # O próximo lote processa o restante.
        app._processar_imagens_diferidas()
        self.assertTrue(widgets[2].configuracoes)
        for widget in widgets:
            self.assertEqual(widget.configuracoes[-1]["text"], "")
            self.assertTrue(widget.configuracoes[-1]["image"].startswith("imagem:"))
        self.assertEqual(len(app._imagens_pendentes), 0)


if __name__ == "__main__":
    unittest.main()
