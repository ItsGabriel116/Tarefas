"""Atualização do app pelo próprio celular (só do celular).

Consulta o último Release do repositório (que pode ser privado, por isso usa um token só de leitura), compara com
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
ARQUIVO_CONFIG = "atualizacao_config.json"


class ErroAtualizacao(Exception):
    pass


def carregar_config(caminho):
    try:
        with open(caminho, "r", encoding="utf-8") as f:
            cfg = json.load(f)
        return cfg if isinstance(cfg, dict) else {}
    except (OSError, ValueError):
        return {}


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


def normalizar_repo(texto):
    """Aceita 'dono/repo' ou o endereço do GitHub e devolve 'dono/repo' (ou '' se não der)."""
    t = str(texto or "").strip().rstrip("/")
    t = re.sub(r"^https?://github\.com/", "", t)
    t = re.sub(r"\.git$", "", t)
    return t if re.fullmatch(r"[\w.-]+/[\w.-]+", t) else ""


def _cabecalhos(token, aceita):
    return {"Authorization": f"Bearer {token}", "Accept": aceita, "X-GitHub-Api-Version": "2022-11-28",
            "User-Agent": "lista-de-tarefas"}


def _erro_http(erro):
    if erro.code in (401, 403):
        return ErroAtualizacao("o GitHub recusou o token (confira se está certo, se não venceu e se tem permissão de leitura)")
    if erro.code == 404:
        return ErroAtualizacao("repositório ou Release não encontrado (confira o nome e se o token enxerga este repositório)")
    return ErroAtualizacao(f"o GitHub respondeu com erro {erro.code}")


def buscar_ultima(repo, token, api=API, tempo=15):
    """Devolve {'versao', 'asset_id', 'nome', 'tamanho'} do último Release que tem um APK."""
    req = urllib.request.Request(f"{api}/repos/{repo}/releases/latest", headers=_cabecalhos(token, "application/vnd.github+json"))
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


def link_do_apk(repo, token, asset_id, api=API, tempo=15):
    """Pede o APK ao GitHub sem seguir o redirecionamento: o endereço para onde ele manda é um link temporário que
    já traz a permissão, então o navegador do celular consegue baixar sem o token."""
    req = urllib.request.Request(f"{api}/repos/{repo}/releases/assets/{asset_id}",
                                 headers=_cabecalhos(token, "application/octet-stream"))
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


def pagina_do_release(repo, versao=None):
    """Endereço da página do Release no GitHub (o último, se a versão não for dada). Abre no navegador já
    conectado à sua conta, onde o download de um repositório privado funciona normalmente."""
    base = f"https://github.com/{repo}/releases"
    return f"{base}/tag/v{str(versao).lstrip('v')}" if versao else f"{base}/latest"


def procurar_atualizacao(repo, token, versao_atual, api=API):
    """(None, texto) se está em dia; (info, texto) se há versão nova (info tem 'versao', 'asset_id'...)."""
    info = buscar_ultima(repo, token, api)
    if versao_maior(info["versao"], versao_atual):
        return info, f"Há uma versão nova: {info['versao']} (você tem {versao_atual})."
    return None, f"Você já está na versão mais recente ({versao_atual})."
