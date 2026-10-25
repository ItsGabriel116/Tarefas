"""Fundos do modo escuro (só do celular, só a aparência): o mesmo conjunto do programa do PC (Padrão, Ônix e seis
fundos coloridos escuros). A escolha fica em `tema["fundo"]`, que, como o resto do tema, é de cada aparelho.

Este módulo não usa o Flet: ele só calcula as cores (hex) das superfícies; quem aplica é `Tela.aplicar_tema`."""
import colorsys

FUNDOS = {  # chave: (nome mostrado, matiz em graus; None = sem cor)
    "padrao": ("Padrão", None),
    "onix": ("Ônix", None),
    "meia_noite": ("Meia-noite", 220),
    "oceano": ("Oceano", 190),
    "floresta": ("Floresta", 150),
    "cafe": ("Café", 28),
    "vinho": ("Vinho", 345),
    "ameixa": ("Ameixa", 275),
}
FUNDO_PADRAO = "padrao"
AMOSTRA_PADRAO = "#1b1b1f"  # o cinza escuro de sempre, só para a bolinha de amostra do Padrão

# Luminosidade (0-1) de cada superfície, da mais funda (a janela) à mais alta (botões, campos).
_NIVEIS_COR = {"surface": 0.065, "surface_container_lowest": 0.045, "surface_container_low": 0.085,
               "surface_container": 0.105, "surface_container_high": 0.135, "surface_container_highest": 0.17}
_NIVEIS_ONIX = {"surface": 0, "surface_container_lowest": 0, "surface_container_low": 8,
                "surface_container": 13, "surface_container_high": 20, "surface_container_highest": 28}
SATURACAO = 0.34


def fundo_valido(chave):
    return chave if chave in FUNDOS else FUNDO_PADRAO


def _hex(r, g, b):
    return "#%02x%02x%02x" % (round(r * 255), round(g * 255), round(b * 255))


def esquema(chave):
    """Cores das superfícies do fundo escolhido (nomes iguais aos campos do ColorScheme do Flet); {} no Padrão."""
    chave = fundo_valido(chave)
    if chave == FUNDO_PADRAO:
        return {}
    if chave == "onix":
        return {campo: "#%02x%02x%02x" % (v, v, v) for campo, v in _NIVEIS_ONIX.items()}
    matiz = FUNDOS[chave][1] / 360
    return {campo: _hex(*colorsys.hls_to_rgb(matiz, luz, SATURACAO)) for campo, luz in _NIVEIS_COR.items()}


def amostra(chave):
    """Cor da bolinha de amostra do fundo (a da janela)."""
    return esquema(chave).get("surface", AMOSTRA_PADRAO)
