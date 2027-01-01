"""Sobe a versão do app do celular em todos os lugares de uma vez (version do pyproject.toml, VERSAO_APP do
tela_base.py e a seção nova do HISTORICO.md). Antes, esquecer um deles fazia o app dizer que estava numa versão antiga.

  python subir_versao.py          -> mostra a versão atual e se os arquivos concordam
  python subir_versao.py 1.0.2    -> sobe para 1.0.2 (recusa versão igual ou menor, a não ser com --forcar)

Rode dentro da pasta "Celular". Depois, troque o "(descreva...)" da seção nova do HISTORICO.md pelas novidades."""
import os
import re
import sys

RAIZ = os.path.dirname(os.path.abspath(__file__))
FORMATO = re.compile(r"^\d+\.\d+\.\d+$")
ARQUIVOS = {"pyproject": ("pyproject.toml",), "tela_base": ("src", "tela_base.py"), "leia_me": ("HISTORICO.md",)}


def _caminho(raiz, chave):
    return os.path.join(raiz, *ARQUIVOS[chave])


def _ler(raiz, chave):
    with open(_caminho(raiz, chave), encoding="utf-8") as f:
        return f.read()


def _gravar(raiz, chave, texto):
    with open(_caminho(raiz, chave), "w", encoding="utf-8", newline="\n") as f:
        f.write(texto)


def _tupla(versao):
    return tuple(int(p) for p in versao.split("."))


def situacao(raiz=RAIZ):
    """Versão encontrada em cada lugar (None se o lugar não tiver)."""
    achou = lambda padrao, chave: (lambda m: m and m.group(1))(re.search(padrao, _ler(raiz, chave), re.M))
    return {"pyproject.toml": achou(r'^version = "([^"]+)"', "pyproject"),
            "tela_base.py (VERSAO_APP)": achou(r'^VERSAO_APP = "([^"]+)"', "tela_base"),
            "primeira seção do HISTORICO.md": achou(r"^## (\d+\.\d+\.\d+)", "leia_me")}


def proxima(versao):
    """A versão seguinte pela regra do projeto (LEIA-ME): o último número vai de 0 a 9; depois do 9 volta a 0 e sobe
    o anterior (1.0.9 -> 1.1.0; 1.9.9 -> 2.0.0). Não existe 1.0.10."""
    a, b, c = (int(p) for p in versao.split("."))
    if c < 9:
        return f"{a}.{b}.{c + 1}"
    return f"{a}.{b + 1}.0" if b < 9 else f"{a + 1}.0.0"


def subir(nova, raiz=RAIZ, forcar=False):
    if not FORMATO.match(nova):
        raise ValueError(f"versão inválida: {nova!r} (use o formato 1.0.2)")
    atual = situacao(raiz)["pyproject.toml"]
    if any(int(parte) > 9 for parte in nova.split(".")[1:]):
        # regra do projeto: nenhum dos dois últimos números passa de 9 (vale mesmo com --forcar)
        raise ValueError(f"{nova} quebra a regra de numeração: depois de {atual} vem {proxima(atual)}")
    if _tupla(nova) <= _tupla(atual) and not forcar:
        raise ValueError(f"{nova} não é maior que a versão atual ({atual}); use --forcar se for de propósito")
    _gravar(raiz, "pyproject", re.sub(r'^(version = )"[^"]+"', rf'\1"{nova}"', _ler(raiz, "pyproject"), count=1, flags=re.M))
    _gravar(raiz, "tela_base", re.sub(r'^(VERSAO_APP = )"[^"]+"', rf'\1"{nova}"', _ler(raiz, "tela_base"), count=1, flags=re.M))
    leia = _ler(raiz, "leia_me")
    if not re.search(rf"^## {re.escape(nova)}\b", leia, re.M):
        secao = f"## {nova}\n\n- (descreva aqui as novidades)\n\n"
        leia = re.sub(r"^## \d", lambda m: secao + m.group(0), leia, count=1, flags=re.M)
        _gravar(raiz, "leia_me", leia)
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
    print(f"Versão {antes} -> {args[0]} (pyproject.toml, VERSAO_APP e HISTORICO.md).")
    print('Falta trocar o "(descreva...)" da seção nova do HISTORICO.md e rodar os testes.')
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
