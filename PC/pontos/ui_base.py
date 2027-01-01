"""Lista de tarefas - interface (CustomTkinter)."""

import logging
import math
import logging.handlers
import colorsys
import functools
import time

import os


import sys

import tempfile

import threading

import tkinter as tk



import customtkinter as ctk
from customtkinter.windows.widgets.appearance_mode import CTkAppearanceModeBaseClass

from PIL import Image, ImageDraw, ImageTk





from icone import desenhar_moeda, imagem_em_cache, salvar_ico



def medir_tempo_ui(func):
    """Registra operações lentas da interface sem alterar o comportamento da função."""
    @functools.wraps(func)
    def wrapper(*args, **kwargs):
        inicio = time.perf_counter()
        try:
            return func(*args, **kwargs)
        finally:
            duracao = time.perf_counter() - inicio
            if duracao >= 0.15:
                logging.info("Desempenho UI: %s levou %.0f ms", func.__qualname__, duracao * 1000)
    return wrapper


TITULO = "Lista de tarefas"

from versao import VERSAO_PC as VERSAO
ALTURA_BANNER = 100

TAM_MINIATURA = (48, 64)

CARTAO_IMG = (220, 293)

CARTAO_L = 248

FILTRO_IMAGENS = [("Imagens", "*.png *.jpg *.jpeg *.webp *.bmp *.gif"), ("Todos os arquivos", "*.*")]

FUNDO_GRAFICO = ("gray90", "gray17")

TEXTO = ("gray10", "gray90")

def configurar_log(pasta):
    """Registra erros em log.txt ao lado dos dados, inclusive em builds sem console."""
    try:
        os.makedirs(pasta, exist_ok=True)
        caminho = os.path.abspath(os.path.join(pasta, "log.txt"))
        logger = logging.getLogger()
        # LISTA_TAREFAS_DEBUG=1: grava também os erros que o programa ignora de propósito (widget já destruído etc.),
        # para investigar um comportamento estranho sem encher o log no uso normal.
        logger.setLevel(logging.DEBUG if os.environ.get("LISTA_TAREFAS_DEBUG") else logging.INFO)
        if not any(isinstance(h, logging.FileHandler) and os.path.abspath(h.baseFilename) == caminho
                   for h in logger.handlers):
            # Com rotação: o log.txt nunca passa de ~0,5 MB (guarda também log.txt.1 e log.txt.2, mais antigos).
            handler = logging.handlers.RotatingFileHandler(
                caminho, maxBytes=500_000, backupCount=2, encoding="utf-8",
            )
            handler.setFormatter(logging.Formatter(
                "%(asctime)s [%(levelname)s] %(threadName)s: %(message)s"
            ))
            logger.addHandler(handler)
        logging.info("Aplicativo iniciado; versão %s", VERSAO)
        try:  # crash nativo (ctypes/Tk) não gera traceback do Python; o faulthandler grava a pilha em crash.txt
            import faulthandler
            if "unittest" in sys.modules:  # nos testes o arquivo aberto impediria apagar a pasta temporária (Windows)
                raise RuntimeError("faulthandler fica desligado nos testes")
            global _ARQUIVO_CRASH
            _ARQUIVO_CRASH = open(os.path.join(pasta, "crash.txt"), "a", encoding="utf-8")
            faulthandler.enable(file=_ARQUIVO_CRASH, all_threads=True)
        except Exception:
            logging.debug("faulthandler não ligado", exc_info=True)

        def excecao_global(tipo, valor, tb):
            logging.critical("Exceção não tratada", exc_info=(tipo, valor, tb))

        sys.excepthook = excecao_global
        if hasattr(threading, "excepthook"):
            def excecao_thread(args):
                logging.critical(
                    "Exceção não tratada na thread %s",
                    getattr(args.thread, "name", "desconhecida"),
                    exc_info=(args.exc_type, args.exc_value, args.exc_traceback),
                )
            threading.excepthook = excecao_thread
    except Exception:
        # A falha ao criar o log não deve impedir o aplicativo de abrir.
        pass

def chave_por_rotulo(mapa, rotulo):
    for chave, valor in mapa.items():
        if valor == rotulo:
            return chave
    return None

def _escurecer(cor_hex, fator=0.82):
    h = cor_hex.lstrip("#")
    r, g, b = (int(h[i:i + 2], 16) for i in (0, 2, 4))
    return "#%02x%02x%02x" % (int(r * fator), int(g * fator), int(b * fator))

# --- Fundos do modo escuro (como os temas do Discord: Padrão, Ônix = preto total, e fundos coloridos) -------------
# Só vale no modo escuro e só mexe nos cinzas de fundo (janela, painéis, cartões, campos, botões neutros); textos
# claros, a cor de destaque e as imagens ficam como estão. Fica em tema["fundo"], que é de cada aparelho.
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
_ONIX = ((0, 0), (36, 0), (43, 8), (61, 21), (115, 64), (135, 135))  # (cinza original, cinza no Ônix)
_fundo_ativo = FUNDO_PADRAO


def fundo_valido(chave):
    return chave if chave in FUNDOS else FUNDO_PADRAO


def _nivel_de_cinza(cor):
    """Nível (0-255) se a cor for um cinza (\"grayNN\" ou #rrggbb quase neutro); senão None (cores com matiz ficam de fora)."""
    if not isinstance(cor, str):
        return None
    c = cor.strip().lower()
    if c in ("gray", "grey"):
        return 190
    if c[:4] in ("gray", "grey") and c[4:].isdigit():
        return round(int(c[4:]) * 2.55)
    if len(c) == 7 and c[0] == "#":
        try:
            r, g, b = (int(c[i:i + 2], 16) for i in (1, 3, 5))
        except ValueError:
            return None
        if max(r, g, b) - min(r, g, b) <= 10:
            return (r + g + b) // 3
    return None


def _interpolar(x, pontos):
    for (x0, y0), (x1, y1) in zip(pontos, pontos[1:]):
        if x <= x1:
            return y0 + (y1 - y0) * (x - x0) / (x1 - x0) if x1 > x0 else y1
    return pontos[-1][1]


