"""Atualização do programa do PC pelo próprio programa (Configurações > "Atualização do programa").

Procura no GitHub o Release do PC mais novo (tags "pc-vX.Y.Z"; o repositório pode ser privado, por isso usa um
token só de leitura, o mesmo tipo do celular), baixa o zip do executável ("...-windows.zip"), confere o SHA-256
que o GitHub informa e, no .exe, instala sozinho: um script do PowerShell espera este programa fechar, extrai o zip
por cima da pasta do "Lista de tarefas.exe" e abre o programa de novo. Os dados (dados.json, imagens, wifi_sync.json)
não estão no zip e não são tocados.

Desde o PC 1.9.0, o Release também traz o executável em partes (partes_pc.py): o programa confere os arquivos que
já tem e baixa só as partes que mudaram (em geral só o .exe e a biblioteca base, ~6 MB, em vez do zip inteiro de
~17 MB).

Rodando pelo Python (sem .exe), só avisa e abre a página do Release.
"""
import hashlib
import json
import logging
import os
import re
import subprocess
import sys
import tempfile

import partes_pc

API = "https://api.github.com"
ARQUIVO_CONFIG = "atualizacao_config.json"  # mesmo nome e formato do celular: {"repo": "dono/nome", "token": "..."}
REPO_PADRAO = "ItsGabriel116/Lista-de-Tarefas-APK"
EXE = "Lista de tarefas.exe"


class ErroAtualizacao(Exception):
    pass


_CONTEXTO = None


def contexto_ssl():
    """Certificados para falar com o GitHub: os do Windows (inclui os de um antivírus que inspeciona HTTPS) mais
    os do pacote certifi, que vem dentro do .exe. Só os do Windows às vezes não bastam: o Windows baixa certificados
    raiz sob demanda (quando um navegador precisa), e o Python não dispara esse download, o que dava
    "CERTIFICATE_VERIFY_FAILED: unable to get issuer certificate"."""
    import ssl  # as bibliotecas de rede só carregam quando o programa procura ou baixa
    global _CONTEXTO
    if _CONTEXTO is None:
        ctx = ssl.create_default_context()
        try:
            import certifi
            ctx.load_verify_locations(cafile=certifi.where())
        except Exception:  # sem o certifi (rodando pelo Python sem ele): fica só com os do sistema
            pass
        _CONTEXTO = ctx
    return _CONTEXTO


def _opener(*extras):
    import urllib.request
    return urllib.request.build_opener(urllib.request.HTTPSHandler(context=contexto_ssl()), *extras)


def _sem_conexao(erro):
    import ssl
    motivo = getattr(erro, "reason", erro)
    if isinstance(motivo, ssl.SSLCertVerificationError) or "CERTIFICATE_VERIFY_FAILED" in str(motivo):
        return ErroAtualizacao("o Windows não confirmou o certificado do GitHub (um antivírus que inspeciona "
                               "conexões HTTPS pode causar isso; abra github.com no navegador e tente de novo)")
    return ErroAtualizacao(f"sem conexão com o GitHub ({motivo})")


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
    os.replace(tmp, caminho)


def numeros_da_versao(texto):
    """'pc-v1.4.2' ou '1.4.2' -> (1, 4, 2). Outro formato -> None."""
    m = re.fullmatch(r"(?:pc-)?v?(\d+)\.(\d+)\.(\d+)", str(texto or "").strip())
    return tuple(int(x) for x in m.groups()) if m else None


def normalizar_repo(texto):
    t = str(texto or "").strip().rstrip("/")
    t = re.sub(r"^https?://github\.com/", "", t)
    t = re.sub(r"\.git$", "", t)
    return t if re.fullmatch(r"[\w.-]+/[\w.-]+", t) else ""


def _cabecalhos(token, aceita):
    h = {"Accept": aceita, "X-GitHub-Api-Version": "2022-11-28", "User-Agent": "lista-de-tarefas-pc"}
    if token:
        h["Authorization"] = f"Bearer {token}"
    return h


