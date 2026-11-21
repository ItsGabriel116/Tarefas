"""Tira do APK partes da biblioteca padrão do Python e do Pillow que o app nunca usa (~2,6 MB a menos no APK).

O stdlib.zip e as bibliotecas nativas do Python no APK são montados pelo Gradle do plugin serious_python_android
(tarefa splitStdlib), a partir do Python para Android que ele baixa. Este script acrescenta nessa tarefa um filtro
com as listas abaixo. Roda entre a primeira e a segunda passada do `flet build` (quando o plugin já está no cache
do Dart); pode rodar de novo sem problema: guarda o arquivo original ao lado (.original) e sempre parte dele.

Critério das listas: nada que o app, o Flet, o httpx/anyio, o Pillow ou o plugin de notificações importem; e os
módulos que ficam só se referem a estes de forma preguiçosa ou protegida (o logging olha `sys.modules`, o `decimal`
só cai no _pydecimal sem o módulo em C, o concurrent.futures só carrega multiprocessing para processos; zipfile,
shutil e tarfile tratam a falta do zstd; um codec asiático ausente vira "codificação desconhecida"). O workflow
confere, no APK pronto, que eles saíram e que o essencial (asyncio, encodings, json, ...) continua lá.

Uso: python android/enxugar_stdlib.py [pasta do pub-cache]
"""
import glob
import os
import re
import shutil
import sys

FORA = (  # módulos em Python (dentro do stdlib.zip)
    "unittest", "_pyrepl", "pdb", "bdb", "pydoc", "pydoc_data", "doctest", "mailbox", "imaplib", "smtplib",
    "ftplib", "poplib", "xmlrpc", "multiprocessing", "pickletools", "venv", "ensurepip", "pyclbr", "trace",
    "timeit", "profile", "cProfile", "pstats", "_pydecimal", "dbm", "sqlite3", "zipapp", "tabnanny",
    "_osx_support", "idlelib", "tkinter", "turtle", "turtledemo",
)
FORA_NATIVOS = (  # módulos em C (bibliotecas .so): codecs chinês/japonês/coreano, compressor zstd e SQLite
    "_codecs_jp", "_codecs_hk", "_codecs_cn", "_codecs_kr", "_codecs_tw", "_codecs_iso2022", "_multibytecodec",
    "_zstd", "_sqlite3",
)
BIBLIOTECAS_FORA = ("libsqlite3_python.so",)  # bibliotecas do Python para Android que só o _sqlite3 usa
# Das bibliotecas instaladas (site-packages): o desenho de texto do Pillow (ImageFont) e a biblioteca de fontes dele.
# O app só abre e reduz fotos; sem o _imagingft o ImageFont do Pillow apenas acusa erro se alguém o usar.
PACOTES_NATIVOS_FORA = ("PIL/_imagingft",)
DEPENDENCIAS_FORA = ("libfreetype*.so",)

MARCA = "// lista-de-tarefas: stdlib enxuta"
ORIGINAL = 'name.startsWith("stdlib/") -> zip?.add(name.removePrefix("stdlib/"), data)'
NOVO = ('name.startsWith("stdlib/") -> { val rel = name.removePrefix("stdlib/"); '
        'if (rel.substringBefore("/").removeSuffix(".pyc").removeSuffix(".py") !in stdlibFora) zip?.add(rel, data) }')
