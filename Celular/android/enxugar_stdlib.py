"""Tira do APK partes da biblioteca padrão do Python que o app nunca usa (~1 MB a menos no APK).

O stdlib.zip do APK é montado pelo Gradle do plugin serious_python_android (tarefa splitStdlib), a partir do Python
para Android que ele baixa. Este script acrescenta nessa tarefa um filtro com a lista abaixo. Roda entre a primeira
e a segunda passada do `flet build` (quando o plugin já está no cache do Dart); pode rodar de novo sem problema.

Critério da lista: nada que o app, o Flet, o httpx/anyio, o Pillow ou o plugin de notificações importem; e os
módulos que ficam só se referem a estes de forma preguiçosa (o logging olha `sys.modules`, o `decimal` só cai no
_pydecimal sem o módulo em C, o concurrent.futures só carrega multiprocessing para processos). O workflow confere,
no APK pronto, que eles saíram e que o essencial (asyncio, encodings, json, ...) continua lá.

Uso: python android/enxugar_stdlib.py [pasta do pub-cache]
"""
import glob
import os
import sys

FORA = (
    "unittest", "_pyrepl", "pdb", "bdb", "pydoc", "pydoc_data", "doctest", "mailbox", "imaplib", "smtplib",
    "ftplib", "poplib", "xmlrpc", "multiprocessing", "pickletools", "venv", "ensurepip", "pyclbr", "trace",
    "timeit", "profile", "cProfile", "pstats", "_pydecimal", "dbm", "sqlite3", "zipapp", "tabnanny",
    "_osx_support", "idlelib", "tkinter", "turtle", "turtledemo",
)

MARCA = "// lista-de-tarefas: stdlib enxuta"
ORIGINAL = 'name.startsWith("stdlib/") -> zip?.add(name.removePrefix("stdlib/"), data)'
NOVO = ('name.startsWith("stdlib/") -> { val rel = name.removePrefix("stdlib/"); '
        'if (rel.substringBefore("/").removeSuffix(".pyc").removeSuffix(".py") !in stdlibFora) zip?.add(rel, data) }')


def aplicar(caminho):
    texto = open(caminho, encoding="utf-8").read()
    if MARCA in texto:
        return "já estava"
    if texto.count(ORIGINAL) != 1:
        return None
    lista = ", ".join(f'"{m}"' for m in FORA)
    declaracao = f"{MARCA}\nval stdlibFora: Set<String> = setOf({lista})\n\n"
    linhas = texto.splitlines(keepends=True)
    # antes do primeiro "val" do script (já depois de buildscript/apply): fica definida antes de qualquer uso
    i = next((n for n, linha in enumerate(linhas) if linha.startswith("val ")), None)
    if i is None:
        return None
    texto = "".join(linhas[:i]) + declaracao + "".join(linhas[i:])
    texto = texto.replace(ORIGINAL, NOVO)
    with open(caminho, "w", encoding="utf-8") as f:
        f.write(texto)
    return "aplicado"


def main(argv):
    pub = argv[1] if len(argv) > 1 else os.environ.get("PUB_CACHE") or os.path.expanduser("~/.pub-cache")
    arquivos = sorted(glob.glob(os.path.join(pub, "hosted", "*", "serious_python_android-*", "android",
                                             "build.gradle.kts")))
    if not arquivos:
        print("::warning::serious_python_android não encontrado no pub-cache: a stdlib vai inteira para o APK.")
        return 0
    for caminho in arquivos:
        resultado = aplicar(caminho)
        if resultado is None:
            print(f"::warning::O Gradle do serious_python_android mudou ({caminho}); a stdlib vai inteira.")
        else:
            print(f"Stdlib enxuta ({len(FORA)} módulos fora): {resultado} em {caminho}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
