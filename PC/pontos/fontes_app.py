"""Carrega a Roboto (e a Roboto Mono, para códigos e endereços) incluídas no pacote e aplica a Roboto
aos padrões do CustomTkinter/Tk."""
import os
import sys

ARQUIVOS_ROBOTO = ("Roboto-Regular.ttf", "Roboto-Medium.ttf", "Roboto-Bold.ttf")
ARQUIVOS_MONO = ("RobotoMono-Regular.ttf", "RobotoMono-Bold.ttf")

# Fonte de largura fixa usada só onde os dígitos precisam ser lidos com clareza (código de pareamento, IP).
# Se a Roboto Mono não carregar, cai para uma fonte de largura fixa do próprio sistema.
FAMILIA_MONO_PREFERIDA = "Roboto Mono"
FAMILIA_MONO_RESERVA = "Consolas" if sys.platform == "win32" else "Courier"

STATUS_FONTES = {
    "carregadas": [],
    "fallback_windows": [],
    "erros": [],
    "familia_padrao": "Roboto",
    "familia_mono": FAMILIA_MONO_RESERVA,  # vira "Roboto Mono" quando os dois arquivos carregam
}


def familia_mono():
    """Família para números que precisam de destaque: Roboto Mono, ou a reserva do sistema."""
    return STATUS_FONTES["familia_mono"]


def _pasta_base():
    # PyInstaller (onefile ou onedir) expõe os recursos em _MEIPASS; no modo fonte,
    # os arquivos ficam ao lado deste módulo, na pasta fontes/.
    if getattr(sys, "frozen", False) and getattr(sys, "_MEIPASS", None):
        return sys._MEIPASS
    return os.path.dirname(os.path.abspath(__file__))


def carregar_fontes():
    """Registra os TTFs no processo e configura a família correta por plataforma."""
    import customtkinter as ctk

    for chave in ("carregadas", "fallback_windows", "erros"):
        STATUS_FONTES[chave].clear()  # chamar de novo não duplica as entradas
    pasta = os.path.join(_pasta_base(), "fontes")
    arquivos = ARQUIVOS_ROBOTO + ARQUIVOS_MONO
    caminhos = [os.path.join(pasta, nome) for nome in arquivos]
    pendentes = []

    # API oficial do CustomTkinter. Importante: passar caminho absoluto, pois o
    # programa pode estar rodando de dentro do executável empacotado.
    gerenciador = getattr(ctk, "FontManager", None)
    carregar = getattr(gerenciador, "load_font", None) if gerenciador else None
    for caminho in caminhos:
        if not os.path.isfile(caminho):
            STATUS_FONTES["erros"].append(f"Arquivo ausente: {caminho}")
            pendentes.append(caminho)
            continue
        if callable(carregar):
            try:
                resultado = carregar(os.path.abspath(caminho))
                if resultado is False:
                    pendentes.append(caminho)
                else:
                    STATUS_FONTES["carregadas"].append(os.path.basename(caminho))
            except Exception as erro:
                STATUS_FONTES["erros"].append(f"FontManager {os.path.basename(caminho)}: {erro}")
                pendentes.append(caminho)
        else:
            pendentes.append(caminho)

    # Fallback nativo do Windows, sem instalar a fonte para todos os usuários.
    # FR_PRIVATE mantém a fonte disponível somente durante a execução do app.
    if sys.platform == "win32" and pendentes:
        try:
            import ctypes
            gdi = ctypes.WinDLL("gdi32", use_last_error=True)
            add = gdi.AddFontResourceExW
            add.argtypes = [ctypes.c_wchar_p, ctypes.c_uint, ctypes.c_void_p]
            add.restype = ctypes.c_int
            for caminho in pendentes:
                if os.path.isfile(caminho) and add(os.path.abspath(caminho), 0x10, None):
                    STATUS_FONTES["fallback_windows"].append(os.path.basename(caminho))
                elif os.path.isfile(caminho):
                    STATUS_FONTES["erros"].append(f"Windows não registrou: {os.path.basename(caminho)}")
            if STATUS_FONTES["fallback_windows"]:
                user32 = ctypes.WinDLL("user32", use_last_error=True)
                user32.SendMessageW(0xFFFF, 0x001D, 0, 0)  # WM_FONTCHANGE
        except Exception as erro:
            STATUS_FONTES["erros"].append(f"Fallback Windows: {erro}")

    # No CustomTkinter a família fica dentro da configuração específica do SO
    # (Windows/Linux/macOS). Alterar apenas theme['CTkFont']['family'] não tem
    # efeito: CTkFont consulta theme['CTkFont']['Windows']['family'] no Windows.
    try:
        configuracao = ctk.ThemeManager.theme.setdefault("CTkFont", {})
        for plataforma in ("Windows", "Linux", "macOS"):
            bloco = configuracao.get(plataforma)
            if isinstance(bloco, dict):
                bloco["family"] = "Roboto"
        configuracao["family"] = "Roboto"  # compatibilidade com temas antigos
        STATUS_FONTES["tema_configurado"] = True
    except Exception as erro:
        STATUS_FONTES["tema_configurado"] = False
        STATUS_FONTES["erros"].append(f"Tema CustomTkinter: {erro}")

    registradas = set(STATUS_FONTES["carregadas"]) | set(STATUS_FONTES["fallback_windows"])
    mono_ok = all(nome in registradas for nome in ARQUIVOS_MONO)
    STATUS_FONTES["familia_mono"] = FAMILIA_MONO_PREFERIDA if mono_ok else FAMILIA_MONO_RESERVA
    if not mono_ok:
        STATUS_FONTES["erros"].append(f"Roboto Mono indisponível: usando {FAMILIA_MONO_RESERVA} nos números em destaque")

    return len(STATUS_FONTES["carregadas"]) + len(STATUS_FONTES["fallback_windows"])


def aplicar_fontes_tk(root):
    """Configura também as fontes nomeadas do Tk para Canvas e widgets nativos."""
    import tkinter.font as tkfont

    nomes = (
        "TkDefaultFont", "TkTextFont", "TkMenuFont", "TkHeadingFont",
        "TkCaptionFont", "TkSmallCaptionFont", "TkIconFont", "TkTooltipFont",
    )
    aplicadas = []
    for nome in nomes:
        try:
            fonte = tkfont.nametofont(nome, root=root)
            fonte.configure(family="Roboto")
            aplicadas.append(nome)
        except Exception as erro:
            STATUS_FONTES["erros"].append(f"Fonte Tk {nome}: {erro}")
    STATUS_FONTES["fontes_tk"] = aplicadas
    return len(aplicadas)
