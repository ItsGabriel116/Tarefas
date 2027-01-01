"""Desenha os ícones alternativos do app (Cyberpunk e Halloween) e a versão de uma cor (ícone temático do Android 13+).

Os PNGs gerados ficam versionados em icones/png/; o build do APK só os copia (icones/aplicar_android.py). Rode de novo
depois de mudar um desenho:  python icones/gerar_icones.py

Ícone adaptativo do Android: 108 dp de lado, dos quais só o círculo central de ~66 dp aparece com certeza (o resto
pode ser cortado pela máscara do launcher). O primeiro plano é desenhado em 432 px (= 108 dp em xxxhdpi), com o
desenho dentro do círculo seguro.
"""
import math
import os

from PIL import Image, ImageDraw, ImageFilter

AQUI = os.path.dirname(os.path.abspath(__file__))
SAIDA = os.path.join(AQUI, "png")
LADO = 432  # primeiro plano adaptativo, xxxhdpi
SS = 4  # desenha 4x maior e reduz (bordas suaves)

# cores de fundo (camada de fundo do ícone adaptativo e dos ícones antigos)
FUNDOS = {"cyberpunk": "#0A0A0D", "halloween": "#24112F"}

AMARELO = (217, 201, 59, 255)
CIANO = (63, 193, 209, 255)
VERMELHO = (224, 48, 79, 255)
PRETO = (10, 10, 13, 255)


def _estrela(cx, cy, r_ext, r_int, giro=-90):
    pts = []
    for i in range(10):
        r = r_ext if i % 2 == 0 else r_int
        a = math.radians(giro + i * 36)
        pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
    return pts


def _octogono(cx, cy, meio, corte):
    """Quadrado de lado 2*meio com os cantos cortados em `corte` (o formato do tema Cyberpunk)."""
    x0, y0, x1, y1 = cx - meio, cy - meio, cx + meio, cy + meio
    return [(x0 + corte, y0), (x1 - corte, y0), (x1, y0 + corte), (x1, y1 - corte),
            (x1 - corte, y1), (x0 + corte, y1), (x0, y1 - corte), (x0, y0 + corte)]


def _tela():
    return Image.new("RGBA", (LADO * SS, LADO * SS), (0, 0, 0, 0))


def _reduzir(img, lado=LADO):
    return img.resize((lado, lado), Image.LANCZOS)


def cyberpunk():
    img = _tela()
    d = ImageDraw.Draw(img)
    c = LADO * SS / 2
    u = SS * 0.85  # a placa tem cantos: um pouco menor para eles caberem no círculo seguro
    # brilho ciano atrás (deslocado, como uma falha de tela)
    sombra = _tela()
    ImageDraw.Draw(sombra).polygon(_octogono(c + 10 * u, c + 8 * u, 118 * u, 34 * u), fill=CIANO)
    img.alpha_composite(sombra.filter(ImageFilter.GaussianBlur(6 * u)))
    # placa amarela de cantos cortados
    d.polygon(_octogono(c, c, 118 * u, 34 * u), fill=AMARELO)
    # faixa vermelha na diagonal de baixo
    d.polygon([(c + 30 * u, c + 118 * u), (c + 84 * u, c + 118 * u), (c + 118 * u, c + 84 * u),
               (c + 118 * u, c + 30 * u)], fill=VERMELHO)
    # estrela preta com contorno vazado
    d.polygon(_estrela(c - 4 * u, c + 2 * u, 82 * u, 34 * u), fill=PRETO)
    d.polygon(_estrela(c - 4 * u, c + 2 * u, 52 * u, 21 * u), fill=AMARELO)
    d.polygon(_estrela(c - 4 * u, c + 2 * u, 40 * u, 16 * u), fill=PRETO)
    # marcas de "interface": tracinhos no canto de cima
    for i in range(3):
        x = c - 92 * u + i * 16 * u
        d.rectangle([x, c - 104 * u, x + 9 * u, c - 98 * u], fill=PRETO)
    return _reduzir(img)


