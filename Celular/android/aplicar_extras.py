"""Atalhos do ícone e widget da tela inicial no projeto Android gerado pelo `flet build` (rodado pelo workflow, entre
as duas passadas, depois de icones/aplicar_android.py).

- Copia res/ e java/ desta pasta para build/flutter/android/app/src/main (o widget é uma classe Java pequena,
  lista.widget.WidgetTarefas, e os layouts dele; os ícones e textos dos atalhos).
- Gera res/xml/atalhos.xml: os atalhos que aparecem ao segurar o ícone ("Nova tarefa", "Resgatar tudo",
  "Sincronizar"). Cada um abre o app com o endereço listatarefas://atalho/<ação>, que o Flet entrega ao app como
  rota (/nova, /resgatar, /sincronizar). Precisa do applicationId e da classe da MainActivity, lidos do projeto.
- No AndroidManifest.xml: os atalhos em cada apelido de ícone (quem aparece na gaveta é o apelido), o recebedor do
  widget e o "deep linking" do Flutter ligado na MainActivity.

Pode rodar mais de uma vez (não duplica nada).
    python -B android/aplicar_extras.py --project-root build/flutter
"""
import argparse
import os
import re
import shutil

AQUI = os.path.dirname(os.path.abspath(__file__))
ESQUEMA, HOST = "listatarefas", "atalho"  # iguais aos do pyproject.toml e de src/atalhos_app.py
ATALHOS = (  # (id, ícone, texto curto, texto longo)
    ("nova", "ic_atalho_nova", "atalho_nova_curto", "atalho_nova"),
    ("resgatar", "ic_atalho_resgatar", "atalho_resgatar_curto", "atalho_resgatar"),
    ("sincronizar", "ic_atalho_sincronizar", "atalho_sincronizar_curto", "atalho_sincronizar"),
)
WIDGET = "lista.widget.WidgetTarefas"


def _copiar_arvore(origem, destino):
    for pasta, _, arquivos in os.walk(origem):
        alvo = os.path.join(destino, os.path.relpath(pasta, origem))
        os.makedirs(alvo, exist_ok=True)
        for nome in arquivos:
            shutil.copyfile(os.path.join(pasta, nome), os.path.join(alvo, nome))


def ids_do_projeto(app_dir, manifesto):
    """(applicationId, classe completa da MainActivity) a partir do build.gradle(.kts) e do manifesto."""
    gradle = ""
    for nome in ("build.gradle.kts", "build.gradle"):
        caminho = os.path.join(app_dir, nome)
        if os.path.exists(caminho):
            gradle = open(caminho, encoding="utf-8").read()
            break
    app_id = re.search(r'applicationId\s*=?\s*["\']([^"\']+)["\']', gradle)
    namespace = re.search(r'namespace\s*=?\s*["\']([^"\']+)["\']', gradle)
    if not app_id:
        raise SystemExit("Não achei o applicationId no build.gradle do app")
    base = (namespace or app_id).group(1)
    atividade = re.search(r'<activity\b[^>]*android:name="([^"]+)"', manifesto, re.S)
    if not atividade:
        raise SystemExit("Não achei a activity principal no AndroidManifest.xml")
    classe = atividade.group(1)
    if classe.startswith("."):
        classe = base + classe
    elif "." not in classe:
        classe = f"{base}.{classe}"
    return app_id.group(1), classe


def xml_atalhos(app_id, classe):
    itens = []
    for id_, icone, curto, longo in ATALHOS:
        itens.append(
            f'    <shortcut android:shortcutId="{id_}" android:enabled="true" android:icon="@drawable/{icone}"\n'
            f'        android:shortcutShortLabel="@string/{curto}" android:shortcutLongLabel="@string/{longo}">\n'
            f'        <intent android:action="android.intent.action.VIEW" android:targetPackage="{app_id}"\n'
            f'            android:targetClass="{classe}" android:data="{ESQUEMA}://{HOST}/{id_}" />\n'
            '    </shortcut>')
    return ('<?xml version="1.0" encoding="utf-8"?>\n'
            '<shortcuts xmlns:android="http://schemas.android.com/apk/res/android">\n'
            + "\n".join(itens) + "\n</shortcuts>\n")