def cor_no_fundo(cor, fundo):
    """A mesma cor vista no `fundo` escolhido (só cinzas escuros mudam; o resto volta igual). O CustomTkinter
    pergunta isso a cada pintura de cada widget, então o resultado fica guardado.

    Uma cor que já é resultado desta conversão volta igual: um widget do CustomTkinter dentro de um tk.Frame
    comum (quadro_leve) herda o "bg" já convertido, e convertê-lo de novo escurecia o fundo até o preto."""
    try:
        if (cor, fundo) in _JA_CONVERTIDAS:
            return cor
        saida = _cor_no_fundo_guardada(cor, fundo)
    except TypeError:  # cor que não pode ser chave de cache (lista, por exemplo)
        return _calcular_cor_no_fundo(cor, fundo)
    if saida != cor:
        _JA_CONVERTIDAS.add((saida, fundo))
    return saida


_JA_CONVERTIDAS = set()  # (cor já convertida, fundo)


def _calcular_cor_no_fundo(cor, fundo):
    nivel = _nivel_de_cinza(cor)
    if fundo == CYBERPUNK:
        return cor if nivel is None else _cor_cyberpunk(nivel)
    if fundo not in FUNDOS or fundo == FUNDO_PADRAO or nivel is None or nivel >= 135:
        return cor
    if fundo == "onix":
        v = round(_interpolar(nivel, _ONIX))
        return "#%02x%02x%02x" % (v, v, v)
    peso = 1.0 if nivel <= 115 else (135 - nivel) / 20  # perto do limite, volta para o cinza original
    luz = (nivel * 0.88 * peso + nivel * (1 - peso)) / 255
    r, g, b = colorsys.hls_to_rgb(FUNDOS[fundo][1] / 360, luz, 0.34 * peso)
    return "#%02x%02x%02x" % (round(r * 255), round(g * 255), round(b * 255))


_cor_no_fundo_guardada = functools.lru_cache(maxsize=8192)(_calcular_cor_no_fundo)

_FIXAS = set()  # cores que não passam pelo fundo ativo (as amostras da paleta)


def cor_da_amostra(cinza, chave):
    """Um cinza do tema escuro original (0-100, como em "gray14") visto no fundo `chave`, imune ao fundo ativo: as
    amostras da paleta mostram cada fundo como ele é. O azul muda 1 ponto só para a cor ser reconhecível."""
    v = round(cinza * 2.55)
    cor = cor_no_fundo("#%02x%02x%02x" % (v, v, v), chave)
    r, g, b = (int(cor[i:i + 2], 16) for i in (1, 3, 5))
    fixa = "#%02x%02x%02x" % (r, g, b + 1 if b < 255 else b - 1)
    _FIXAS.add(fixa)
    return fixa


def fundo_ativo():
    return _fundo_ativo


def definir_fundo(chave):
    global _fundo_ativo
    _fundo_ativo = CYBERPUNK if chave == CYBERPUNK else fundo_valido(chave)


def cor_do_modo(par):
    """Cor de um par (claro, escuro) no modo atual, já com o fundo escolhido (para widgets do Tk puro e imagens)."""
    if ctk.get_appearance_mode() == "Light":
        return par[0]
    return cor_no_fundo(par[1], _fundo_ativo)


_aplicar_modo_original = CTkAppearanceModeBaseClass._apply_appearance_mode


def _aplicar_modo_com_fundo(self, cor):
    """Ponto único por onde todo widget do CustomTkinter resolve suas cores: no modo escuro, passa pelo fundo."""
    resolvida = _aplicar_modo_original(self, cor)
    if resolvida in _FIXAS:
        return resolvida
    if _fundo_ativo != FUNDO_PADRAO and getattr(self, "_CTkAppearanceModeBaseClass__appearance_mode", 0) == 1:
        return cor_no_fundo(resolvida, _fundo_ativo)
    return resolvida


CTkAppearanceModeBaseClass._apply_appearance_mode = _aplicar_modo_com_fundo


# --- Desenho adiado: cada widget do CustomTkinter é desenhado uma vez por ciclo, não a cada ajuste ---------------
# O CustomTkinter redesenha o widget inteiro (todas as formas do canvas) ao ser criado, a cada configure() e a cada
# mudança de tamanho durante o encaixe da janela: ao montar a interface, 145 widgets eram desenhados 614 vezes.
# Aqui os pedidos ficam guardados e cada widget é desenhado uma só vez quando o Tk fica ocioso (antes de pintar a
# tela, então não aparece nada pela metade). LISTA_TAREFAS_DESENHO_DIRETO=1 volta ao comportamento original.
_DESENHOS_PENDENTES = {}  # widget -> [função _draw original, sem atualizar cores?]
_desenho_agendado = None   # raiz do Tk em que a descarga está agendada
_descarregando = False
_desenhando = set()  # widgets no meio do próprio desenho (a classe pode chamar o _draw da classe-mãe)


def _descarregar_desenhos():
    global _desenho_agendado, _descarregando
    _desenho_agendado = None
    _descarregando = True
    try:
        while _DESENHOS_PENDENTES:
            widget, (funcao, sem_cores, _raiz) = next(iter(_DESENHOS_PENDENTES.items()))
            del _DESENHOS_PENDENTES[widget]
            try:
                if widget.winfo_exists():
                    _desenhando.add(widget)
                    try:
                        funcao(widget, sem_cores)
                    finally:
                        _desenhando.discard(widget)
            except tk.TclError:  # destruído no meio do caminho
                pass
            except Exception:
                logging.exception("Falha ao desenhar %s", type(widget).__name__)
    finally:
        _descarregando = False


def desenhos_pendentes():
    """Quantos widgets ainda esperam o desenho adiado."""
    return len(_DESENHOS_PENDENTES)


def descarregar_desenhos():
    """Desenha agora o que estava pendente (para quem precisa do canvas pronto antes de o Tk ficar ocioso)."""
    if _DESENHOS_PENDENTES and not _descarregando:
        _descarregar_desenhos()


