"""O núcleo (regras, dados, sincronização) é o mesmo no programa do PC e no app do celular. No repositório ele
existe UMA vez só, em PC/pontos; a pasta Celular recebe uma cópia na hora de testar ou de gerar o APK:

  python PC/pontos/atualizar_nucleo.py --levar Celular   (na raiz do repositório)

Junto com o núcleo vão os testes que valem para os dois projetos (TESTES_COMPARTILHADOS) e este próprio script.
Depois da primeira vez, dentro de "Celular" também funciona: python atualizar_nucleo.py --copiar

O NUCLEO.sha256 lista esses arquivos e serve para conferir uma cópia que saiu do repositório (o zip do PC):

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

# Testes iguais nos dois projetos (testam o núcleo): também existem só em PC/pontos/testes.
TESTES_COMPARTILHADOS = (
    "test_assinatura.py", "test_backup.py", "test_dados.py", "test_nucleo.py", "test_pendencia.py",
    "test_regras_tarefas.py", "test_resgatar_todas.py", "test_resgate.py", "test_tempo.py",
)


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


def levar(origem, destino):
    """Copia de `origem` (PC/pontos) para `destino` (Celular): o núcleo e o NUCLEO.sha256 para destino/src, os testes
    compartilhados para destino/testes e este script para destino. Retorna 0 se deu certo."""
    import shutil
    pasta_origem, pasta_destino = pasta_do_nucleo(origem), os.path.join(destino, "src")
    if os.path.abspath(origem) == os.path.abspath(destino) or not os.path.isdir(pasta_destino):
        print(f"Destino inválido: {destino} (esperava a pasta Celular, com a subpasta src).")
        return 2
    copias = [(os.path.join(pasta_origem, n), os.path.join(pasta_destino, n)) for n in NUCLEO + (ARQUIVO_HASH,)]
    copias += [(os.path.join(origem, "testes", n), os.path.join(destino, "testes", n)) for n in TESTES_COMPARTILHADOS]
    copias.append((os.path.join(origem, "atualizar_nucleo.py"), os.path.join(destino, "atualizar_nucleo.py")))
    faltando = [a for a, _ in copias if not os.path.exists(a)]
    if faltando:
        print("Não encontrei em " + origem + ": " + ", ".join(os.path.basename(a) for a in faltando))
        return 1
    for de, para in copias:
        if os.path.abspath(de) != os.path.abspath(para):
            shutil.copyfile(de, para)
    print(f"Levado de {origem} para {destino}: {len(NUCLEO)} arquivos do núcleo e "
          f"{len(TESTES_COMPARTILHADOS)} testes compartilhados.")
    return 0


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
    if "--levar" in argv or "--copiar" in argv:
        # --levar DESTINO (a partir de PC/pontos) ou --copiar [ORIGEM] (a partir da cópia que fica em Celular)
        base = os.path.dirname(os.path.abspath(__file__))
        if "--levar" in argv:
            i = argv.index("--levar")
            if i + 1 >= len(argv):
                print("Use: python PC/pontos/atualizar_nucleo.py --levar Celular")
                return 2
            origem, destino = base, os.path.abspath(argv[i + 1])
        else:
            i = argv.index("--copiar")
            origem = os.path.abspath(argv[i + 1] if i + 1 < len(argv) else os.path.join(base, "..", "PC", "pontos"))
            destino = base
        return levar(origem, destino)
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
