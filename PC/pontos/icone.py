"""Desenho da moeda de pontos: usado no cabecalho, no icone da janela e no icone do .exe.

Rodar `python icone.py` gera o arquivo icone.ico (o atualização.bat já faz isso).
"""
import hashlib
import math
import os
import tempfile

from PIL import Image, ImageDraw


# --- Imagens já desenhadas guardadas no disco (pasta temporária) ------------------------------------------------
# Moeda e etiquetas de preço são desenhadas em alta resolução e reduzidas (bordas suaves): ~20-30 ms cada. Prontas,
# viram PNGs pequenos que a próxima abertura só lê (<1 ms). A chave leva a versão do programa: atualizou, redesenha.
_PASTA_CACHE = os.path.join(tempfile.gettempdir(), "lista-de-tarefas-imagens")
_LIMITE_ARQUIVOS_CACHE = 2000


def imagem_em_cache(chave, gerar):
    """A imagem PIL de `gerar()`, lida do disco se já foi desenhada antes com a mesma `chave` (tupla)."""
    try:
        from versao import VERSAO_PC
    except ImportError:
        VERSAO_PC = ""
    nome = hashlib.sha1(repr((VERSAO_PC,) + tuple(chave)).encode("utf-8")).hexdigest() + ".png"
    caminho = os.path.join(_PASTA_CACHE, nome)
    try:
        with Image.open(caminho) as im:
            im.load()
            return im.copy()
    except Exception:  # não existe (ou ficou pela metade): desenha de novo
        pass
    img = gerar()
    try:
        os.makedirs(_PASTA_CACHE, exist_ok=True)
        if len(os.listdir(_PASTA_CACHE)) > _LIMITE_ARQUIVOS_CACHE:  # nunca cresce sem fim
            for velho in os.listdir(_PASTA_CACHE):
                os.remove(os.path.join(_PASTA_CACHE, velho))
        temporario = f"{caminho}.{os.getpid()}.tmp"
        img.save(temporario, format="PNG", compress_level=1)
        os.replace(temporario, caminho)
    except Exception:  # pasta temporária sem escrita: só não guarda
        pass
    return img


_MOEDA_GRANDE = None  # a moeda em 1024 px: desenhada uma vez por abertura, e só se alguma não estiver no disco
_MOEDAS = {}  # tamanho -> imagem pronta


def desenhar_moeda(tamanho=256):
    """Moeda dourada com estrela, desenhada em alta resolução e reduzida (bordas suaves). Devolve uma cópia nova."""
    pronta = _MOEDAS.get(tamanho)
    if pronta is None:
        pronta = _MOEDAS[tamanho] = imagem_em_cache(("moeda", tamanho), lambda: _reduzir_moeda(tamanho))
    return pronta.copy()


def _reduzir_moeda(tamanho):
    global _MOEDA_GRANDE
    if _MOEDA_GRANDE is None:
        _MOEDA_GRANDE = _desenhar_moeda_grande()
    # reducing_gap: reduz em blocos antes do LANCZOS (3x mais rápido; diferença invisível, só nas bordas)
    return _MOEDA_GRANDE.resize((tamanho, tamanho), Image.LANCZOS, reducing_gap=3.0)


def _desenhar_moeda_grande():
    S = 1024
    img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    c = S / 2

    d.ellipse((24, 24, S - 24, S - 24), fill=(176, 112, 16, 255))        # aro escuro
    d.ellipse((60, 60, S - 60, S - 60), fill=(250, 200, 52, 255))        # face dourada
    d.ellipse((124, 124, S - 124, S - 124), outline=(214, 152, 24, 255), width=26)  # anel interno

    pontos = []
    for i in range(10):  # estrela de 5 pontas
        ang = -math.pi / 2 + i * math.pi / 5
        r = 250 if i % 2 == 0 else 108
        pontos.append((c + r * math.cos(ang), c + r * math.sin(ang) + 10))
    d.polygon(pontos, fill=(255, 244, 190, 255))
    d.line(pontos + [pontos[0]], fill=(214, 152, 24, 255), width=14, joint="curve")

    d.arc((92, 92, S - 92, S - 92), start=200, end=262, fill=(255, 250, 225, 255), width=26)  # brilho
    return img


def desenhar_chama(tamanho=64):
    """Chama laranja com núcleo amarelo: marca a sequência de dias em andamento."""
    S = 512
    img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    externa = [(256, 30), (330, 130), (410, 230), (430, 330), (390, 430), (320, 485), (256, 500), (192, 485),
               (122, 430), (82, 330), (102, 235), (160, 175), (190, 230), (226, 150)]
    d.polygon(externa, fill=(240, 120, 28, 255))
    d.line(externa + [externa[0]], fill=(240, 120, 28, 255), width=28, joint="curve")
    interna = [(256, 210), (316, 300), (340, 385), (305, 450), (256, 468), (207, 450), (172, 385), (196, 300)]
    d.polygon(interna, fill=(255, 205, 60, 255))
    d.line(interna + [interna[0]], fill=(255, 205, 60, 255), width=24, joint="curve")
    return img.resize((tamanho, tamanho), Image.LANCZOS)


