"""Sobe a versão do programa do PC em todos os lugares de uma vez (versao.py, título do LEIA-ME.md e o começo da
seção de novidades) e refaz o manifesto. Antes, esquecer um desses lugares só aparecia como teste vermelho.

  python subir_versao.py          -> mostra a versão atual e se os arquivos concordam
  python subir_versao.py 1.2.6    -> sobe para 1.2.6 (recusa versão igual ou menor, a não ser com --forcar)

Depois de rodar, troque o "(descreva...)" da seção nova do HISTORICO.md pelas novidades e rode os testes."""
import os
import re
import subprocess
import sys

RAIZ = os.path.dirname(os.path.abspath(__file__))
FORMATO = re.compile(r"^\d+\.\d+\.\d+$")


def _ler(raiz, nome):
    with open(os.path.join(raiz, nome), encoding="utf-8") as f:
        return f.read()


def _gravar(raiz, nome, texto):
    with open(os.path.join(raiz, nome), "w", encoding="utf-8", newline="\n") as f:
        f.write(texto)


def _tupla(versao):
    return tuple(int(p) for p in versao.split("."))


def versao_atual(raiz=RAIZ):
    return re.search(r'^VERSAO_PC\s*=\s*"([^"]+)"', _ler(raiz, "versao.py"), re.M).group(1)


def situacao(raiz=RAIZ):
    """Versões encontradas em cada lugar (None quando o lugar não tem versão)."""
    titulo = re.search(r"^# .*PC (\d+\.\d+\.\d+)", _ler(raiz, "LEIA-ME.md"), re.M)
    secao = re.search(r"^## PC (\d+\.\d+\.\d+)", _ler(raiz, "HISTORICO.md"), re.M)
    return {"versao.py": versao_atual(raiz), "título do LEIA-ME.md": titulo and titulo.group(1),
            "primeira seção do HISTORICO.md": secao and secao.group(1)}


def proxima(versao):
    """A versão seguinte pela regra do projeto (LEIA-ME): o último número vai de 0 a 9; depois do 9 volta a 0 e sobe
    o anterior (1.3.9 -> 1.4.0; 1.9.9 -> 2.0.0). Não existe 1.3.10."""
    a, b, c = (int(p) for p in versao.split("."))
    if c < 9:
        return f"{a}.{b}.{c + 1}"
    return f"{a}.{b + 1}.0" if b < 9 else f"{a + 1}.0.0"


def subir(nova, raiz=RAIZ, forcar=False):
    if not FORMATO.match(nova):
        raise ValueError(f"versão inválida: {nova!r} (use o formato 1.2.6)")
    atual = versao_atual(raiz)
    if any(int(parte) > 9 for parte in nova.split(".")[1:]):
        # regra do projeto: nenhum dos dois últimos números passa de 9 (vale mesmo com --forcar)
        raise ValueError(f"{nova} quebra a regra de numeração: depois de {atual} vem {proxima(atual)}")
    if _tupla(nova) <= _tupla(atual) and not forcar:
        raise ValueError(f"{nova} não é maior que a versão atual ({atual}); use --forcar se for de propósito")
    _gravar(raiz, "versao.py", re.sub(r'^(VERSAO_PC\s*=\s*)"[^"]+"', rf'\1"{nova}"', _ler(raiz, "versao.py"), count=1, flags=re.M))
    leia = re.sub(r"^(# .*PC )\d+\.\d+\.\d+", rf"\g<1>{nova}", _ler(raiz, "LEIA-ME.md"), count=1, flags=re.M)
    _gravar(raiz, "LEIA-ME.md", leia)
    historico = _ler(raiz, "HISTORICO.md")  # as novidades de cada versão ficam no HISTORICO.md
    if not re.search(rf"^## PC {re.escape(nova)}\b", historico, re.M):
        secao = f"## PC {nova} — (descreva as novidades)\n\n- (descreva aqui)\n\n"
        _gravar(raiz, "HISTORICO.md", re.sub(r"^## PC ", lambda m: secao + m.group(0), historico, count=1, flags=re.M))
    return atual


def main(argv):
    args = [a for a in argv if not a.startswith("--")]
    if not args:
        for lugar, v in situacao().items():
            print(f"{lugar}: {v}")
        return 0 if len(set(situacao().values())) == 1 else 1
    try:
        antes = subir(args[0], forcar="--forcar" in argv)
    except ValueError as erro:
        print(erro)
        return 2
    print(f"Versão {antes} -> {args[0]} (versao.py, título do LEIA-ME.md e HISTORICO.md).")
    subprocess.run([sys.executable, os.path.join(RAIZ, "gerar_manifesto.py")], check=False)
    print('Falta trocar o "(descreva...)" da seção nova do HISTORICO.md e rodar os testes.')
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