def _erro_http(erro):
    if erro.code in (401, 403):
        return ErroAtualizacao("o GitHub recusou o token (confira se está certo, se não venceu e se tem permissão de leitura)")
    if erro.code == 404:
        return ErroAtualizacao("repositório não encontrado (confira o nome e se o token enxerga este repositório)")
    return ErroAtualizacao(f"o GitHub respondeu com erro {erro.code}")


def _abrir(req, tempo, opener=None):
    import urllib.error
    try:
        return (opener or _opener()).open(req, timeout=tempo)
    except urllib.error.HTTPError as erro:
        try:
            raise _erro_http(erro)
        finally:
            erro.close()
    except (urllib.error.URLError, OSError) as erro:
        raise _sem_conexao(erro)


def escolher_release(releases):
    """Do JSON da lista de Releases, o do PC mais novo que tem o zip do Windows (ou None)."""
    melhor = None
    for rel in releases or []:
        if rel.get("draft"):
            continue
        tag = str(rel.get("tag_name") or "")
        if not tag.startswith("pc-v"):
            continue
        numeros = numeros_da_versao(tag)
        ativo = next((a for a in rel.get("assets") or [] if str(a.get("name", "")).endswith("-windows.zip")), None)
        if not numeros or not ativo:
            continue
        if melhor is None or numeros > melhor[0]:
            versao = ".".join(map(str, numeros))
            info = {"versao": versao, "pagina": rel.get("html_url") or "", **_dados_do_ativo(ativo)}
            # atualização em partes (PC 1.9.0+): o manifesto e um zip por parte (partes_pc.py)
            ativos = {str(a.get("name", "")): a for a in rel.get("assets") or []}
            manifesto = ativos.get(partes_pc.nome_ativo_manifesto(versao))
            if manifesto:
                info["manifesto"] = _dados_do_ativo(manifesto)
                prefixo = f"lista-de-tarefas-pc-v{versao}-parte-"
                info["ativos_partes"] = {nome: _dados_do_ativo(a) for nome, a in ativos.items()
                                         if nome.startswith(prefixo) and nome.endswith(".zip")}
            melhor = (numeros, info)
    return melhor[1] if melhor else None


def _dados_do_ativo(ativo):
    digest = str(ativo.get("digest") or "")
    return {"asset_id": ativo["id"], "nome": ativo["name"], "tamanho": int(ativo.get("size") or 0),
            "sha256": digest.split(":", 1)[1].lower() if digest.startswith("sha256:") else None}


def buscar_ultima(repo, token, api=API, tempo=15):
    import urllib.request
    req = urllib.request.Request(f"{api}/repos/{repo}/releases?per_page=50",
                                 headers=_cabecalhos(token, "application/vnd.github+json"))
    with _abrir(req, tempo) as resp:
        try:
            releases = json.loads(resp.read().decode("utf-8"))
        except ValueError:
            raise ErroAtualizacao("o GitHub mandou uma resposta que não entendi")
    info = escolher_release(releases)
    if not info:
        raise ErroAtualizacao("não achei nenhum Release do PC com o zip do Windows")
    return info


def procurar_atualizacao(repo, token, versao_atual, api=API):
    """(info, texto) com versão nova; (None, texto) se está em dia."""
    info = buscar_ultima(repo, token, api)
    nova, atual = numeros_da_versao(info["versao"]), numeros_da_versao(versao_atual)
    if nova and atual and nova > atual:
        return info, f"Há uma versão nova do programa: {info['versao']} (você tem {versao_atual})."
    return None, f"O programa já está na versão mais recente ({versao_atual})."


def _nao_seguir():
    """Um tratador que não segue o redirecionamento (o link temporário do GitHub é aberto à mão, sem o token)."""
    import urllib.request

    class _NaoSeguir(urllib.request.HTTPRedirectHandler):
        def redirect_request(self, *args, **kwargs):
            return None
    return _NaoSeguir()


