"""Lista de tarefas para celular (Flet) - peças comuns das telas: constantes e pequenos componentes."""
import os
from datetime import date

import flet as ft

VERSAO_APP = "1.1.4"
TEMAS = {"dark": ft.ThemeMode.DARK, "light": ft.ThemeMode.LIGHT, "system": ft.ThemeMode.SYSTEM}

# Tema sazonal exclusivo da interface móvel. Não altera a configuração persistida
# nem os dados compartilhados com a versão para PC.
HALLOWEEN_MES = 10
HALLOWEEN_COR = "#7B2CBF"
HALLOWEEN_FUNDO = "#100B18"


# Tema "Cyberpunk" (escolhido em Configurações > Aparência, só neste aparelho): amarelo e vermelho neon sobre quase
# preto, com os pontos em eurodólares (€$). Quando ligado, vale por cima do modo, da cor, do fundo e do Halloween.
# Cores um pouco abaixo do neon puro (#FCEE0A, #FF003C): em botões e barras grandes o amarelo cheio cansava a vista.
CYBER_AMARELO = "#D9C93B"
CYBER_VERMELHO = "#E0304F"
CYBER_CIANO = "#3FC1D1"
CYBER_FUNDO = "#0A0A0D"
CYBER_ESQUEMA = {  # campos do ft.ColorScheme
    "primary": CYBER_AMARELO, "on_primary": "#000000",
    "primary_container": "#332F08", "on_primary_container": CYBER_AMARELO,
    "secondary": CYBER_VERMELHO, "on_secondary": "#000000",
    "secondary_container": "#4A0012", "on_secondary_container": "#FFD9DE",
    "tertiary": CYBER_CIANO, "on_tertiary": "#000000",
    "tertiary_container": "#003A42", "on_tertiary_container": "#B8F6FF",
    "error": CYBER_VERMELHO, "on_error": "#000000",
    "surface": CYBER_FUNDO, "on_surface": "#E3DFD1", "on_surface_variant": "#A9A48C",
    "surface_container_lowest": "#060608", "surface_container_low": "#101014", "surface_container": "#15141A",
    "surface_container_high": "#1C1A22", "surface_container_highest": "#25222B",
    "outline": "#7A2536", "outline_variant": "#3A1C23", "surface_tint": CYBER_AMARELO,
    "inverse_primary": "#6B6400",
}


def caminho_dados():
    """Pasta de dados do app: no Android é o armazenamento privado do app; no PC, uma pasta ao lado."""
    base = os.environ.get("LT_DADOS") or os.environ.get("FLET_APP_STORAGE_DATA") or os.path.join(
        os.path.dirname(os.path.abspath(__file__)), "dados_celular"
    )
    os.makedirs(base, exist_ok=True)
    return os.path.join(base, "dados.json")


def txt(valor, tam=14, negrito=False, cor=None, **kw):
    return ft.Text(str(valor), size=tam, weight=ft.FontWeight.BOLD if negrito else None, color=cor, **kw)


_HALLOWEEN_PERMITIDO = True  # preferência deste aparelho (Configurações > Aparência); atualizada em aplicar_tema


def definir_halloween_permitido(valor):
    global _HALLOWEEN_PERMITIDO
    _HALLOWEEN_PERMITIDO = bool(valor)


_CYBERPUNK = False  # tema Cyberpunk ligado neste aparelho; atualizado em aplicar_tema


def definir_cyberpunk(valor):
    global _CYBERPUNK
    _CYBERPUNK = bool(valor)


def cyberpunk_ativo():
    return _CYBERPUNK


def halloween_ativo():
    # o tema escolhido pela pessoa (Cyberpunk) vale por cima do sazonal
    return _HALLOWEEN_PERMITIDO and not _CYBERPUNK and date.today().month == HALLOWEEN_MES


def moeda(tam=16):
    # No tema Cyberpunk os pontos são eurodólares (€$); no sazonal, uma abóbora; senão, a moeda original do app.
    if _CYBERPUNK:
        return ft.Text("€$", size=max(9, round(tam * 0.8)), weight=ft.FontWeight.W_900, color=CYBER_AMARELO,
                       tooltip="Eurodólares (pontos)", no_wrap=True)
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