def _adiar_desenho(original):
    @functools.wraps(original)
    def _draw(self, no_color_updates=False):
        global _desenho_agendado
        if self in _desenhando:  # super()._draw() de dentro do próprio desenho
            return original(self, no_color_updates)
        if _descarregando:  # outro widget pediu durante a descarga (ex.: update_idletasks do CTkScrollbar): entra na fila
            pendente = _DESENHOS_PENDENTES.get(self)
            if pendente is None:
                _DESENHOS_PENDENTES[self] = [original, no_color_updates, self._root()]
            else:
                pendente[1] = pendente[1] and no_color_updates
            return None
        try:
            raiz = self._root()
        except Exception:
            return original(self, no_color_updates)
        pendente = _DESENHOS_PENDENTES.get(self)
        if pendente is None:
            _DESENHOS_PENDENTES[self] = [original, no_color_updates, raiz]
        else:
            pendente[1] = pendente[1] and no_color_updates  # um pedido com cores vale para todos
        if _desenho_agendado is not raiz:
            try:
                raiz.after_idle(_descarregar_desenhos)
                _desenho_agendado = raiz
            except tk.TclError:
                _DESENHOS_PENDENTES.pop(self, None)
                return original(self, no_color_updates)
    _draw._desenho_adiado = True
    return _draw


def _instalar_desenho_adiado():
    vistos, pilha = set(), [ctk.CTkBaseClass]
    while pilha:
        classe = pilha.pop()
        if classe in vistos:
            continue
        vistos.add(classe)
        pilha.extend(classe.__subclasses__())
        funcao = classe.__dict__.get("_draw")
        if funcao is not None and not getattr(funcao, "_desenho_adiado", False):
            classe._draw = _adiar_desenho(funcao)


_destroy_tk_original = tk.Tk.destroy


def _destroy_tk(self):
    """Uma janela principal destruída leva junto os desenhos pendentes dela. Sem isso, a próxima descarga
    perguntava ao Tk sobre widgets de um interpretador que já não existe: no Windows isso derrubava o processo
    (segfault nos testes, que abrem e fecham várias janelas no mesmo processo)."""
    global _desenho_agendado
    for widget in [w for w, (_f, _c, raiz) in _DESENHOS_PENDENTES.items() if raiz is self]:
        del _DESENHOS_PENDENTES[widget]
    if _desenho_agendado is self:
        _desenho_agendado = None
    return _destroy_tk_original(self)


_update_idletasks_original = tk.Misc.update_idletasks


def _update_idletasks(self):
    if _descarregando:  # o CTkScrollbar/CTkOptionMenu pedem isso dentro do _draw: aninhado na descarga, atrapalhava o encaixe
        return None
    return _update_idletasks_original(self)


if os.environ.get("LISTA_TAREFAS_DESENHO_DIRETO") != "1":
    _instalar_desenho_adiado()
    tk.Misc.update_idletasks = _update_idletasks
    tk.Tk.destroy = _destroy_tk


# --- Tema Cyberpunk (como o do celular): sempre escuro, preto azulado, amarelo, ciano e vermelho, cantos retos -------
CYBER_AMARELO = "#D9C93B"
CYBER_CIANO = "#3FC1D1"
CYBER_VERMELHO = "#E0304F"
CYBER_PRETO = "#0A0A0D"
CYBERPUNK = "cyberpunk"  # tema["estilo"]; também é o "fundo" interno usado por ele (fora da paleta de fundos)
CYBER_CANTO = 10           # tamanho do corte nos cantos dos cartões (o mesmo do celular)
CYBER_CONTORNO = "#7A2536"  # contorno fino dos cartões (o mesmo do celular)
_CANTOS_CORTADOS = False    # tema Cyberpunk ligado: os cartões (CartaoSuave) saem com os cantos cortados


def cyberpunk_ativo():
    """Tema Cyberpunk em uso (definido em aplicar_tema)."""
    return _CANTOS_CORTADOS


def raio_ui(raio):
    """Raio dos cantos de um quadro/botão com raio fixo no código: no Cyberpunk, quase reto (o CustomTkinter não
    sabe cortar em diagonal; o tema de fábrica dele já fica com 2-3 px nesse estilo)."""
    return 2 if _CANTOS_CORTADOS else raio


def desenhar_eurodolar(altura, escala=3, cor=None):
    """"€$" em amarelo neon, os pontos do tema Cyberpunk (no lugar da moeda, como no celular). Devolve a imagem
    PIL em `escala` vezes o tamanho e a largura lógica; a altura lógica é `altura`."""
    from PIL import ImageFont

    def gerar():
        sup = 4
        esc = escala * sup
        fonte = ImageFont.truetype(_caminho_fonte_roboto(True), round(altura * 0.92 * esc))
        larg = math.ceil(fonte.getlength("€$") / esc) + 1
        img = Image.new("RGBA", (larg * esc, altura * esc), (0, 0, 0, 0))
        ImageDraw.Draw(img).text((larg * esc / 2, altura * esc / 2), "€$", font=fonte,
                                 fill=cor or CYBER_AMARELO, anchor="mm", stroke_width=round(esc * 0.35),
                                 stroke_fill=cor or CYBER_AMARELO)  # traço = letra mais grossa (o W900 do celular)
        return img.resize((larg * escala, altura * escala), Image.Resampling.LANCZOS)
    img = imagem_em_cache(("eurodolar", altura, escala, cor), gerar)
    return img, img.width // escala
_TEMA_ORIGINAL = None  # cópia do tema do CustomTkinter antes de qualquer mudança (para voltar do Cyberpunk)


def cyberpunk(tema):
    return (tema or {}).get("estilo") == CYBERPUNK


def cor_destaque(tema):
    """A cor de destaque que vale: a escolhida ou, no tema Cyberpunk, o amarelo."""
    return CYBER_AMARELO if cyberpunk(tema) else tema["cor"]


def _cor_cyberpunk(nivel):
    """Cinzas do modo escuro no Cyberpunk: fundos quase pretos com um toque de azul; textos claros puxando ao ciano."""
    if nivel >= 170:  # textos e ícones claros
        return "#%02x%02x%02x" % (round(nivel * 0.84), nivel, min(255, round(nivel * 1.0)))
    v = _interpolar(nivel, _ONIX)
    return "#%02x%02x%02x" % (round(v * 0.9) + 10, round(v * 0.9) + 10, round(v) + 13)


