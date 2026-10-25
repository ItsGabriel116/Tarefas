"""Lista de tarefas para celular (Flet) - peças comuns das telas: constantes e pequenos componentes."""
import os
from datetime import date

import flet as ft

VERSAO_APP = "0.9.6"
TEMAS = {"dark": ft.ThemeMode.DARK, "light": ft.ThemeMode.LIGHT, "system": ft.ThemeMode.SYSTEM}

# Tema sazonal exclusivo da interface móvel. Não altera a configuração persistida
# nem os dados compartilhados com a versão para PC.
HALLOWEEN_MES = 10
HALLOWEEN_COR = "#7B2CBF"
HALLOWEEN_FUNDO = "#100B18"


def caminho_dados():
    """Pasta de dados do app: no Android é o armazenamento privado do app; no PC, uma pasta ao lado."""
    base = os.environ.get("LT_DADOS") or os.environ.get("FLET_APP_STORAGE_DATA") or os.path.join(
        os.path.dirname(os.path.abspath(__file__)), "dados_celular"
    )
    os.makedirs(base, exist_ok=True)
    return os.path.join(base, "dados.json")


def chave_por_rotulo(mapa, rotulo):
    return next((k for k, v in mapa.items() if v == rotulo), None)


def txt(valor, tam=14, negrito=False, cor=None, **kw):
    return ft.Text(str(valor), size=tam, weight=ft.FontWeight.BOLD if negrito else None, color=cor, **kw)


_HALLOWEEN_PERMITIDO = True  # preferência deste aparelho (Configurações > Aparência); atualizada em aplicar_tema


def definir_halloween_permitido(valor):
    global _HALLOWEEN_PERMITIDO
    _HALLOWEEN_PERMITIDO = bool(valor)


def halloween_ativo():
    return _HALLOWEEN_PERMITIDO and date.today().month == HALLOWEEN_MES


def moeda(tam=16):
    # No tema sazonal, os pontos ganham um ícone de abóbora; fora de outubro,
    # mantém-se a moeda original do app.
    if halloween_ativo():
        return ft.Text("🎃", size=tam, tooltip="Pontos")
    return ft.Image(src="moeda.png", width=tam, height=tam)


def etiqueta(*itens, tam=12):
    """Etiqueta com borda fina e cantos arredondados (como no programa do PC)."""
    return ft.Container(
        content=ft.Row(list(itens), spacing=4, tight=True, vertical_alignment=ft.CrossAxisAlignment.CENTER),
        border=ft.Border.all(1, ft.Colors.OUTLINE),
        border_radius=8,
        padding=ft.Padding.symmetric(horizontal=8, vertical=2),
    )