META_ATALHOS = '<meta-data android:name="android.app.shortcuts" android:resource="@xml/atalhos" />'
META_DEEPLINK = '<meta-data android:name="flutter_deeplinking_enabled" android:value="true" />'
RECEBEDOR = (f'        <receiver android:name="{WIDGET}" android:exported="false" android:label="Tarefas">\n'
             '            <intent-filter>\n'
             '                <action android:name="android.appwidget.action.APPWIDGET_UPDATE" />\n'
             '            </intent-filter>\n'
             '            <meta-data android:name="android.appwidget.provider" android:resource="@xml/widget_tarefas_info" />\n'
             '        </receiver>\n')


FILTRO_LINK = ('<intent-filter>\n'
               '                <action android:name="android.intent.action.VIEW" />\n'
               '                <category android:name="android.intent.category.DEFAULT" />\n'
               '                <category android:name="android.intent.category.BROWSABLE" />\n'
               f'                <data android:scheme="{ESQUEMA}" android:host="{HOST}" />\n'
               '            </intent-filter>')


def manifesto(texto):
    """Atalhos nos apelidos com MAIN/LAUNCHER (ou na activity, se não houver apelidos), widget e deep linking."""
    def com_atalhos(bloco):
        if "android.intent.category.LAUNCHER" not in bloco or "android.app.shortcuts" in bloco:
            return bloco
        fim = bloco.rfind("</")
        return bloco[:fim] + "    " + META_ATALHOS + "\n        " + bloco[fim:]

    novo = re.sub(r"<activity-alias\b.*?</activity-alias>", lambda m: com_atalhos(m.group(0)), texto, flags=re.S)
    if novo == texto and "android.app.shortcuts" not in texto:  # sem apelidos: o MAIN/LAUNCHER está na activity
        novo = re.sub(r"<activity\b.*?</activity>", lambda m: com_atalhos(m.group(0)), texto, count=1, flags=re.S)
    if "flutter_deeplinking_enabled" not in novo:
        m = re.search(r"<activity\b[^>]*>", novo, re.S)
        novo = novo[:m.end()] + "\n            " + META_DEEPLINK + novo[m.end():]
    if f'android:scheme="{ESQUEMA}"' not in novo:  # sem isto o Android não abre o link do QR code do PC
        m = re.search(r"<activity\b[^>]*>", novo, re.S)
        novo = novo[:m.end()] + "\n            " + FILTRO_LINK + novo[m.end():]
    if WIDGET not in novo:
        fim = novo.rfind("</application>")
        novo = novo[:fim] + RECEBEDOR + "    " + novo[fim:]
    return novo


def main():
    args = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    args.add_argument("--project-root", required=True, help="pasta do projeto Flutter (build/flutter)")
    app_dir = os.path.join(args.parse_args().project_root, "android", "app")
    raiz = os.path.join(app_dir, "src", "main")
    _copiar_arvore(os.path.join(AQUI, "res"), os.path.join(raiz, "res"))
    _copiar_arvore(os.path.join(AQUI, "java"), os.path.join(raiz, "java"))
    caminho = os.path.join(raiz, "AndroidManifest.xml")
    texto = open(caminho, encoding="utf-8").read()
    app_id, classe = ids_do_projeto(app_dir, texto)
    os.makedirs(os.path.join(raiz, "res", "xml"), exist_ok=True)
    with open(os.path.join(raiz, "res", "xml", "atalhos.xml"), "w", encoding="utf-8") as f:
        f.write(xml_atalhos(app_id, classe))
    with open(caminho, "w", encoding="utf-8") as f:
        f.write(manifesto(texto))
    print(f"Atalhos ({', '.join(a[0] for a in ATALHOS)}) para {classe} em {app_id}; widget {WIDGET}")


if __name__ == "__main__":
    main()
