"""Composição da aplicação desktop."""

import customtkinter as ctk

from ui_core import AppCoreMixin
from ui_tarefas import TarefasMixin
from ui_recompensas import RecompensasMixin
from ui_estatisticas import EstatisticasMixin
from ui_config import ConfiguracoesMixin
from ui_saude import SaudeUIMixin


class App(
    AppCoreMixin,
    TarefasMixin,
    RecompensasMixin,
    EstatisticasMixin,
    ConfiguracoesMixin,
    SaudeUIMixin,
    ctk.CTk,
):
    """Janela principal, formada por mixins organizados por área funcional."""
    pass
