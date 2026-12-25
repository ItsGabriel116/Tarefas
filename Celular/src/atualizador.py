"""Atualização do app pelo próprio celular (só do celular).

Consulta o último Release do repositório (público, sem login), compara com
a versão instalada e, havendo uma mais nova, pega o link temporário do APK. O link é aberto no navegador do
celular, que baixa o arquivo e mostra a tela de instalar. O APK é assinado com a mesma chave, então o Android
instala por cima e os dados continuam.
"""
import json
import os
import re
import urllib.error
import urllib.request

API = "https://api.github.com"
REPO = "ItsGabriel116/Tarefas"  # público: não precisa de token
ARQUIVO_CONFIG = "atualizacao_config.json"


class ErroAtualizacao(Exception):
    pass


def carregar_config(caminho):
    """Lê a configuração e apaga o token e o repositório guardados por versões antigas (o repositório é público)."""
    try:
        with open(caminho, "r", encoding="utf-8") as f:
            cfg = json.load(f)
        if not isinstance(cfg, dict):
            return {}
    except (OSError, ValueError):
        return {}
    if "token" in cfg or "repo" in cfg:
        cfg.pop("token", None)
        cfg.pop("repo", None)
        try:
            salvar_config(caminho, cfg)
        except OSError:
            pass  # tenta de novo na próxima abertura
    return cfg


def salvar_config(caminho, cfg):
    tmp = caminho + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(cfg, f, ensure_ascii=False)
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, caminho)


def numeros_da_versao(texto):
    """'v0.9.2' -> (0, 9, 2). Texto sem formato de versão -> None."""
    m = re.fullmatch(r"v?(\d+)\.(\d+)\.(\d+)", str(texto or "").strip())
    return tuple(int(x) for x in m.groups()) if m else None


def versao_maior(nova, atual):
    a, b = numeros_da_versao(nova), numeros_da_versao(atual)
    return bool(a and b and a > b)


def _cabecalhos(aceita):
    return {"Accept": aceita, "X-GitHub-Api-Version": "2022-11-28", "User-Agent": "lista-de-tarefas"}


def _erro_http(erro):
    if erro.code in (403, 429):
        return ErroAtualizacao("o GitHub limitou as consultas desta rede; tente de novo daqui a uma hora")
    if erro.code == 404:
        return ErroAtualizacao("repositório ou Release não encontrado")
    return ErroAtualizacao(f"o GitHub respondeu com erro {erro.code}")


def buscar_ultima(api=API, tempo=15):
    """Devolve {'versao', 'asset_id', 'nome', 'tamanho'} do último Release que tem um APK."""
    req = urllib.request.Request(f"{api}/repos/{REPO}/releases/latest", headers=_cabecalhos("application/vnd.github+json"))
    try:
        with urllib.request.urlopen(req, timeout=tempo) as resp:
            rel = json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as erro:
        try:
            raise _erro_http(erro)
        finally:
            erro.close()  # a resposta de erro também segura a conexão aberta
    except (urllib.error.URLError, OSError, ValueError) as erro:
        raise ErroAtualizacao(f"sem conexão com o GitHub ({getattr(erro, 'reason', erro)})")
    versao = str(rel.get("tag_name") or "").lstrip("v")
    for ativo in rel.get("assets") or []:
        if str(ativo.get("name", "")).lower().endswith(".apk"):
            return {"versao": versao, "asset_id": ativo["id"], "nome": ativo["name"], "tamanho": ativo.get("size", 0)}
    raise ErroAtualizacao(f"o Release {versao or '?'} não tem um arquivo APK")


class _NaoSeguir(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def link_do_apk(asset_id, api=API, tempo=15):
    """Pede o APK ao GitHub sem seguir o redirecionamento: o endereço para onde ele manda é um link temporário que
    o navegador do celular consegue baixar."""
    req = urllib.request.Request(f"{api}/repos/{REPO}/releases/assets/{asset_id}",
                                 headers=_cabecalhos("application/octet-stream"))
    try:
        with urllib.request.build_opener(_NaoSeguir).open(req, timeout=tempo):
            raise ErroAtualizacao("o GitHub não devolveu o link de download")
    except urllib.error.HTTPError as erro:
        try:
            if erro.code in (301, 302, 303, 307, 308) and erro.headers.get("Location"):
                return erro.headers["Location"]
            raise _erro_http(erro)
        finally:
            erro.close()
    except (urllib.error.URLError, OSError) as erro:
        raise ErroAtualizacao(f"sem conexão com o GitHub ({getattr(erro, 'reason', erro)})")


def pagina_do_release(versao=None):
    """Endereço da página do Release no GitHub (o último, se a versão não for dada). Abre no navegador."""
    base = f"https://github.com/{REPO}/releases"
    return f"{base}/tag/v{str(versao).lstrip('v')}" if versao else f"{base}/latest"


def procurar_atualizacao(versao_atual, api=API):
    """(None, texto) se está em dia; (info, texto) se há versão nova (info tem 'versao', 'asset_id'...)."""
    info = buscar_ultima(api)
    if versao_maior(info["versao"], versao_atual):
        return info, f"Há uma versão nova: {info['versao']} (você tem {versao_atual})."
    return None, f"Você já está na versão mais recente ({versao_atual})."