def aplicar_tema(tema):
    """Aplica modo (claro/escuro), fundo do modo escuro e cor de destaque. Vale para os widgets criados a partir daqui."""
    global _TEMA_ORIGINAL
    import copy
    base = ctk.ThemeManager.theme
    if _TEMA_ORIGINAL is None:
        _TEMA_ORIGINAL = copy.deepcopy(base)
    else:  # volta ao tema de fábrica antes de aplicar (senão os cantos retos do Cyberpunk ficariam para sempre)
        base.clear()
        base.update(copy.deepcopy(_TEMA_ORIGINAL))
    global _CANTOS_CORTADOS
    cyber = cyberpunk(tema)
    _CANTOS_CORTADOS = cyber
    definir_fundo(CYBERPUNK if cyber else tema.get("fundo"))
    ctk.set_appearance_mode("dark" if cyber else tema["modo"])
    cor = cor_destaque(tema)
    hover = _escurecer(cor)
    escuro = _escurecer(cor, 0.65)

    def definir(widget, **valores):
        if widget in base:
            for chave, valor in valores.items():
                base[widget][chave] = [valor, valor]

    definir("CTkButton", fg_color=cor, hover_color=hover)
    definir("CTkCheckBox", fg_color=cor, hover_color=hover)
    definir("CTkProgressBar", progress_color=cor)
    definir("CTkOptionMenu", fg_color=cor, button_color=hover, button_hover_color=escuro)
    definir("CTkSegmentedButton", selected_color=cor, selected_hover_color=hover)
    if cyber:
        # texto preto sobre o amarelo; abas selecionadas em vermelho (o texto claro continua legível)
        definir("CTkButton", text_color=CYBER_PRETO, border_color=CYBER_CIANO)
        definir("CTkOptionMenu", text_color=CYBER_PRETO)
        definir("CTkCheckBox", checkmark_color=CYBER_PRETO, border_color=CYBER_CIANO)
        definir("CTkSwitch", progress_color=cor)
        definir("CTkSegmentedButton", selected_color=CYBER_VERMELHO, selected_hover_color=_escurecer(CYBER_VERMELHO))
        definir("CTkEntry", border_color="#2A5A62")
        for widget, raio in (("CTkButton", 2), ("CTkFrame", 3), ("CTkEntry", 2), ("CTkOptionMenu", 2),
                             ("CTkSegmentedButton", 2), ("CTkCheckBox", 2), ("CTkTextbox", 2),
                             ("CTkComboBox", 2), ("CTkScrollbar", 2), ("CTkProgressBar", 0)):
            if widget in base and "corner_radius" in base[widget]:
                base[widget]["corner_radius"] = raio

def caminho_icone():
    """Arquivo .ico da moeda (gerado em pasta temporária) para as janelas do programa."""
    caminho = os.path.join(tempfile.gettempdir(), "pontos_icone.ico")
    if not os.path.exists(caminho):
        salvar_ico(caminho)
    return caminho

def plural_dias(n):
    return f"{n} dia{'s' if n != 1 else ''}"

def desenhar_icone_simples(nome, cor, tamanho=16):
    """Ícones de ação (estrela, X, setas) desenhados em alta resolução e reduzidos, com bordas suaves.

    Substituem os símbolos de texto (★ ☆ ✕ ◀ ▶), que o Windows desenha serrilhados quando a suavização de fontes
    está desligada. `cor` é uma tupla (r, g, b)."""
    S = 512
    img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    cor_a = tuple(cor) + (255,)
    g = 40  # espessura dos traços
    if nome in ("estrela", "estrela_vazia"):
        pontos = []
        for i in range(10):
            ang = -math.pi / 2 + i * math.pi / 5
            r = 236 if i % 2 == 0 else 98
            pontos.append((S / 2 + r * math.cos(ang), S / 2 + 14 + r * math.sin(ang)))
        if nome == "estrela":
            d.polygon(pontos, fill=cor_a)
            d.line(pontos + [pontos[0]], fill=cor_a, width=22, joint="curve")
        else:
            d.line(pontos + [pontos[0]], fill=cor_a, width=g - 8, joint="curve")
    elif nome == "x":
        d.line([(120, 120), (392, 392)], fill=cor_a, width=g)
        d.line([(392, 120), (120, 392)], fill=cor_a, width=g)
        for x, y in ((120, 120), (392, 392), (392, 120), (120, 392)):  # pontas arredondadas
            d.ellipse((x - g / 2, y - g / 2, x + g / 2, y + g / 2), fill=cor_a)
    elif nome == "info":  # "i" num círculo: detalhes e histórico da tarefa
        d.ellipse((70, 70, 442, 442), outline=cor_a, width=g - 4)
        d.ellipse((S / 2 - 26, 150, S / 2 + 26, 202), fill=cor_a)
        d.rounded_rectangle((S / 2 - 22, 232, S / 2 + 22, 370), radius=22, fill=cor_a)
    elif nome in ("seta_esq", "seta_dir"):
        sinal = -1 if nome == "seta_esq" else 1
        meio = S / 2
        pts = [(meio - sinal * 70, 110), (meio + sinal * 80, 256), (meio - sinal * 70, 402)]
        d.line(pts, fill=cor_a, width=g + 8, joint="curve")
        for x, y in (pts[0], pts[2]):
            d.ellipse((x - (g + 8) / 2, y - (g + 8) / 2, x + (g + 8) / 2, y + (g + 8) / 2), fill=cor_a)
    elif nome == "renovar":  # seta em círculo: gerar novo código
        d.arc((86, 86, 426, 426), start=-55, end=235, fill=cor_a, width=g + 8)
        d.polygon([(64, 84), (238, 66), (200, 236)], fill=cor_a)  # ponta da seta, no começo da abertura
    elif nome == "qr":  # cantoneiras, três marcadores e alguns módulos
        for x, y, sx, sy in ((40, 40, 1, 1), (472, 40, -1, 1), (40, 472, 1, -1), (472, 472, -1, -1)):
            d.line([(x, y + sy * 100), (x, y), (x + sx * 100, y)], fill=cor_a, width=g - 6, joint="curve")
        for x, y in ((112, 112), (284, 112), (112, 284)):
            d.rounded_rectangle((x, y, x + 116, y + 116), radius=24, outline=cor_a, width=34)
            d.rectangle((x + 46, y + 46, x + 70, y + 70), fill=cor_a)
        for x, y in ((284, 284), (356, 356), (284, 356), (356, 284)):
            d.rounded_rectangle((x, y, x + 44, y + 44), radius=10, fill=cor_a)
    return img.resize((tamanho, tamanho), Image.Resampling.LANCZOS)


