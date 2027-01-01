"""Lista de tarefas para celular (Flet) - peças comuns das telas: constantes e pequenos componentes."""
import logging
import os
import types
from datetime import date

import flet as ft

VERSAO_APP = "2.5.4"
TEMAS = {"dark": ft.ThemeMode.DARK, "light": ft.ThemeMode.LIGHT, "system": ft.ThemeMode.SYSTEM}

# Tema sazonal exclusivo da interface móvel. Não altera a configuração persistida
# nem os dados compartilhados com a versão para PC.
HALLOWEEN_MES = 10
HALLOWEEN_COR = "#7B2CBF"
HALLOWEEN_FUNDO = "#100B18"


# Tema "Cyberpunk" (escolhido em Configurações > Aparência, só neste aparelho): amarelo e vermelho neon sobre quase
# preto, com os pontos em eurodólares (€$). Quando ligado, vale por cima do modo, da cor, do fundo e do Halloween.
# Visual de HUD: neon cheio, topo em bloco amarelo, cantos cortados em duas pontas e rótulos em letra de terminal.
CYBER_AMARELO = "#FCEE0A"
CYBER_VERMELHO = "#FF2A4D"
CYBER_CIANO = "#00F0FF"
CYBER_FUNDO = "#07070C"
CYBER_ESQUEMA = {  # campos do ft.ColorScheme
    "primary": CYBER_AMARELO, "on_primary": "#000000",
    "primary_container": "#332F08", "on_primary_container": CYBER_AMARELO,
    "secondary": CYBER_VERMELHO, "on_secondary": "#000000",
    "secondary_container": CYBER_AMARELO, "on_secondary_container": "#07070C",
    "tertiary": CYBER_CIANO, "on_tertiary": "#000000",
    "tertiary_container": "#003A42", "on_tertiary_container": "#B8F6FF",
    "error": CYBER_VERMELHO, "on_error": "#000000",
    "surface": CYBER_FUNDO, "on_surface": "#E3DFD1", "on_surface_variant": "#A9A48C",
    "surface_container_lowest": "#050509", "surface_container_low": "#0C0C14", "surface_container": "#10101A",
    "surface_container_high": "#151522", "surface_container_highest": "#1E1E2E",
    "outline": CYBER_VERMELHO, "outline_variant": "#2B2B40", "surface_tint": CYBER_AMARELO,
    "inverse_primary": "#6B6400",
}


def caminho_dados():
    """Pasta de dados do app: no Android é o armazenamento privado do app; no PC, uma pasta ao lado."""
    base = os.environ.get("LT_DADOS") or os.environ.get("FLET_APP_STORAGE_DATA") or os.path.join(
        os.path.dirname(os.path.abspath(__file__)), "dados_celular"
    )
    os.makedirs(base, exist_ok=True)
    return os.path.join(base, "dados.json")


# Tamanho do texto deste aparelho (Configurações > Aparência), por cima do que o sistema já aplica
TAMANHOS_TEXTO = {"pequeno": ("Pequeno", 0.9), "normal": ("Normal", 1.0), "grande": ("Grande", 1.15),
                  "enorme": ("Enorme", 1.3)}
_ESCALA_TEXTO = 1.0


def definir_tamanho_texto(chave):
    global _ESCALA_TEXTO
    _ESCALA_TEXTO = TAMANHOS_TEXTO.get(chave, TAMANHOS_TEXTO["normal"])[1]
    return _ESCALA_TEXTO


def escala_texto():
    return _ESCALA_TEXTO


def tema_de_texto():
    """Os estilos de texto do tema (o que não passa por txt: botões, listas, diálogos) na escala escolhida, ou None
    no tamanho normal."""
    if _ESCALA_TEXTO == 1.0:
        return None
    padrao = {"body_large": 16, "body_medium": 14, "body_small": 12, "title_large": 22, "title_medium": 16,
              "title_small": 14, "label_large": 14, "label_medium": 12, "label_small": 11}
    return ft.TextTheme(**{k: ft.TextStyle(size=round(v * _ESCALA_TEXTO, 1)) for k, v in padrao.items()})


def txt(valor, tam=14, negrito=False, cor=None, **kw):
    if _ESCALA_TEXTO != 1.0:
        tam = round(tam * _ESCALA_TEXTO, 1)
    return ft.Text(str(valor), size=tam, weight=ft.FontWeight.BOLD if negrito else None, color=cor, **kw)


_HALLOWEEN_PERMITIDO = True  # preferência deste aparelho (Configurações > Aparência); atualizada em aplicar_tema


