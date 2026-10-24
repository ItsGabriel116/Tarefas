"""Cliente de sincronização Wi-Fi local para o app Flet (dados + fotos das recompensas).

Acha o PC sozinho (broadcast UDP) quando o IP não está preenchido ou deixou de funcionar."""
import asyncio, gzip, json, os, socket, time, urllib.request, urllib.error

import pacote

INTERVALO = 30
PORTA = 8765
PORTA_DESCOBERTA = 8766
PERGUNTA = b"LISTA-DE-TAREFAS?"
PORTA_ACORDAR = 8768
ACORDAR = b"LISTA-DE-TAREFAS-ACORDAR"
LOTE_IMAGENS = 4_000_000  # tamanho aproximado (em base64) de cada envio de fotos


class PcNaoEncontrado(Exception):
    pass


def carregar_config(caminho):
    try:
        with open(caminho, 'r', encoding='utf-8') as f: return json.load(f)
    except (OSError, ValueError): return {"ip": "", "token": "", "ativa": True}

def salvar_config(caminho, cfg):
    os.makedirs(os.path.dirname(caminho), exist_ok=True)
    tmp = caminho + '.tmp'
    with open(tmp, 'w', encoding='utf-8') as f: json.dump(cfg, f, ensure_ascii=False)
    os.replace(tmp, caminho)

COMPACTAR_A_PARTIR_DE = 2048  # corpos menores que isto vão sem compactar (não compensa)


def _post(ip, token, caminho, conteudo, porta=PORTA, tempo=8, compactar=False):
    """compactar=True: envia o corpo em gzip. Só use com um PC que avisou aceitar (resposta de /rev com
    "gzip": true): PCs antigos não entendem corpo compactado."""
    url = f"http://{ip.strip()}:{porta}{caminho}"
    corpo = json.dumps(conteudo, ensure_ascii=False).encode('utf-8')
    cabecalhos = {
        "Content-Type": "application/json",
        "X-Lista-Token": token.strip(),
        "Accept-Encoding": "gzip",
    }
    if compactar and len(corpo) > COMPACTAR_A_PARTIR_DE:
        corpo = gzip.compress(corpo, compresslevel=4, mtime=0)
        cabecalhos["Content-Encoding"] = "gzip"
    req = urllib.request.Request(url, data=corpo, headers=cabecalhos, method='POST')
    with urllib.request.urlopen(req, timeout=tempo) as resp:
        bruto = resp.read()
        if resp.headers.get("Content-Encoding", "").strip().lower() == "gzip":
            bruto = gzip.decompress(bruto)
        return json.loads(bruto.decode("utf-8"))

def info_local(tela):
    """O que este aparelho conta sobre si ao PC: versão do acordo (protocolo) e do app."""
    import dados
    return {"protocolo": dados.PROTOCOLO, "app": "celular", "app_versao": getattr(tela, "versao_app", "")}


def consultar_rev(ip, token, porta=PORTA, info=None):
    """Pergunta ao PC a "revisão" dos dados dele (consulta minúscula). Devolve {"rev": ..., "gzip": ..., "protocolo":
    ..., "app_versao": ...}, ou {} se o PC for de uma versão antiga e não conhecer a consulta (aí a sincronização
    segue como sempre). 'info' (protocolo e versão deste app) vai junto na pergunta."""
    try:
        resposta = _post(ip, token, '/rev', info or {}, porta, tempo=5)
    except urllib.error.HTTPError as erro:
        if erro.code == 404:
            return {}
        raise
    return resposta if isinstance(resposta, dict) else {}


def enviar(ip, token, dados, porta=PORTA):
    """Compatibilidade: manda só os dados (formato antigo)."""
    return _post(ip, token, '/sync', dados, porta)


# ---------- achar o PC na rede ----------
def _meu_ip():
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(("192.0.2.1", 80)); return s.getsockname()[0]
    except OSError:
        return ""
    finally:
        s.close()