def suavizacao_de_fontes_ativa():
    """True/False conforme a opção "Suavizar bordas das fontes da tela" do Windows; None se não der para saber
    (outro sistema, ou a consulta falhou). Com ela desligada, todo texto do Tk (e os cantos arredondados do
    CustomTkinter, que são desenhados como texto) fica serrilhado."""
    if sys.platform != "win32":
        return None
    try:
        import ctypes
        ligada = ctypes.c_int(0)
        if ctypes.windll.user32.SystemParametersInfoW(0x004A, 0, ctypes.byref(ligada), 0):  # SPI_GETFONTSMOOTHING
            return bool(ligada.value)
    except Exception:
        logging.debug("Não consegui consultar a suavização de fontes do Windows", exc_info=True)
    return None


def rgb_de(widget, cor, indice):
    """(r, g, b) de uma cor do CustomTkinter (texto "#rrggbb"/"gray20", ou par (claro, escuro)) no modo `indice`
    (0 = claro, 1 = escuro). Serve para pintar imagens que ficam certas nos dois temas."""
    if isinstance(cor, (tuple, list)):
        cor = cor[indice]
    if indice == 1:
        cor = cor_no_fundo(cor, _fundo_ativo)
    try:
        r, g, b = widget.winfo_rgb(cor)
        return (r // 257, g // 257, b // 257)
    except Exception:
        return (128, 128, 128)


def _caminho_fonte_roboto(negrito=False):
    from fontes_app import _pasta_base
    return os.path.join(_pasta_base(), "fontes", "Roboto-Bold.ttf" if negrito else "Roboto-Regular.ttf")


def desenhar_etiqueta(texto, tam_fonte, cor_texto, cor_borda, altura, moeda=False, negrito=False, largura=None,
                      raio=8, espaco=9, escala=3):
    """Etiqueta (borda fina, cantos arredondados, texto e, se pedido, a moeda) desenhada inteira como imagem, com
    bordas e letras suavizadas mesmo que o Windows esteja com a suavização de fontes desligada.
    Devolve (imagem PIL em `escala` vezes o tamanho, largura, altura) com largura/altura em pixels lógicos.
    A imagem pronta fica guardada no disco (icone.imagem_em_cache): nas próximas aberturas é só lida."""
    cyber = _CANTOS_CORTADOS  # Cyberpunk: cantos cortados e "€$" no lugar da moeda
    chave = ("etiqueta", texto, tam_fonte, tuple(cor_texto), tuple(cor_borda), altura, moeda, negrito, largura, raio,
             espaco, escala, cyber)
    img = imagem_em_cache(chave, lambda: _desenhar_etiqueta(texto, tam_fonte, cor_texto, cor_borda, altura, moeda,
                                                          negrito, largura, raio, espaco, escala, cyber)[0])
    return img, img.width // escala, img.height // escala


def _desenhar_etiqueta(texto, tam_fonte, cor_texto, cor_borda, altura, moeda, negrito, largura, raio, espaco, escala,
                       cyber=False):
    from PIL import ImageFont
    sup = 4  # desenha em escala*sup e reduz: bordas bem suaves
    fonte = ImageFont.truetype(_caminho_fonte_roboto(negrito), round(tam_fonte * escala * sup))
    texto_larg = fonte.getlength(texto) / (escala * sup)
    lado_moeda = max(10, altura - 10) if moeda else 0
    esc = escala * sup
    icone = None
    larg_moeda = lado_moeda
    if moeda and cyber:
        icone, larg_moeda = desenhar_eurodolar(lado_moeda, escala=esc)
    conteudo = texto_larg + (larg_moeda + 4 if moeda else 0)
    larg = largura or math.ceil(conteudo + 2 * espaco + 2)
    img = Image.new("RGBA", (larg * esc, altura * esc), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    contorno = dict(outline=tuple(cor_borda) + (255,), width=esc)
    if cyber:  # cantos cortados em diagonal, como os chips do celular
        c = min(6, altura / 3) * esc
        W, H = larg * esc - 1, altura * esc - 1
        d.polygon([(c, 0), (W - c, 0), (W, c), (W, H - c), (W - c, H), (c, H), (0, H - c), (0, c)], **contorno)
    else:
        d.rounded_rectangle((0, 0, larg * esc - 1, altura * esc - 1), radius=min(raio, altura / 2) * esc, **contorno)
    x = (larg - conteudo) / 2 * esc
    d.text((x, altura * esc / 2), texto, font=fonte, fill=tuple(cor_texto) + (255,), anchor="lm")
    if moeda:
        if icone is None:
            icone = desenhar_moeda(round(lado_moeda * esc))
        img.alpha_composite(icone, (round(x + (texto_larg + 4) * esc), round((altura - lado_moeda) / 2 * esc)))
    return img.resize((larg * escala, altura * escala), Image.Resampling.LANCZOS), larg, altura


def desenhar_ponto(cor_hex, tamanho=14, escala=3):
    """Bolinha (indicador de dificuldade) com borda suave."""
    n = tamanho * escala * 4
    img = Image.new("RGBA", (n, n), (0, 0, 0, 0))
    ImageDraw.Draw(img).ellipse((1, 1, n - 2, n - 2), fill=cor_hex)
    return img.resize((tamanho * escala, tamanho * escala), Image.Resampling.LANCZOS)


def desenhar_caixa(marcada, cor_borda, cor_destaque, tamanho=24, escala=3):
    """Caixa de marcação: quadrado de cantos arredondados (vazio com borda, ou cheio na cor de destaque com um
    visto branco quando marcada)."""
    sup = 4
    n = tamanho * escala * sup
    img = Image.new("RGBA", (n, n), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    raio = 6 * escala * sup
    if marcada:
        d.rounded_rectangle((0, 0, n - 1, n - 1), radius=raio, fill=tuple(cor_destaque) + (255,))
        pts = [(n * 0.26, n * 0.52), (n * 0.43, n * 0.69), (n * 0.76, n * 0.33)]
        g = round(n * 0.11)
        d.line(pts, fill=(255, 255, 255, 255), width=g, joint="curve")
        for x, y in (pts[0], pts[2]):
            d.ellipse((x - g / 2, y - g / 2, x + g / 2, y + g / 2), fill=(255, 255, 255, 255))
    else:
        d.rounded_rectangle((0, 0, n - 1, n - 1), radius=raio, outline=tuple(cor_borda) + (255,),
                            width=round(2.5 * escala * sup))
    return img.resize((tamanho * escala, tamanho * escala), Image.Resampling.LANCZOS)


def desenhar_canto(canto, raio, fundo, borda=None, largura_borda=1, escala=3, cortado=False):
    """Cantos de um cartão arredondado: pinta só a parte de FORA do arco na cor do fundo (e, se houver, o arco
    da borda), deixando o resto transparente. Quatro destes sobre um retângulo reto dão cantos suaves.
    `canto`: "se", "sd", "ie" ou "id" (superior/inferior, esquerdo/direito).
    `cortado`: em vez do arco, um corte reto em diagonal (o canto do tema Cyberpunk, igual ao do celular)."""
    sup = 4
    R = raio * escala * sup
    if cortado:
        dentro = Image.new("L", (R, R), 0)  # 255 = dentro do cartão: o triângulo abaixo da diagonal
        ImageDraw.Draw(dentro).polygon([(R, 0), (R, R), (0, R)], fill=255)
        fora = Image.new("RGBA", (R, R), tuple(fundo) + (255,))
        fora.putalpha(dentro.point(lambda v: 255 - v))
        if borda is not None:
            # faixa de `largura_borda` px (medida na perpendicular) logo para dentro da diagonal
            s = round(largura_borda * escala * sup * math.sqrt(2))
            miolo = Image.new("L", (R, R), 0)
            ImageDraw.Draw(miolo).polygon([(R, s), (R, R), (s, R)], fill=255)
            faixa = Image.composite(Image.new("L", (R, R), 0), dentro, miolo)
            cor_faixa = Image.new("RGBA", (R, R), tuple(borda) + (255,))
            cor_faixa.putalpha(faixa)
            fora = Image.alpha_composite(cor_faixa, fora)
        if canto in ("sd", "id"):
            fora = fora.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
        if canto in ("ie", "id"):
            fora = fora.transpose(Image.Transpose.FLIP_TOP_BOTTOM)
        return fora.resize((raio * escala, raio * escala), Image.Resampling.LANCZOS)
    grande = Image.new("L", (2 * R, 2 * R), 0)
    ImageDraw.Draw(grande).ellipse((0, 0, 2 * R - 1, 2 * R - 1), fill=255)
    dentro = grande.crop((0, 0, R, R))  # quarto superior esquerdo do círculo: 255 = dentro do cartão
    fora = Image.new("RGBA", (R, R), tuple(fundo) + (255,))
    fora.putalpha(dentro.point(lambda v: 255 - v))
    if borda is not None:
        miolo = Image.new("L", (2 * R, 2 * R), 0)
        w = round(largura_borda * escala * sup)
        ImageDraw.Draw(miolo).ellipse((w, w, 2 * R - 1 - w, 2 * R - 1 - w), fill=255)
        anel = Image.new("L", (R, R), 0)
        anel.paste(grande.crop((0, 0, R, R)), (0, 0))
        anel = Image.composite(Image.new("L", (R, R), 0), anel, miolo.crop((0, 0, R, R)))
        cor_anel = Image.new("RGBA", (R, R), tuple(borda) + (255,))
        cor_anel.putalpha(anel)
        fora = Image.alpha_composite(cor_anel, fora)
    if canto in ("sd", "id"):
        fora = fora.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
    if canto in ("ie", "id"):
        fora = fora.transpose(Image.Transpose.FLIP_TOP_BOTTOM)
    return fora.resize((raio * escala, raio * escala), Image.Resampling.LANCZOS)


class CaixaMarcacao(ctk.CTkLabel):
    """Caixa de marcação feita de imagem (bordas suaves); mesma "cara" do CTkCheckBox: select/get e
    um comando chamado depois de cada clique."""

    def __init__(self, master, img_vazia, img_marcada, comando=None, tam=24):
        super().__init__(master, text="", image=img_vazia, width=tam, height=tam, cursor="hand2")
        self._imgs = (img_vazia, img_marcada)
        self._marcada = False
        self._comando = comando
        self.bind("<Button-1>", self._clicou)

    def _clicou(self, _evento=None):
        self._marcada = not self._marcada
        self.configure(image=self._imgs[1 if self._marcada else 0])
        if self._comando:
            self._comando()

    def get(self):
        return 1 if self._marcada else 0

    def select(self):
        self._marcada = True
        self.configure(image=self._imgs[1])


def cor_de_fundo(widget):
    """A cor (#rrggbb) que aparece atrás de `widget`, no modo claro/escuro atual."""
    w = widget
    while w is not None:
        try:
            if isinstance(w, ctk.CTkBaseClass) or isinstance(w, (ctk.CTk, ctk.CTkToplevel)):
                cor = w.cget("fg_color")
                if cor != "transparent":
                    return w._apply_appearance_mode(cor)
            else:
                return w.cget("bg")
        except (tk.TclError, ValueError, AttributeError):
            pass
        w = getattr(w, "master", None)
    return "#2b2b2b"


def quadro_leve(pai, **kwargs):
    """Um tk.Frame comum no lugar do CTkFrame transparente (~30x mais rápido de criar): as linhas da lista têm
    vários. Usa a cor de quem está atrás; ao passar o mouse, _pintar_bloco troca a cor dele junto."""
    f = tk.Frame(pai, bg=cor_de_fundo(pai), bd=0, highlightthickness=0, **kwargs)
    f._quadro_leve = True
    return f


class CartaoSuave(ctk.CTkFrame):
    """Cartão com cantos arredondados e suaves: um retângulo reto do Tk (as retas são sempre nítidas) com quatro
    pequenas imagens nos cantos. `fundos` = (rgb claro, rgb escuro) do que está atrás do cartão; `cor_borda` =
    (rgb claro, rgb escuro) de uma borda de 1 px, ou None.

    A borda de 1 px NÃO é a do CustomTkinter: o canvas dele deixa a reta de baixo (e, conforme a escala da tela, a
    da direita) 1 px para dentro, e os cantos de baixo ficavam desalinhados com ela. As quatro retas são faixas de
    1 px do próprio Tk, encostadas exatamente nas bordas do cartão, e os cantos se encaixam nas pontas delas."""

    def __init__(self, master, fundos, cor_borda=None, raio=8, cor_borda_tk=None, **kwargs):
        super().__init__(master, corner_radius=0, border_width=0, **kwargs)
        self._cantos = []
        self._retas = []
        cortado = _CANTOS_CORTADOS
        if cortado:  # tema Cyberpunk: cantos cortados em diagonal e contorno vermelho fino, como no celular
            raio = CYBER_CANTO
            if not cor_borda:
                rgb = tuple(int(CYBER_CONTORNO[i:i + 2], 16) for i in (1, 3, 5))
                cor_borda, cor_borda_tk = (rgb, rgb), CYBER_CONTORNO
        if cor_borda:
            cor = cor_borda_tk or "#%02x%02x%02x" % tuple(cor_borda[1])
            # o tk.Frame comum não é redimensionado pelo CustomTkinter: as medidas entram já na escala da tela
            r = round(self._apply_widget_scaling(raio))
            e = max(1, round(self._apply_widget_scaling(1)))
            lados = (dict(x=r, y=0, relwidth=1.0, width=-2 * r, height=e),                  # em cima
                     dict(x=r, rely=1.0, y=-e, relwidth=1.0, width=-2 * r, height=e),        # embaixo
                     dict(x=0, y=r, width=e, relheight=1.0, height=-2 * r),                  # à esquerda
                     dict(relx=1.0, x=-e, y=r, width=e, relheight=1.0, height=-2 * r))       # à direita
            for pos in lados:
                reta = tk.Frame(self, bg=cor, bd=0, highlightthickness=0)
                reta.place(**pos)
                self._retas.append(reta)
        posicoes = {"se": dict(x=0, y=0), "sd": dict(relx=1.0, x=-raio, y=0),
                    "ie": dict(x=0, rely=1.0, y=-raio), "id": dict(relx=1.0, x=-raio, rely=1.0, y=-raio)}
        # guardados na janela principal: imagens do Tk só valem dentro do programa (da janela) em que nasceram
        prontos = self.winfo_toplevel().__dict__.setdefault("_cantos_prontos", {})
        # Os cantos são tk.Label com a imagem já na escala da tela e no modo atual (claro/escuro): ~10x mais rápidos
        # de criar que o CTkLabel, e a lista tem quatro por tarefa. Trocar o tema remonta a janela inteira.
        escuro = ctk.get_appearance_mode() == "Dark"
        escala = self._get_widget_scaling()
        lado = max(1, round(raio * escala))
        fundo_cartao = self._apply_appearance_mode(self.cget("fg_color"))
        for canto, pos in posicoes.items():
            # os quatro cantos são iguais em todos os cartões da mesma cor: desenhados uma vez e compartilhados
            chave = (canto, raio, tuple(fundos[0]), tuple(fundos[1]),
                     tuple(cor_borda[0]) if cor_borda else None, tuple(cor_borda[1]) if cor_borda else None,
                     escuro, lado, cortado)
            imagem = prontos.get(chave)
            if imagem is None:
                i = 1 if escuro else 0
                pil = desenhar_canto(canto, raio, fundos[i], cor_borda[i] if cor_borda else None, cortado=cortado)
                imagem = prontos[chave] = ImageTk.PhotoImage(pil.resize((lado, lado), Image.Resampling.LANCZOS),
                                                             master=self.winfo_toplevel())
            rotulo = tk.Label(self, image=imagem, bd=0, highlightthickness=0, padx=0, pady=0, bg=fundo_cartao)
            rotulo._quadro_leve = True  # ao passar o mouse, a cor de trás (dentro do arco) acompanha o cartão
            rotulo.place(**{k: (round(v * escala) if k in ("x", "y") else v) for k, v in pos.items()},
                         width=lado, height=lado)
            self._cantos.append(rotulo)

    def elevar_cantos(self):
        for reta in self._retas:
            reta.lift()
        for rotulo in self._cantos:
            rotulo.lift()


def misturar_cor(cor_hex, alvo, fracao):
    """Mistura a cor com o alvo (255 = clarear, 0 = escurecer); usada para achar tons de destaque legíveis."""
    cor = str(cor_hex).lstrip("#")
    try:
        r, g, b = (int(cor[i:i + 2], 16) for i in (0, 2, 4))
    except ValueError:
        return "#6aa9e8"
    return "#%02x%02x%02x" % tuple(round(c + (alvo - c) * fracao) for c in (r, g, b))


class BarraLateral(ctk.CTkFrame):
    """Menu principal na lateral esquerda: um botão por aba (ícone + nome), com o item atual destacado.

    Tem a mesma "cara" da barra segmentada que ela substitui (`_buttons_dict`, `set`, `get`), então o resto do
    programa troca de aba e atualiza ícones sem saber qual das duas está na tela.
    """
    LARGURA = 176
    ICONE_ESCURO_NA_SELECAO = False  # o fundo do item atual já é de destaque: o ícone não precisa escurecer

    def __init__(self, master, valores, comando, cor_destaque, **kwargs):
        super().__init__(master, fg_color="transparent", width=self.LARGURA, **kwargs)
        self._comando = comando
        self._atual = ""
        self._buttons_dict = {}
        self._cor = cor_destaque
        for nome in valores:
            botao = ctk.CTkButton(
                self, text=nome, anchor="w", width=self.LARGURA, height=42, corner_radius=raio_ui(10), border_spacing=10,
                font=ctk.CTkFont(family="Roboto", size=14), fg_color="transparent",
                hover_color=("gray82", "gray22"), text_color=TEXTO, command=lambda n=nome: self._clicou(n),
            )
            botao.pack(fill="x", pady=2)
            self._buttons_dict[nome] = botao

    def _clicou(self, nome):
        self.set(nome)
        self._comando(nome)

    def get(self):
        return self._atual

    def set(self, nome):
        self._atual = nome
        fundo = (misturar_cor(self._cor, 255, 0.82), misturar_cor(self._cor, 0, 0.72))
        texto = (misturar_cor(self._cor, 0, 0.35), misturar_cor(self._cor, 255, 0.45))
        for chave, botao in self._buttons_dict.items():
            escolhido = chave == nome
            botao.configure(
                fg_color=fundo if escolhido else "transparent", text_color=texto if escolhido else TEXTO,
                hover_color=fundo if escolhido else ("gray82", "gray22"),
                font=ctk.CTkFont(family="Roboto", size=14, weight="bold" if escolhido else "normal"),
            )


class PainelAbas(ctk.CTkFrame):
    """Painel de conteúdo das abas, sem seletor próprio: a navegação é a barra de botões de cima.

    Substitui o CTkTabview que era usado com o seletor interno escondido (um remendo). Mantém a aparência
    e as medidas dele: o painel arredondado tem o mesmo fundo, o conteúdo fica 6 px para dentro dos lados
    e da base e 12 px abaixo da borda de cima (antes eram 24 px, o espaço onde ficava o seletor). Como no
    CTkTabview, a primeira aba adicionada já nasce selecionada e set() não chama nenhum comando.
    """
    FOLGA_TOPO = 12
    FOLGA = 6

    def __init__(self, master, **kwargs):
        super().__init__(master, **kwargs)
        self._quadros = {}
        self._atual = ""

    def add(self, nome):
        quadro = ctk.CTkFrame(self, fg_color="transparent", corner_radius=0)
        self._quadros[nome] = quadro
        if not self._atual:
            self.set(nome)
        return quadro

    def tab(self, nome):
        return self._quadros[nome]

    def get(self):
        return self._atual

    def set(self, nome):
        if nome not in self._quadros:
            raise ValueError(f"Não existe a aba '{nome}'")
        if self._atual in self._quadros:
            self._quadros[self._atual].pack_forget()
        self._atual = nome
        self._quadros[nome].pack(fill="both", expand=True, padx=self.FOLGA, pady=(self.FOLGA_TOPO, self.FOLGA))


def desenhar_icone_edicao(tamanho=48):
    """Ícone de edição em estilo minimalista, combinando quadrado e lápis."""
    escala = 3
    n = tamanho * escala
    img = Image.new("RGBA", (n, n), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    cor = (202, 213, 232, 255)  # azul-claro acinzentado do ícone do aplicativo
    grossura = max(3, n // 12)
    # Contorno de quadrado aberto no canto superior direito, com cantos arredondados.
    d.line([(n*0.68, n*0.16), (n*0.30, n*0.16), (n*0.18, n*0.28),
            (n*0.18, n*0.72), (n*0.29, n*0.83), (n*0.70, n*0.83),
            (n*0.81, n*0.72), (n*0.81, n*0.49)], fill=cor, width=grossura, joint="curve")
    # Lápis diagonal apontado para baixo/esquerda, com borracha separada.
    d.polygon([(n*0.30, n*0.67), (n*0.64, n*0.33), (n*0.73, n*0.42),
               (n*0.39, n*0.76), (n*0.27, n*0.80)], fill=cor)
    d.polygon([(n*0.66, n*0.30), (n*0.73, n*0.23), (n*0.82, n*0.32),
               (n*0.75, n*0.40)], fill=cor)
    d.line([(n*0.64, n*0.33), (n*0.73, n*0.42)], fill=(24, 27, 32, 255), width=max(2, grossura//3))
    return img.resize((tamanho, tamanho), Image.Resampling.LANCZOS)

def desenhar_icone_desfazer(tamanho=48):
    """Seta curva para a esquerda (desfazer), no mesmo estilo minimalista do ícone de edição."""
    escala = 4
    n = tamanho * escala
    img = Image.new("RGBA", (n, n), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    cor = (202, 213, 232, 255)
    g = max(3, n // 11)
    cx, cy, r = n * 0.50, n * 0.58, n * 0.25
    d.arc((cx - r, cy - r, cx + r, cy + r), start=270, end=100, fill=cor, width=g)  # sai do topo e desce à direita
    topo = cy - r
    d.polygon([(n * 0.17, topo), (n * 0.42, topo - n * 0.17), (n * 0.42, topo + n * 0.17)], fill=cor)  # ponta da seta
    d.line([(n * 0.38, topo), (cx, topo)], fill=cor, width=g)
    return img.resize((tamanho, tamanho), Image.Resampling.LANCZOS)


class Dica:
    """Balãozinho de texto que aparece perto do mouse depois de uma pausa sobre o widget (o tooltip)."""

    ATRASO_MS = 350

    def __init__(self, widget, texto):
        self.widget, self.texto = widget, texto
        self._job = None
        self._janela = None
        for evento, acao in (("<Enter>", self._agendar), ("<Leave>", self._esconder), ("<ButtonPress>", self._esconder)):
            try:
                widget.bind(evento, acao, add="+")
            except Exception:
                logging.debug("Ignorado em __init__ (ui_base.py)", exc_info=True)
        try:
            widget.bind("<Destroy>", self._esconder, add="+")
        except Exception:
            logging.debug("Ignorado em __init__ (ui_base.py)", exc_info=True)

    def _agendar(self, _evento=None):
        self._esconder()
        try:
            self._job = self.widget.after(self.ATRASO_MS, self._mostrar)
        except Exception:
            self._job = None

    def _mostrar(self):
        self._job = None
        try:
            x = self.widget.winfo_pointerx() + 12
            y = self.widget.winfo_pointery() + 16
            janela = tk.Toplevel(self.widget)
            janela.wm_overrideredirect(True)
            janela.wm_geometry(f"+{x}+{y}")
            try:
                janela.attributes("-topmost", True)
            except Exception:
                logging.debug("Ignorado em _mostrar (ui_base.py)", exc_info=True)
            tk.Label(janela, text=self.texto, bg="#1f1f1f", fg="#f0f0f0", padx=8, pady=3, borderwidth=1,
                     relief="solid", font=("Roboto", 10), wraplength=380, justify="left").pack()
            self._janela = janela
        except Exception:
            self._janela = None

    def _esconder(self, _evento=None):
        if self._job is not None:
            try:
                self.widget.after_cancel(self._job)
            except Exception:
                logging.debug("Ignorado em _esconder (ui_base.py)", exc_info=True)
            self._job = None
        if self._janela is not None:
            try:
                self._janela.destroy()
            except Exception:
                logging.debug("Ignorado em _esconder (ui_base.py)", exc_info=True)
            self._janela = None
