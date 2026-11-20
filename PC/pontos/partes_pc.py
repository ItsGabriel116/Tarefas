"""Atualização do PC em partes: em vez do zip inteiro (~20 MB), baixar só as partes que mudaram.

Na publicação (CI), a pasta do executável é dividida em poucas partes (o programa, o Python, as imagens, o Tk...).
Cada parte vira um zip próprio no Release, e um manifesto (lista-de-tarefas-pc-vX.Y.Z-arquivos.json) diz o SHA-256
de cada arquivo e em que parte ele está. Na atualização, o programa confere os arquivos que já tem; normalmente só a
parte "programa" (o .exe e a biblioteca base do Python, ~6 MB, em vez de ~17 MB) muda de uma versão para outra.
Se algo der errado, baixa o zip inteiro, como antes.

Uso no CI:  python partes_pc.py "saida/Lista de tarefas" <pasta de saída> <versão>
"""
import hashlib
import json
import os
import sys
import zipfile

FORMATO = 1
NOME_MANIFESTO = "arquivos.json"  # dentro da pasta instalada (o que esta versão tem)


def nome_ativo_manifesto(versao):
    return f"lista-de-tarefas-pc-v{versao}-arquivos.json"


def nome_ativo_parte(versao, parte):
    return f"lista-de-tarefas-pc-v{versao}-parte-{parte}.zip"


def parte_do_arquivo(rel):
    """Em que parte fica o arquivo (caminho relativo com "/"). O que muda a cada versão (o .exe, com o código do
    programa) fica sozinho em "programa"; o resto só muda quando muda uma biblioteca."""
    rel = rel.replace("\\", "/")
    partes = rel.split("/")
    if len(partes) == 1 or partes[0] != "_internal":
        return "programa"
    if len(partes) == 2:
        nome = partes[1].lower()
        if nome.startswith(("tcl", "tk")):
            return "tk"
        if nome == "base_library.zip":  # o PyInstaller monta de novo a cada compilação (datas novas lá dentro)
            return "programa"
        if nome.endswith((".dll", ".pyd")):
            return "python"
        return "programa"
    pasta = partes[1].lower()
    if pasta in ("fontes",):
        return "programa"
    if pasta == "pil" or pasta.startswith("pillow"):
        return "imagens"
    if pasta.startswith(("_tcl_data", "_tk_data", "tcl", "tk")):
        return "tk"
    if pasta.startswith("customtkinter"):
        return "customtkinter"
    return "outros"


def sha256_do_arquivo(caminho):
    soma = hashlib.sha256()
    with open(caminho, "rb") as f:
        for bloco in iter(lambda: f.read(1024 * 1024), b""):
            soma.update(bloco)
    return soma.hexdigest()


def listar(pasta):
    """{caminho relativo com "/": [sha256, tamanho]} de todos os arquivos da pasta (menos o manifesto)."""
    saida = {}
    for raiz, _, nomes in os.walk(pasta):
        for nome in nomes:
            caminho = os.path.join(raiz, nome)
            rel = os.path.relpath(caminho, pasta).replace(os.sep, "/")
            if rel == NOME_MANIFESTO:
                continue
            saida[rel] = [sha256_do_arquivo(caminho), os.path.getsize(caminho)]
    return dict(sorted(saida.items()))


def gerar(pasta, destino, versao):
    """Grava o manifesto dentro da pasta instalada e, em `destino`, um zip por parte e o manifesto do Release.
    Retorna o manifesto."""
    arquivos = listar(pasta)
    por_parte = {}
    for rel in arquivos:
        por_parte.setdefault(parte_do_arquivo(rel), []).append(rel)
    os.makedirs(destino, exist_ok=True)
    partes = {}
    for parte, rels in sorted(por_parte.items()):
        nome = nome_ativo_parte(versao, parte)
        caminho = os.path.join(destino, nome)
        with zipfile.ZipFile(caminho, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
            for rel in rels:
                z.write(os.path.join(pasta, *rel.split("/")), rel)
        partes[parte] = {"ativo": nome, "sha256": sha256_do_arquivo(caminho), "tamanho": os.path.getsize(caminho)}
    manifesto = {"formato": FORMATO, "versao": versao,
                 "arquivos": {rel: {"sha256": s, "tamanho": t, "parte": parte_do_arquivo(rel)}
                              for rel, (s, t) in arquivos.items()},
                 "partes": partes}
    texto = json.dumps(manifesto, ensure_ascii=False, indent=1, sort_keys=True)
    with open(os.path.join(pasta, NOME_MANIFESTO), "w", encoding="utf-8") as f:
        f.write(texto)
    with open(os.path.join(destino, nome_ativo_manifesto(versao)), "w", encoding="utf-8") as f:
        f.write(texto)
    return manifesto


def manifesto_valido(m):
    try:
        return (m.get("formato") == FORMATO and isinstance(m.get("arquivos"), dict) and isinstance(m.get("partes"), dict)
                and all(isinstance(v, dict) and v.get("parte") in m["partes"] for v in m["arquivos"].values())
                and all(isinstance(p.get("ativo"), str) and len(str(p.get("sha256") or "")) == 64
                        for p in m["partes"].values()))
    except AttributeError:
        return False


def partes_necessarias(pasta, manifesto):
    """As partes que precisam ser baixadas: as que têm algum arquivo que falta ou difere na pasta instalada.
    Confere o conteúdo de verdade (SHA-256 de cada arquivo), não só o manifesto local."""
    faltam = set()
    for rel, info in manifesto["arquivos"].items():
        if info["parte"] in faltam:
            continue
        caminho = os.path.join(pasta, *rel.split("/"))
        try:
            igual = (os.path.getsize(caminho) == info["tamanho"] and sha256_do_arquivo(caminho) == info["sha256"])
        except OSError:
            igual = False
        if not igual:
            faltam.add(info["parte"])
    return sorted(faltam)


if __name__ == "__main__":
    if len(sys.argv) != 4:
        print(__doc__)
        sys.exit(2)
    m = gerar(sys.argv[1], sys.argv[2], sys.argv[3])
    for parte, info in m["partes"].items():
        print(f"{parte:15s} {info['tamanho'] / 1048576:6.2f} MB  {info['ativo']}")