def desenhar_icone_aba(nome, cor_hex, tamanho=64):
    """Quadrado arredondado na cor de destaque com um símbolo branco (uma aba = um desenho)."""
    S = 256
    img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle((0, 0, S - 1, S - 1), radius=58, fill=cor_hex)
    branco, w = (255, 255, 255, 255), 16

    if nome == "Tarefas":  # caixa de seleção com marca de verificação
        d.rounded_rectangle((60, 60, 196, 196), radius=28, outline=branco, width=w)
        d.line([(96, 130), (120, 156), (168, 100)], fill=branco, width=w, joint="curve")
    elif nome == "Recompensas":  # presente
        d.rounded_rectangle((66, 112, 190, 198), radius=14, outline=branco, width=w)
        d.rounded_rectangle((52, 86, 204, 114), radius=10, outline=branco, width=w)
        d.line([(128, 86), (128, 198)], fill=branco, width=w)
        d.ellipse((88, 46, 128, 88), outline=branco, width=12)
        d.ellipse((128, 46, 168, 88), outline=branco, width=12)
    elif nome == "Estatísticas":  # eixos e linha de crescimento
        d.line([(62, 62), (62, 194), (196, 194)], fill=branco, width=w, joint="curve")
        d.line([(88, 164), (120, 126), (148, 148), (192, 94)], fill=branco, width=w, joint="curve")
        d.line([(166, 94), (192, 94), (192, 120)], fill=branco, width=w, joint="curve")
    elif nome == "Histórico":  # relógio
        d.ellipse((58, 58, 198, 198), outline=branco, width=w)
        d.line([(128, 90), (128, 130), (158, 150)], fill=branco, width=w, joint="curve")
    elif nome == "Saúde":  # coração
        d.ellipse((56, 66, 134, 144), fill=branco)
        d.ellipse((122, 66, 200, 144), fill=branco)
        d.polygon([(62, 124), (194, 124), (128, 200)], fill=branco)
    elif nome == "Configurações":  # controles deslizantes
        for y, x in ((84, 100), (128, 156), (172, 116)):
            d.line([(60, y), (196, y)], fill=branco, width=12)
            d.ellipse((x - 20, y - 20, x + 20, y + 20), fill=branco)
            d.ellipse((x - 9, y - 9, x + 9, y + 9), fill=cor_hex)
    return img.resize((tamanho, tamanho), Image.LANCZOS)


def salvar_ico(caminho):
    tamanhos = [(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)]
    desenhar_moeda(256).save(caminho, format="ICO", sizes=tamanhos)


def desenhar_splash(versao=""):
    """Imagem da tela de abertura do .exe (o PyInstaller mostra assim que se clica, antes de o Python carregar)."""
    from PIL import ImageFont
    pasta = os.path.join(os.path.dirname(os.path.abspath(__file__)), "fontes")
    L, A, k = 380, 132, 2  # desenhada no dobro e reduzida: bordas e letras suaves
    img = Image.new("RGB", (L * k, A * k), (20, 20, 22))
    d = ImageDraw.Draw(img)
    d.rectangle((0, 0, L * k - 1, A * k - 1), outline=(58, 58, 62), width=2 * k)
    moeda = desenhar_moeda(72 * k)
    img.paste(moeda, (28 * k, (A - 72) // 2 * k), moeda)
    titulo = ImageFont.truetype(os.path.join(pasta, "Roboto-Bold.ttf"), 26 * k)
    texto = ImageFont.truetype(os.path.join(pasta, "Roboto-Regular.ttf"), 15 * k)
    d.text((118 * k, 38 * k), "Lista de tarefas", font=titulo, fill=(236, 236, 240))
    d.text((119 * k, 76 * k), "Abrindo…" + (f"  ·  v{versao}" if versao else ""), font=texto, fill=(160, 160, 168))
    return img.resize((L, A), Image.LANCZOS)


def salvar_splash(caminho):
    try:
        from versao import VERSAO_PC as versao
    except ImportError:
        versao = ""
    desenhar_splash(versao).save(caminho, format="PNG", optimize=True)


if __name__ == "__main__":
    pasta = os.path.dirname(os.path.abspath(__file__))
    salvar_ico(os.path.join(pasta, "icone.ico"))
    salvar_splash(os.path.join(pasta, "splash.png"))
    print("icone.ico e splash.png gerados")