def baixar(repo, token, info, destino, progresso=None, api=API, tempo=30):
    """Baixa o ativo (`info`: asset_id, tamanho, sha256) para `destino` e confere o SHA-256. O GitHub responde com
    um link temporário (sem o token: mandar o token para lá faz o download falhar), então o redirecionamento é
    seguido à mão."""
    import urllib.error
    import urllib.request
    req = urllib.request.Request(f"{api}/repos/{repo}/releases/assets/{info['asset_id']}",
                                 headers=_cabecalhos(token, "application/octet-stream"))
    try:
        resposta = _opener(_nao_seguir()).open(req, timeout=tempo)
    except urllib.error.HTTPError as erro:
        try:
            local = erro.headers.get("Location") if erro.code in (301, 302, 303, 307, 308) else None
            if not local:
                raise _erro_http(erro)
        finally:
            erro.close()
        resposta = _abrir(urllib.request.Request(local, headers={"User-Agent": "lista-de-tarefas-pc"}), tempo)
    except (urllib.error.URLError, OSError) as erro:
        raise _sem_conexao(erro)
    soma = hashlib.sha256()
    total, feito = info.get("tamanho") or 0, 0
    tmp = destino + ".parcial"
    try:
        with resposta, open(tmp, "wb") as f:
            while True:
                bloco = resposta.read(256 * 1024)
                if not bloco:
                    break
                f.write(bloco)
                soma.update(bloco)
                feito += len(bloco)
                if progresso:
                    progresso(feito, total)
    except OSError as erro:
        raise ErroAtualizacao(f"o download parou no meio ({erro})")
    if total and feito != total:
        os.remove(tmp)
        raise ErroAtualizacao("o download veio incompleto; tente de novo")
    if info.get("sha256") and soma.hexdigest() != info["sha256"]:
        os.remove(tmp)
        raise ErroAtualizacao("o arquivo baixado não confere com o do GitHub (SHA-256 diferente); nada foi instalado")
    os.replace(tmp, destino)
    return destino


LIMITE_PARCIAL = 0.8  # se as partes somarem mais que 80% do zip inteiro, baixa o inteiro (mais simples)
MAX_MANIFESTO = 2 * 1024 * 1024


def planejar(repo, token, info, pasta, api=API):
    """Quais downloads fazem a atualização: [ativo das partes que mudaram] ou [o zip inteiro]. Qualquer problema
    (Release sem partes, manifesto estranho, parte faltando) volta para o zip inteiro."""
    inteiro = [info]
    if not info.get("manifesto") or not info.get("ativos_partes") or not pasta or not os.path.isdir(pasta):
        return inteiro
    try:
        m = info["manifesto"]
        if not m.get("sha256") or not (0 < m.get("tamanho", 0) <= MAX_MANIFESTO):
            return inteiro
        with tempfile.TemporaryDirectory() as tmp:
            caminho = baixar(repo, token, m, os.path.join(tmp, "arquivos.json"), api=api)
            with open(caminho, encoding="utf-8") as f:
                manifesto = json.load(f)
        if not partes_pc.manifesto_valido(manifesto) or manifesto.get("versao") != info["versao"]:
            return inteiro
        ativos = []
        for parte in partes_pc.partes_necessarias(pasta, manifesto):
            esperado = manifesto["partes"][parte]
            ativo = info["ativos_partes"].get(esperado["ativo"])
            if not ativo or not ativo.get("sha256") or ativo["sha256"] != esperado["sha256"]:
                return inteiro
            ativos.append(ativo)
        if not ativos:  # nada diferente (já instalada?): o zip inteiro resolve qualquer dúvida
            return inteiro
        if sum(a["tamanho"] for a in ativos) > LIMITE_PARCIAL * (info.get("tamanho") or 0):
            return inteiro
        return ativos
    except (ErroAtualizacao, OSError, ValueError, KeyError, TypeError):
        logging.warning("Não consegui planejar a atualização em partes; baixando o zip inteiro", exc_info=True)
        return inteiro