def interruptor(chave):
    """Interruptor com o texto ao lado quebrando em várias linhas. O rótulo do próprio ft.Switch fica numa linha
    só e, comprido, passava da borda da tela. Recebe o ft.Switch já montado (com `label`) e devolve a linha para a
    tela; o Switch continua sendo o mesmo objeto (quem lê `.value` ou procura pela `key` não muda nada).
    Tocar no texto liga/desliga como tocar no interruptor."""
    rotulo = chave.label
    chave.label = None
    if not isinstance(rotulo, str):  # já era um controle: só deixa ocupar o resto da linha
        return ft.Row([chave, ft.Container(content=rotulo, expand=True)], spacing=8,
                      vertical_alignment=ft.CrossAxisAlignment.CENTER)

    def tocar_texto(_e):
        if chave.disabled:
            return
        chave.value = not bool(chave.value)
        if chave.on_change is not None:
            chave.on_change(types.SimpleNamespace(control=chave, data=str(chave.value).lower(), page=chave.page))
        try:
            chave.update()
        except Exception:  # ainda fora da página (montagem) ou sem página: o próximo desenho mostra o valor
            pass

    texto = txt(rotulo, 14, no_wrap=False, opacity=0.5 if chave.disabled else 1.0)
    return ft.Row([chave, ft.Container(content=texto, expand=True, on_click=tocar_texto)], spacing=8,
                  vertical_alignment=ft.CrossAxisAlignment.CENTER)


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


CYBER_CANTO = 10  # tamanho do corte nos cantos dos cartões do tema Cyberpunk
CYBER_CONTORNO = "#2B2B40"


def corte_cyber(r, lado=None):
    """Canto cortado em diagonal só em cima à esquerda e embaixo à direita."""
    extra = {"side": lado} if lado is not None else {}
    return ft.BeveledRectangleBorder(radius=ft.BorderRadius.only(top_left=r, bottom_right=r), **extra)


def bloco(content=None, **kw):
    """Um cartão: ft.Container com cantos redondos; no tema Cyberpunk, um ft.Card com os cantos cortados em
    diagonal (o Container só sabe arredondar). Recebe os mesmos argumentos do Container: o que é do contorno
    (margem, cor, borda, opacidade, chave, tamanho) vai para o Card e o resto fica num Container dentro dele."""
    kw["content"] = content
    if not _CYBERPUNK:
        return ft.Container(**kw)
    fora = {k: kw.pop(k) for k in ("margin", "key", "opacity", "expand", "width", "height", "visible") if k in kw}
    cor = kw.pop("bgcolor", None)
    borda = kw.pop("border", None)
    kw.pop("border_radius", None)
    fora.setdefault("margin", 0)  # o Card tem margem própria; sem isto a lista ficaria mais espaçada
    lado = getattr(borda, "top", None) or ft.BorderSide(1, CYBER_CONTORNO)
    try:
        return ft.Card(content=ft.Container(**kw, expand=True if "expand" in fora else None), bgcolor=cor, elevation=0, clip_behavior=ft.ClipBehavior.ANTI_ALIAS,
                       shape=corte_cyber(CYBER_CANTO, lado), **fora)
    except (TypeError, ValueError, AttributeError):  # Flet sem o formato: fica o cartão comum
        logging.warning("Este Flet não aceita cantos cortados", exc_info=True)
        return ft.Container(bgcolor=cor, border=borda, border_radius=4, **fora, **kw)


def moeda(tam=16):
    # No tema Cyberpunk os pontos são eurodólares (€$); no sazonal, uma abóbora; senão, a moeda original do app.
    if _CYBERPUNK:
        return ft.Text("€$", size=max(9, round(tam * 0.8)), weight=ft.FontWeight.W_900, color=CYBER_AMARELO,
                       tooltip="Eurodólares (pontos)", no_wrap=True)
    if halloween_ativo():
        return ft.Text("🎃", size=tam, tooltip="Pontos")
    return ft.Image(src="moeda.png", width=tam, height=tam)


def vibrar(page):
    """Vibração curta de confirmação (no PC e nos testes, se não houver como vibrar, não faz nada)."""
    try:
        servico = getattr(page, "_vibrador", None)
        if servico is None:
            servico = page._vibrador = ft.HapticFeedback()
            page.services.append(servico)
        page.run_task(servico.light_impact)
    except Exception:
        pass


def etiqueta(*itens, tam=12):
    """Etiqueta com borda fina e cantos arredondados (como no programa do PC)."""
    return ft.Container(
        content=ft.Row(list(itens), spacing=4, tight=True, vertical_alignment=ft.CrossAxisAlignment.CENTER),
        border=ft.Border.all(1, ft.Colors.OUTLINE),
        border_radius=8,
        padding=ft.Padding.symmetric(horizontal=8, vertical=2),
    )