def descobrir(tempo=2.5, porta_descoberta=PORTA_DESCOBERTA, alvos=None):
    """Pergunta por broadcast quem é o PC com a Lista de tarefas. Retorna (ip, porta) ou None."""
    if alvos is None:
        alvos = ["255.255.255.255"]
        meu = _meu_ip()
        if meu.count(".") == 3:
            alvos.append(meu.rsplit(".", 1)[0] + ".255")  # broadcast da sub-rede (mais confiável em alguns aparelhos)
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
        s.settimeout(0.4)
        fim = time.monotonic() + tempo
        proximo_envio = 0.0
        while time.monotonic() < fim:
            if time.monotonic() >= proximo_envio:
                for alvo in alvos:
                    try: s.sendto(PERGUNTA, (alvo, porta_descoberta))
                    except OSError: pass
                proximo_envio = time.monotonic() + 0.8
            try:
                dados, quem = s.recvfrom(512)
                resposta = json.loads(dados.decode('utf-8'))
                if resposta.get("app") == "lista-de-tarefas":
                    return quem[0], int(resposta.get("porta", PORTA))
            except (socket.timeout, ValueError, OSError):
                continue
    finally:
        s.close()
    return None


def iniciar_escuta_acordar(ao_acordar, porta=PORTA_ACORDAR):
    """Enquanto o app está aberto, escuta o aviso do PC ('acabei de abrir'): ao recebê-lo, chama ao_acordar().
    Retorna o socket (feche para parar) ou None se a porta não puder ser usada."""
    import threading
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        s.bind(("", porta))
    except OSError:
        return None
    def laco():
        while True:
            try:
                dados, _ = s.recvfrom(256)
            except OSError:
                return
            if dados.strip() == ACORDAR:
                try: ao_acordar()
                except Exception: pass
    threading.Thread(target=laco, daemon=True).start()
    return s


def descrever_erro(erro):
    """Texto curto e claro para mostrar ao usuário."""
    if isinstance(erro, urllib.error.HTTPError):
        return "código de pareamento incorreto" if erro.code == 403 else f"o PC recusou ({erro.code})"
    if isinstance(erro, PcNaoEncontrado):
        return "PC não encontrado (ligado, com o programa aberto e na mesma rede Wi-Fi?)"
    return "PC inacessível"


# ---------- sincronização ----------
def _lotes(imagens):
    lote, tamanho = {}, 0
    for rel, b64 in imagens.items():
        if lote and tamanho + len(b64) > LOTE_IMAGENS:
            yield lote
            lote, tamanho = {}, 0
        lote[rel] = b64
        tamanho += len(b64)
    if lote:
        yield lote

async def _mesclar_fora_da_tela(tela, remoto):
    """Junta os dados do PC com os locais SEM travar a interface: a mesclagem (que cresce com o histórico) roda
    em outra thread, sobre uma cópia. Se o usuário mexer nos dados nesse meio-tempo, refaz com uma cópia nova."""
    import sync
    for _ in range(3):
        revisao = tela.dados.alteracoes
        base = sync.copiar_dados(tela.dados.d)
        mesclado, mudou = await asyncio.to_thread(sync.mesclar, base, remoto, True)
        if tela.dados.alteracoes == revisao:
            break
    else:  # mexeram nos dados três vezes seguidas: faz na hora, sem ceder a vez, para não perder nada
        mesclado, mudou = sync.mesclar(tela.dados.d, remoto, retornar_alteracao=True)
    if mudou:
        tela.dados.copia_antes_de_mesclar()  # a versão de antes da mesclagem fica guardada
    tela.dados.d = mesclado
    if mudou:
        tela.dados.salvar()
    return mudou

def _avisar_versao(tela, resposta):
    """Compara a versão do PC (protocolo) com a deste app e guarda o aviso para a tela ("" se está igual).
    Resposta sem "protocolo" = PC de versão antiga."""
    import dados
    resposta = resposta if isinstance(resposta, dict) else {}
    tela.aviso_versao = dados.texto_versao_remota(resposta.get("protocolo"), resposta.get("app_versao"), "PC")