def baixar_atualizacao(repo, token, info, pasta_tmp, pasta_instalada=None, progresso=None, api=API):
    """Baixa o necessário para atualizar (só as partes que mudaram, quando dá) e devolve os zips baixados."""
    ativos = planejar(repo, token, info, pasta_instalada, api=api)
    total = sum(a.get("tamanho") or 0 for a in ativos)
    feito_antes = 0
    zips = []
    for ativo in ativos:
        def passo(feito, _t, base=feito_antes):
            if progresso:
                progresso(base + feito, total)
        zips.append(baixar(repo, token, ativo, os.path.join(pasta_tmp, ativo["nome"]), passo, api=api))
        feito_antes += ativo.get("tamanho") or 0
    return zips


def instalacao_possivel():
    """Só o .exe do Windows se instala sozinho (rodando pelo Python, a pasta é a do código)."""
    return sys.platform == "win32" and getattr(sys, "frozen", False)


def script_instalacao(zips, pasta, pid, exe=EXE):
    """O PowerShell que espera o programa fechar, extrai os zips (o inteiro, ou só as partes que mudaram) por cima
    da pasta e abre o programa de novo."""
    def q(texto):
        return "'" + str(texto).replace("'", "''") + "'"
    if isinstance(zips, str):
        zips = [zips]
    extrair = "\n".join(f"    Expand-Archive -LiteralPath {q(z)} -DestinationPath $temp -Force" for z in zips)
    apagar = "\n".join(f"    Remove-Item -LiteralPath {q(z)} -Force -ErrorAction SilentlyContinue" for z in zips)
    return f"""$ErrorActionPreference = 'Stop'
$log = Join-Path $env:TEMP 'lista-de-tarefas-atualizacao.log'
function Anotar($t) {{ Add-Content -LiteralPath $log -Value ("{{0:s}} {{1}}" -f (Get-Date), $t) -Encoding UTF8 }}
try {{
    Anotar 'Esperando o programa fechar'
    try {{ Wait-Process -Id {int(pid)} -Timeout 90 -ErrorAction SilentlyContinue }} catch {{}}
    Start-Sleep -Milliseconds 800
    $temp = Join-Path $env:TEMP ('lista-de-tarefas-nova-' + [guid]::NewGuid().ToString('N'))
{extrair}
    if (-not (Test-Path -LiteralPath (Join-Path $temp {q(exe)})) -and -not (Test-Path -LiteralPath (Join-Path {q(pasta)} {q(exe)}))) {{ throw 'O zip não tem o {exe}.' }}
    Anotar 'Copiando os arquivos novos'
    Copy-Item -Path (Join-Path $temp '*') -Destination {q(pasta)} -Recurse -Force
    Remove-Item -LiteralPath $temp -Recurse -Force -ErrorAction SilentlyContinue
{apagar}
    Anotar 'Atualizado; abrindo o programa'
    Start-Process -FilePath (Join-Path {q(pasta)} {q(exe)})
}} catch {{
    Anotar ('Falhou: ' + $_)
    Add-Type -AssemblyName System.Windows.Forms
    [System.Windows.Forms.MessageBox]::Show(
        "A atualização não terminou: $_`n`nO programa antigo continua na pasta. Detalhes em $log",
        'Lista de tarefas') | Out-Null
    Start-Process -FilePath (Join-Path {q(pasta)} {q(exe)})
}}
"""


def pasta_instalada():
    """A pasta do .exe (onde a atualização é instalada), ou None rodando pelo Python."""
    return os.path.dirname(sys.executable) if instalacao_possivel() else None


def iniciar_instalacao(zips):
    """Deixa o script rodando (escondido) e volta; quem chama fecha o programa logo em seguida."""
    if not instalacao_possivel():
        raise ErroAtualizacao("a instalação automática só funciona no .exe")
    pasta = os.path.dirname(sys.executable)
    caminho = os.path.join(tempfile.gettempdir(), "lista-de-tarefas-instalar.ps1")
    with open(caminho, "w", encoding="utf-8-sig") as f:  # com BOM: o PowerShell 5 lê acentos certo
        f.write(script_instalacao(zips, pasta, os.getpid()))
    subprocess.Popen(
        ["powershell.exe", "-NoProfile", "-ExecutionPolicy", "Bypass", "-WindowStyle", "Hidden", "-File", caminho],
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        close_fds=True,
    )
