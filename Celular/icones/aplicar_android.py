"""Põe os ícones alternativos no projeto Android gerado pelo `flet build` (rodado pelo workflow, entre as duas passadas).

O Android não deixa o app trocar o próprio ícone; o jeito é declarar no manifesto um "apelido" (activity-alias) por
ícone, todos abrindo a mesma tela, e deixar só um deles ligado. O app liga e desliga os apelidos (icone_app.py).

O que este script faz em build/flutter/android/app/src/main:
- res/: os primeiros planos e fundos dos ícones Cyberpunk e Halloween (adaptativos e para Android 7), e a camada de
  uma cor (monocromática) também no ícone padrão: é ela que faz o "ícone temático" do Android 13+ funcionar;
- AndroidManifest.xml: tira o "abrir pela gaveta de apps" (MAIN/LAUNCHER) da MainActivity e cria um apelido para
  cada ícone, com o padrão ligado.

Pode rodar mais de uma vez (não duplica nada).
    python icones/aplicar_android.py --project-root build/flutter
"""
import argparse
import os
import re
import shutil
import sys

AQUI = os.path.dirname(os.path.abspath(__file__))
PNG = os.path.join(AQUI, "png")
# Sem __pycache__ em src/: o flet build veria o app "mudado" e o empacotaria de novo na segunda passada, o que
# quebra (o pacote Flutter do plugin de notificações some no meio do caminho).
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.join(os.path.dirname(AQUI), "src"))

from icone_app import APELIDOS  # noqa: E402  (nome do ícone -> nome do apelido no manifesto)

FUNDOS = {"cyberpunk": "#0A0A0D", "halloween": "#24112F"}
MONO = "ic_icone_monocromatico"
LAUNCHER = "android.intent.category.LAUNCHER"


def _escrever(caminho, texto):
    os.makedirs(os.path.dirname(caminho), exist_ok=True)
    with open(caminho, "w", encoding="utf-8") as f:
        f.write(texto)


def _adaptativo(fundo, frente):
    return ('<?xml version="1.0" encoding="utf-8"?>\n'
            '<adaptive-icon xmlns:android="http://schemas.android.com/apk/res/android">\n'
            f'    <background android:drawable="{fundo}"/>\n'
            f'    <foreground android:drawable="{frente}"/>\n'
            f'    <monochrome android:drawable="@drawable/{MONO}"/>\n'
            '</adaptive-icon>\n')


def recursos(res):
    """Copia os PNGs e escreve os ícones adaptativos. Devolve a lista do que foi criado."""
    feitos = []
    nodpi = os.path.join(res, "drawable-nodpi")
    os.makedirs(nodpi, exist_ok=True)
    shutil.copyfile(os.path.join(PNG, "monocromatico.png"), os.path.join(nodpi, f"{MONO}.png"))
    cores = ['<?xml version="1.0" encoding="utf-8"?>', "<resources>"]
    for nome, cor in FUNDOS.items():
        shutil.copyfile(os.path.join(PNG, f"{nome}_frente.png"), os.path.join(nodpi, f"ic_icone_{nome}_frente.png"))
        legado = os.path.join(res, "mipmap-xxxhdpi", f"ic_icone_{nome}.png")
        os.makedirs(os.path.dirname(legado), exist_ok=True)
        shutil.copyfile(os.path.join(PNG, f"{nome}_antigo.png"), legado)
        cores.append(f'    <color name="ic_icone_{nome}_fundo">{cor}</color>')
        _escrever(os.path.join(res, "mipmap-anydpi-v26", f"ic_icone_{nome}.xml"),
                  _adaptativo(f"@color/ic_icone_{nome}_fundo", f"@drawable/ic_icone_{nome}_frente"))
        feitos.append(f"ic_icone_{nome}")
    cores.append("</resources>")
    _escrever(os.path.join(res, "values", "icones_alternativos.xml"), "\n".join(cores) + "\n")
    # ícone padrão: só ganha a camada monocromática (o resto é o que o Flet gerou da moeda)
    for nome in ("ic_launcher.xml", "ic_launcher_round.xml"):
        caminho = os.path.join(res, "mipmap-anydpi-v26", nome)
        if not os.path.exists(caminho):
            continue
        texto = open(caminho, encoding="utf-8").read()
        if "<monochrome" not in texto:
            texto = texto.replace("</adaptive-icon>",
                                  f'    <monochrome android:drawable="@drawable/{MONO}"/>\n</adaptive-icon>')
            _escrever(caminho, texto)
        feitos.append(nome)
    return feitos


def manifesto(texto):
    """Troca o MAIN/LAUNCHER da MainActivity por um apelido por ícone. Devolve o manifesto novo."""
    if APELIDOS["padrao"] in texto:
        return texto  # já ajustado
    # o intent-filter que tem LAUNCHER (sem atravessar outro </intent-filter>)
    filtro = re.search(r"[ \t]*<intent-filter\b(?:(?!</intent-filter>).)*?" + re.escape(LAUNCHER)
                       + r".*?</intent-filter>[ \t]*\n?", texto, re.S)
    if not filtro:
        raise SystemExit("Não achei o intent-filter MAIN/LAUNCHER no AndroidManifest.xml")
    abre = texto.rfind("<activity", 0, filtro.start())
    nome = re.search(r'android:name="([^"]+)"', texto[abre:filtro.start()])
    fecha = texto.find("</activity>", filtro.end())
    if abre < 0 or not nome or fecha < 0:
        raise SystemExit("Não achei a activity que abre o app no AndroidManifest.xml")
    fecha += len("</activity>")
    apelidos = []
    for chave, apelido in APELIDOS.items():
        icone = "" if chave == "padrao" else f'\n            android:icon="@mipmap/ic_icone_{chave}"'
        apelidos.append(
            f'\n        <activity-alias\n            android:name="{apelido}"\n'
            f'            android:targetActivity="{nome.group(1)}"\n'
            f'            android:enabled="{"true" if chave == "padrao" else "false"}"\n'
            f'            android:exported="true"{icone}>\n'
            '            <intent-filter>\n'
            '                <action android:name="android.intent.action.MAIN"/>\n'
            f'                <category android:name="{LAUNCHER}"/>\n'
            '            </intent-filter>\n'
            '        </activity-alias>')
    novo = texto[:fecha] + "".join(apelidos) + texto[fecha:]
    return novo[:filtro.start()] + novo[filtro.end():]


def main():
    args = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    args.add_argument("--project-root", required=True, help="pasta do projeto Flutter (build/flutter)")
    raiz = os.path.join(args.parse_args().project_root, "android", "app", "src", "main")
    feitos = recursos(os.path.join(raiz, "res"))
    caminho = os.path.join(raiz, "AndroidManifest.xml")
    texto = open(caminho, encoding="utf-8").read()
    _escrever(caminho, manifesto(texto))
    print("Ícones alternativos:", ", ".join(feitos), "| apelidos:", ", ".join(APELIDOS.values()))


if __name__ == "__main__":
    main()