async def _sincronizar(tela, ip, token, porta):
    import sync
    meu = info_local(tela)
    info = await asyncio.to_thread(consultar_rev, ip, token, porta, meu)  # {} se o PC for antigo
    _avisar_versao(tela, info)
    rev_pc = info.get("rev")
    # Nada mudou desde a última sincronização completa (nem no PC, nem aqui): pula a troca de dados inteira.
    if rev_pc and getattr(tela, "_ultima_sinc_ok", None) == (rev_pc, tela.dados.alteracoes):
        return False
    tela._ultima_sinc_ok = None  # só volta a valer se esta sincronização terminar inteira
    compactar = bool(info.get("gzip"))

    antes = sync.copiar_dados(tela.dados.d)
    tenho = pacote.imagens_presentes(tela.dados, pacote.imagens_usadas(antes))
    resposta = await asyncio.to_thread(_post, ip, token, '/sync', {"dados": antes, "tenho": tenho, **meu}, porta, 8, compactar)
    if "dados" in resposta and "versao_dados" not in resposta:
        _avisar_versao(tela, resposta)
        remoto, imagens, preciso = resposta["dados"], resposta.get("imagens") or {}, resposta.get("preciso") or []
    else:  # PC de versão antiga: só dados
        remoto, imagens, preciso = resposta, {}, []
    recebidas = await asyncio.to_thread(pacote.salvar_imagens_b64, tela.dados, imagens) if imagens else 0
    dados_mudaram = await _mesclar_fora_da_tela(tela, remoto)
    # o PC avisou quais fotos ele não tem: manda
    for lote in _lotes(pacote.codificar_imagens(tela.dados, preciso)):
        await asyncio.to_thread(_post, ip, token, '/imagens', {"imagens": lote}, porta, 8, compactar)
    if recebidas:
        tela.cache_imagens.clear()  # fotos que faltavam ficaram guardadas como "sem foto": esquece
    rev_depois = resposta.get("rev") if "dados" in resposta and "versao_dados" not in resposta else None
    if rev_depois:
        tela._ultima_sinc_ok = (rev_depois, tela.dados.alteracoes)
    return recebidas > 0 or dados_mudaram

def _guardar_ip(tela, ip):
    caminho = getattr(tela, "wifi_config_path", None)
    if not caminho:
        return
    cfg = carregar_config(caminho)
    cfg["ip"] = ip
    salvar_config(caminho, cfg)
    if isinstance(getattr(tela, "wifi_config", None), dict):
        tela.wifi_config["ip"] = ip

async def tentar_sincronizar(tela, ip, token, porta=PORTA, porta_descoberta=PORTA_DESCOBERTA):
    """Junta os dados com o PC e troca as fotos das recompensas nos dois sentidos.
    Se o IP estiver vazio ou não responder, procura o PC na rede e guarda o novo IP.
    Retorna True se algo mudou neste aparelho (dados ou fotos)."""
    if not hasattr(tela, "_sync_lock"):
        tela._sync_lock = asyncio.Lock()  # nunca duas sincronizações ao mesmo tempo
    async with tela._sync_lock:
        ip = (ip or "").strip()
        if ip:
            try:
                return await _sincronizar(tela, ip, token, porta)
            except urllib.error.HTTPError:
                raise  # o PC respondeu (ex.: código errado): procurar outro não adianta
            except OSError:
                pass  # IP sem resposta: pode ter mudado
        achado = await asyncio.to_thread(descobrir, 2.5, porta_descoberta)
        if not achado:
            raise PcNaoEncontrado()
        novo_ip, nova_porta = achado
        mudou = await _sincronizar(tela, novo_ip, token, nova_porta)
        _guardar_ip(tela, novo_ip)  # lembra onde o PC está agora
        return mudou
