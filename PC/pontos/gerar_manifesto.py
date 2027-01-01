"""Gera o MANIFESTO.txt: a lista dos arquivos do programa que fazem parte deste pacote.

Para que serve: o atualizar.ps1 compara o manifesto da versão instalada com o da nova versão e apaga os
arquivos que saíram do programa (por exemplo, um módulo renomeado), sem nunca tocar em dados, imagens,
logs, backups ou na pasta dist. Também confere se o ZIP chegou completo.

Junto vem o MANIFESTO.sha256 (uma linha "hash  caminho" por arquivo, no formato do sha256sum): o atualizador
confere o SHA-256 de cada arquivo extraído e recusa o ZIP se algum não bater (ZIP corrompido ou alterado).
Qualquer mudança num arquivo do programa exige rodar este script de novo (o teste de manutenção avisa).

Só entram arquivos de programa (por extensão) na pasta principal e nas pastas "testes" e "fontes".
Uso (na pasta do projeto):  python gerar_manifesto.py
"""
import hashlib
import os
import sys

RAIZ = os.path.dirname(os.path.abspath(__file__))
EXTENSOES_RAIZ = (".py", ".bat", ".ps1", ".md", ".txt", ".ico")
PASTAS_DO_PROGRAMA = ("testes", "fontes")
NAO_SAO_DO_PROGRAMA = {"log.txt", "MANIFESTO.txt"}  # na pasta principal, mas gerados/guardados à parte
CABECALHO_HASH = (
    "# SHA-256 dos arquivos do pacote (gerado por gerar_manifesto.py; não edite à mão).",
    "# O atualizar.ps1 confere cada linha e recusa o ZIP se algum arquivo não bater.",
)
CABECALHO = (
    "# Arquivos do programa neste pacote (gerado por gerar_manifesto.py; não edite à mão).",
    "# O atualizar.ps1 usa esta lista para remover arquivos que saíram do programa.",
)


def listar(raiz=RAIZ):
    """Caminhos relativos (com /) dos arquivos do programa, em ordem alfabética."""
    achados = []
    for nome in os.listdir(raiz):
        caminho = os.path.join(raiz, nome)
        if (os.path.isfile(caminho) and nome not in NAO_SAO_DO_PROGRAMA
                and nome.lower().endswith(EXTENSOES_RAIZ)):
            achados.append(nome)
    for pasta in PASTAS_DO_PROGRAMA:
        base = os.path.join(raiz, pasta)
        for atual, subpastas, arquivos in os.walk(base):
            subpastas[:] = [d for d in subpastas if d != "__pycache__"]
            for nome in arquivos:
                if nome.endswith((".pyc", ".tmp")):
                    continue
                rel = os.path.relpath(os.path.join(atual, nome), raiz)
                achados.append(rel.replace(os.sep, "/"))
    return sorted(set(achados), key=str.lower)


def conteudo(raiz=RAIZ):
    return "\n".join(CABECALHO + tuple(listar(raiz))) + "\n"


def sha256_do_arquivo(caminho):
    h = hashlib.sha256()
    with open(caminho, "rb") as f:
        for bloco in iter(lambda: f.read(1 << 20), b""):
            h.update(bloco)
    return h.hexdigest()


def conteudo_hashes(raiz=RAIZ):
    """Texto do MANIFESTO.sha256: o hash de cada arquivo do manifesto e do próprio MANIFESTO.txt."""
    rels = listar(raiz) + ["MANIFESTO.txt"]
    linhas = [f"{sha256_do_arquivo(os.path.join(raiz, *rel.split('/')))}  {rel}" for rel in rels]
    return "\n".join(CABECALHO_HASH + tuple(linhas)) + "\n"


def verificar_hashes(raiz=RAIZ, texto=None):
    """Confere os arquivos contra o MANIFESTO.sha256 (a mesma regra do atualizar.ps1). Devolve a lista de
    problemas em texto; vazia quando tudo confere."""
    if texto is None:
        with open(os.path.join(raiz, "MANIFESTO.sha256"), encoding="utf-8") as f:
            texto = f.read()
    problemas, conferidos = [], 0
    for linha in texto.splitlines():
        linha = linha.strip()
        if not linha or linha.startswith("#"):
            continue
        hash_, _, rel = linha.partition("  ")
        caminho = os.path.join(raiz, *rel.strip().split("/"))
        if len(hash_) != 64 or not rel.strip():
            problemas.append(f"linha ilegível: {linha}")
        elif not os.path.isfile(caminho):
            problemas.append(f"falta {rel}")
        elif sha256_do_arquivo(caminho) != hash_.lower():
            problemas.append(f"não confere: {rel}")
        conferidos += 1
    if not conferidos:
        problemas.append("MANIFESTO.sha256 vazio")
    return problemas


def main():
    destino = os.path.join(RAIZ, "MANIFESTO.txt")
    texto = conteudo()
    with open(destino, "w", encoding="utf-8", newline="\n") as f:
        f.write(texto)
    print(f"MANIFESTO.txt atualizado: {len(texto.splitlines()) - len(CABECALHO)} arquivos.")
    with open(os.path.join(RAIZ, "MANIFESTO.sha256"), "w", encoding="utf-8", newline="\n") as f:
        f.write(conteudo_hashes())
    print("MANIFESTO.sha256 atualizado.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