def halloween():
    img = _tela()
    d = ImageDraw.Draw(img)
    c = LADO * SS / 2
    u = SS
    laranja, escuro, claro = (238, 122, 28, 255), (176, 74, 14, 255), (255, 158, 64, 255)
    # abóbora: três gomos
    for dx, larg, cor in ((-52, 78, escuro), (52, 78, escuro), (0, 82, laranja)):
        d.ellipse([c + (dx - larg) * u, c - 82 * u, c + (dx + larg) * u, c + 104 * u], fill=cor)
    d.ellipse([c - 40 * u, c - 78 * u, c + 40 * u, c + 100 * u], fill=claro)
    d.ellipse([c - 70 * u, c - 80 * u, c + 70 * u, c + 102 * u], outline=escuro, width=5 * u)
    # cabinho e folha
    d.polygon([(c - 10 * u, c - 80 * u), (c + 12 * u, c - 80 * u), (c + 22 * u, c - 118 * u),
               (c + 6 * u, c - 120 * u)], fill=(74, 120, 46, 255))
    d.ellipse([c + 18 * u, c - 116 * u, c + 70 * u, c - 92 * u], fill=(98, 160, 60, 255))
    # estrela "entalhada", com a luz de dentro
    brilho = _tela()
    ImageDraw.Draw(brilho).polygon(_estrela(c, c + 10 * u, 62 * u, 26 * u), fill=(255, 226, 92, 255))
    img.alpha_composite(brilho.filter(ImageFilter.GaussianBlur(5 * u)))
    d.polygon(_estrela(c, c + 10 * u, 56 * u, 23 * u), fill=(255, 236, 140, 255))
    d.polygon(_estrela(c, c + 10 * u, 56 * u, 23 * u), outline=(120, 50, 10, 255), width=3 * u)
    return _reduzir(img)


def monocromatico():
    """Ícone temático: só o formato (o Android pinta com as cores do papel de parede). A moeda com a estrela vazada."""
    img = _tela()
    d = ImageDraw.Draw(img)
    c = LADO * SS / 2
    u = SS
    branco = (255, 255, 255, 255)
    d.ellipse([c - 100 * u, c - 100 * u, c + 100 * u, c + 100 * u], fill=branco)
    d.ellipse([c - 82 * u, c - 82 * u, c + 82 * u, c + 82 * u], fill=(0, 0, 0, 0))
    d.ellipse([c - 74 * u, c - 74 * u, c + 74 * u, c + 74 * u], fill=branco)
    d.polygon(_estrela(c, c + 4 * u, 56 * u, 23 * u), fill=(0, 0, 0, 0))
    return _reduzir(img)


def antigo(frente, fundo, lado=192):
    """Ícone de Android 7 (sem camadas): o primeiro plano sobre o fundo, recortado em quadrado de cantos redondos."""
    base = Image.new("RGBA", (LADO, LADO), fundo)
    base.alpha_composite(frente)
    # o Android 7 mostra o ícone inteiro: aproxima para o desenho ocupar mais
    corte = int(LADO * 0.14)
    base = base.crop((corte, corte, LADO - corte, LADO - corte)).resize((lado * SS, lado * SS), Image.LANCZOS)
    mascara = Image.new("L", base.size, 0)
    ImageDraw.Draw(mascara).rounded_rectangle([0, 0, base.width - 1, base.height - 1], radius=36 * SS, fill=255)
    base.putalpha(mascara)
    return base.resize((lado, lado), Image.LANCZOS)


def previa(frente, fundo, lado=96):
    """Miniatura redonda para mostrar nas Configurações do app."""
    base = Image.new("RGBA", (LADO, LADO), fundo)
    base.alpha_composite(frente)
    mascara = Image.new("L", (LADO, LADO), 0)
    ImageDraw.Draw(mascara).ellipse([LADO * 0.17, LADO * 0.17, LADO * 0.83, LADO * 0.83], fill=255)
    base.putalpha(mascara)
    corte = int(LADO * 0.17)
    return base.crop((corte, corte, LADO - corte, LADO - corte)).resize((lado, lado), Image.LANCZOS)


def main():
    os.makedirs(SAIDA, exist_ok=True)
    assets = os.path.join(os.path.dirname(AQUI), "src", "assets", "icones")
    os.makedirs(assets, exist_ok=True)
    for nome, desenho in (("cyberpunk", cyberpunk), ("halloween", halloween)):
        frente = desenho()
        frente.save(os.path.join(SAIDA, f"{nome}_frente.png"), optimize=True)
        antigo(frente, FUNDOS[nome]).save(os.path.join(SAIDA, f"{nome}_antigo.png"), optimize=True)
        previa(frente, FUNDOS[nome]).save(os.path.join(assets, f"{nome}.png"), optimize=True)
    monocromatico().save(os.path.join(SAIDA, "monocromatico.png"), optimize=True)
    # prévia do padrão: a moeda sobre o fundo do ícone
    moeda = Image.open(os.path.join(os.path.dirname(AQUI), "src", "assets", "icon.png")).convert("RGBA")
    frente = Image.new("RGBA", (LADO, LADO), (0, 0, 0, 0))
    m = moeda.resize((int(LADO * 0.6), int(LADO * 0.6)), Image.LANCZOS)
    frente.alpha_composite(m, ((LADO - m.width) // 2, (LADO - m.height) // 2))
    previa(frente, "#1b1b1f").save(os.path.join(assets, "padrao.png"), optimize=True)
    print("Ícones gerados em", SAIDA, "e prévias em", assets)


if __name__ == "__main__":
    main()
