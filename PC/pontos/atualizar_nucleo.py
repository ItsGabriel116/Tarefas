"""Conferência e atualização do NUCLEO.sha256: a lista dos arquivos que são IDÊNTICOS no programa do PC e no app do
celular (regras, dados, sincronização). Quem muda um deles precisa levar a mesma cópia para o outro projeto.

  python atualizar_nucleo.py          -> recalcula o NUCLEO.sha256 desta pasta (depois de mudar um arquivo do núcleo)
  python atualizar_nucleo.py --conferir  -> só confere (sai com erro se algum arquivo mudou)
  python atualizar_nucleo.py --comparar PASTA  -> compara com o OUTRO projeto (PASTA = "pontos" ou "Celular" de lá);
                                                  sai com erro se algum arquivo do núcleo for diferente

No PC rode dentro de "pontos"; no celular rode dentro de "Celular" (ele usa a pasta "src").
"""
import hashlib
import os
import sys

NUCLEO = (
    "regras.py", "dados.py", "dados_migracao.py", "dados_nucleo.py", "dados_tarefas.py", "dados_recompensas.py",
    "dados_configuracao.py", "dados_estatisticas.py", "dados_imagens.py", "dados_backup.py", "backups.py",
    "sync.py", "sync_incremental.py", "sync_assinatura.py", "pacote.py",
)
ARQUIVO_HASH = "NUCLEO.sha256"


def pasta_do_nucleo(base=None):
    base = base or os.path.dirname(os.path.abspath(__file__))
    src = os.path.join(base, "src")
    return src if os.path.isdir(src) else base


def sha(caminho):
    """Hash do conteúdo sem diferença de fim de linha (o Windows/Git pode trocar \\n por \\r\\n)."""
    with open(caminho, "rb") as f:
        return hashlib.sha256(f.read().replace(b"\r\n", b"\n")).hexdigest()


def calcular(pasta):
    return {nome: sha(os.path.join(pasta, nome)) for nome in NUCLEO if os.path.exists(os.path.join(pasta, nome))}


def texto(hashes):
    cab = ("# Arquivos IDÊNTICOS no PC e no celular (gerado por atualizar_nucleo.py; não edite à mão).\n"
           "# Mudou um deles? Rode atualizar_nucleo.py e copie o arquivo para o outro projeto.\n")
    return cab + "".join(f"{h}  {n}\n" for n, h in sorted(hashes.items()))


def ler(pasta):
    caminho = os.path.join(pasta, ARQUIVO_HASH)
    saida = {}
    if os.path.exists(caminho):
        with open(caminho, encoding="utf-8") as f:
            for linha in f:
                if linha.strip() and not linha.startswith("#"):
                    h, n = linha.split()
                    saida[n] = h
    return saida


def main(argv):
    pasta = pasta_do_nucleo()
    atuais = calcular(pasta)
    if "--comparar" in argv:
        i = argv.index("--comparar")
        if i + 1 >= len(argv):
            print("Use: python atualizar_nucleo.py --comparar PASTA_DO_OUTRO_PROJETO")
            return 2
        outra = calcular(pasta_do_nucleo(os.path.abspath(argv[i + 1])))
        diferentes = [n for n in NUCLEO if atuais.get(n) != outra.get(n)]
        for n in diferentes:
            print("diferente entre o PC e o celular:", n)
        if not diferentes:
            print("Núcleo idêntico nos dois projetos.")
        return 1 if diferentes else 0
    if "--conferir" in argv:
        esperados = ler(pasta)
        if atuais != esperados:
            for n in sorted(set(atuais) | set(esperados)):
                if atuais.get(n) != esperados.get(n):
                    print("diferente:", n)
            return 1
        print("Núcleo em dia.")
        return 0
    with open(os.path.join(pasta, ARQUIVO_HASH), "w", encoding="utf-8", newline="\n") as f:
        f.write(texto(atuais))
    print(f"{ARQUIVO_HASH} atualizado: {len(atuais)} arquivos em {pasta}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