# primeiro ramo do "when" dos módulos nativos: os da lista não vão nem para o jniLibs nem para o stdlib.zip
NATIVO = re.compile(r"(val rel = name\.removePrefix\(\"modules/\"\)[^\n]*\n\s*when \{\s*\n)([ \t]*)(isExtModule\(rel\) -> \{)")
NATIVO_NOVO = r'\1\2rel.substringBefore(".") in stdlibForaNativos -> {}\n\2\3'
# o mesmo nas bibliotecas instaladas (tarefa splitSitePackages)
SITE = re.compile(r"(val zip = if \(isAllowlisted\(rel\)\) extractZip else siteZip\s*\n\s*when \{\s*\n)([ \t]*)(isExtModule\(rel\) -> \{)")
SITE_NOVO = r'\1\2rel.substringBefore(".cpython") in pacotesForaNativos -> {}\n\2\3'
FIM_STDLIB = "bundleFile.delete()                                     // fake-zip must not ship"
FIM_STDLIB_NOVO = "bibliotecasFora.forEach { File(jniDir, it).delete() }\n            " + FIM_STDLIB
OPT = 'from(fileTree("$siteSrcDir/$abi/opt") { include("**/*.so") })'
OPT_NOVO = 'from(fileTree("$siteSrcDir/$abi/opt") { include("**/*.so"); dependenciasFora.forEach { exclude("**/$it") } })'


def _desfazer_versao_antiga(texto):
    """Arquivo enxugado por uma versão anterior deste script (sem o .original guardado): volta ao original."""
    texto = texto.replace(NOVO, ORIGINAL)
    texto = re.sub(r"[ \t]*rel\.substringBefore\(\"\.\"\) in stdlibForaNativos -> \{\}\n", "", texto)
    return re.sub(re.escape(MARCA) + r"[^\n]*\n(val stdlibFora[^\n]*\n)+\n?", "", texto)


def enxugar(texto):
    """O texto do build.gradle.kts original com os filtros; None se o arquivo não tem a forma esperada."""
    if (texto.count(ORIGINAL) != 1 or len(NATIVO.findall(texto)) != 1 or len(SITE.findall(texto)) != 1
            or texto.count(FIM_STDLIB) != 1 or texto.count(OPT) != 1):
        return None
    lista = ", ".join(f'"{m}"' for m in FORA)
    nativos = ", ".join(f'"{m}"' for m in FORA_NATIVOS)
    conjunto = lambda itens: ", ".join(f'"{m}"' for m in itens)  # noqa: E731
    declaracao = (f"{MARCA}\nval stdlibFora: Set<String> = setOf({lista})\n"
                  f"val stdlibForaNativos: Set<String> = setOf({nativos})\n"
                  f"val bibliotecasFora: Set<String> = setOf({conjunto(BIBLIOTECAS_FORA)})\n"
                  f"val pacotesForaNativos: Set<String> = setOf({conjunto(PACOTES_NATIVOS_FORA)})\n"
                  f"val dependenciasFora: Set<String> = setOf({conjunto(DEPENDENCIAS_FORA)})\n\n")
    linhas = texto.splitlines(keepends=True)
    # antes do primeiro "val" do script (já depois de buildscript/apply): fica definida antes de qualquer uso
    i = next((n for n, linha in enumerate(linhas) if linha.startswith("val ")), None)
    if i is None:
        return None
    texto = "".join(linhas[:i]) + declaracao + "".join(linhas[i:])
    texto = texto.replace(ORIGINAL, NOVO)
    texto = NATIVO.sub(NATIVO_NOVO, texto, count=1)
    texto = SITE.sub(SITE_NOVO, texto, count=1)
    return texto.replace(FIM_STDLIB, FIM_STDLIB_NOVO).replace(OPT, OPT_NOVO)


def aplicar(caminho):
    original = caminho + ".original"
    if os.path.exists(original):
        texto = open(original, encoding="utf-8").read()
    else:
        texto = open(caminho, encoding="utf-8").read()
        if MARCA in texto:
            texto = _desfazer_versao_antiga(texto)
        if MARCA in texto:
            return None
        with open(original, "w", encoding="utf-8") as f:
            f.write(texto)
    novo = enxugar(texto)
    if novo is None:
        shutil.copyfile(original, caminho)  # forma inesperada: o plugin fica como veio
        return None
    with open(caminho, "w", encoding="utf-8") as f:
        f.write(novo)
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
            print(f"Stdlib enxuta ({len(FORA)} módulos, {len(FORA_NATIVOS)} nativos e {len(PACOTES_NATIVOS_FORA)} do Pillow"
                  f" fora): {resultado} em {caminho}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
