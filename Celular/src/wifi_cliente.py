"""Cliente de sincronização Wi-Fi local para o app Flet (dados + fotos das recompensas).

Acha o PC sozinho (broadcast UDP) quando o IP não está preenchido ou deixou de funcionar."""
import logging
import asyncio, gzip, json, os, socket, time, urllib.request, urllib.error

import pacote
import sync_assinatura
import sync_incremental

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


class RespostaNaoConfere(Exception):
    """A resposta não veio assinada pelo PC pareado (ou o PC não provou conhecer o código)."""


# Pedidos assinados (veja sync_assinatura.py). Desligado até a tela chamar usar_assinatura(): sem isso, tudo
# segue com o código no cabeçalho, como nas versões antigas.
_ASSINATURA = {"caminho": None, "id": None, "sem_suporte": set(), "ultimo_momento": 0}


def usar_assinatura(caminho, id_aparelho):
    """Liga o pareamento: `caminho` é o arquivo onde a chave deste aparelho fica guardada."""
    _ASSINATURA.update(caminho=caminho, id=str(id_aparelho or ""), sem_suporte=set())


def _ler_chave(token):
    """(chave, cifra) guardados, se a chave foi criada com o código atual (trocou o código = pareia de novo).
    cifra=True: o PC entende conteúdo cifrado. Sem chave válida: None."""
    try:
        with open(_ASSINATURA["caminho"], "r", encoding="utf-8") as f:
            guardado = json.load(f)
    except (OSError, ValueError, TypeError):
        return None
    if isinstance(guardado, dict) and guardado.get("marca") == sync_assinatura.marca_do_codigo(token) \
            and guardado.get("id") == _ASSINATURA["id"] and len(str(guardado.get("chave", ""))) == 64:
        return guardado["chave"], bool(guardado.get("cifra"))
    return None


def _esquecer_chave():
    try:
        os.remove(_ASSINATURA["caminho"])
    except OSError:
        pass


def _guardar_chave(chave, token, cifra):
    salvar_config(_ASSINATURA["caminho"], {"id": _ASSINATURA["id"], "chave": chave, "cifra": bool(cifra),
                                           "marca": sync_assinatura.marca_do_codigo(token)})


def _enviar(url, corpo, cabecalhos, tempo, chave=None, momento=None, caminho=""):
    req = urllib.request.Request(url, data=corpo, headers=cabecalhos, method='POST')
    with urllib.request.urlopen(req, timeout=tempo) as resp:
        bruto = resp.read()
        if chave is not None:  # confere que a resposta é do PC pareado (antes de descompactar ou interpretar)
            esperada = sync_assinatura.assinar(chave, momento, "resposta:" + caminho, bruto)
            if not sync_assinatura.confere(esperada, resp.headers.get("X-Lista-Assinatura")):
                raise RespostaNaoConfere()
            if resp.headers.get("X-Lista-Cifra") == "1":
                bruto = sync_assinatura.decifrar(chave, "resposta", momento, caminho, bruto)
        if resp.headers.get("Content-Encoding", "").strip().lower() == "gzip":
            bruto = gzip.decompress(bruto)
        return json.loads(bruto.decode("utf-8"))


def _parear(ip, porta, token, tempo=8):
    """Combina uma chave com o PC sem enviar o código. Devolve a chave, ou None se o PC for antigo (sem pareamento).
    Código errado: o PC responde 403 (HTTPError), como sempre."""
    base = f"http://{ip.strip()}:{porta}"
    json_cab = {"Content-Type": "application/json"}
    privado, publico = sync_assinatura.novo_par()
    pedido = json.dumps({"id": _ASSINATURA["id"], "a": publico}).encode("utf-8")
    try:
        resposta = _enviar(base + "/parear", pedido, json_cab, tempo)
    except urllib.error.HTTPError as erro:
        if erro.code == 404:
            _ASSINATURA["sem_suporte"].add((ip, porta))
            return None
        raise
    chave = sync_assinatura.chave_comum(privado, resposta.get("b"))
    prova = json.dumps({"id": _ASSINATURA["id"],
                        "prova": sync_assinatura.prova(chave, "celular", token)}).encode("utf-8")
    confirmacao = _enviar(base + "/parear/confirmar", prova, json_cab, tempo)
    if not sync_assinatura.confere(sync_assinatura.prova(chave, "pc", token), confirmacao.get("prova")):
        raise RespostaNaoConfere()
    cifra = bool(confirmacao.get("cifra"))
    _guardar_chave(chave, token, cifra)
    return chave, cifra


def _chave_para(ip, porta, token):
    if not _ASSINATURA["caminho"] or not _ASSINATURA["id"]:
        return None
    guardado = _ler_chave(token)
    if guardado or (ip, porta) in _ASSINATURA["sem_suporte"]:
        return guardado
    return _parear(ip, porta, token)


def _post(ip, token, caminho, conteudo, porta=PORTA, tempo=8, compactar=False):
    """compactar=True: envia o corpo em gzip. Só use com um PC que avisou aceitar (resposta de /rev com
    "gzip": true): PCs antigos não entendem corpo compactado.
    Com o pareamento ligado (usar_assinatura) e um PC que o conheça, o pedido vai ASSINADO e o código não trafega;
    senão vai com o código no cabeçalho, como nas versões antigas. Se o PC avisou que entende (a partir do 1.4.0),
    o conteúdo também vai CIFRADO, e a resposta volta cifrada."""
    ip, token = ip.strip(), token.strip()
    url = f"http://{ip}:{porta}{caminho}"
    corpo = json.dumps(conteudo, ensure_ascii=False).encode('utf-8')
    cabecalhos = {"Content-Type": "application/json", "Accept-Encoding": "gzip"}
    if compactar and len(corpo) > COMPACTAR_A_PARTIR_DE:
        corpo = gzip.compress(corpo, compresslevel=4, mtime=0)
        cabecalhos["Content-Encoding"] = "gzip"
    for tentativa in (1, 2):
        guardado = _chave_para(ip, porta, token)
        if not guardado:
            break
        chave, cifra = guardado
        momento = max(int(time.time() * 1000), _ASSINATURA["ultimo_momento"] + 1)
        _ASSINATURA["ultimo_momento"] = momento
        enviado, assinados = corpo, dict(cabecalhos)
        if cifra:  # compacta (acima), cifra e só então assina
            enviado = sync_assinatura.cifrar(chave, "pedido", momento, caminho, corpo)
            assinados["X-Lista-Cifra"] = "1"
        assinados.update({
            "X-Lista-Id": _ASSINATURA["id"], "X-Lista-Momento": str(momento),
            "X-Lista-Assinatura": sync_assinatura.assinar(chave, momento, caminho, enviado)})
        try:
            resposta = _enviar(url, enviado, assinados, tempo, chave, str(momento), caminho)
            if not cifra and isinstance(resposta, dict) and resposta.get("cifra") is True:
                _guardar_chave(chave, token, True)  # o PC foi atualizado: daqui em diante o conteúdo vai cifrado
            return resposta
        except urllib.error.HTTPError as erro:
            if erro.code != 401 or tentativa == 2:
                raise
            _esquecer_chave()  # o PC não reconhece mais a chave (código trocado, PC reinstalado): pareia de novo
    return _enviar(url, corpo, dict(cabecalhos, **{"X-Lista-Token": token}), tempo)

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
                try:
                    ao_acordar()
                except Exception:  # o aviso do PC não pode derrubar o laço, mas o erro fica no log
                    logging.getLogger(__name__).warning("Erro ao tratar o aviso de acordar do PC", exc_info=True)
    threading.Thread(target=laco, daemon=True).start()
    return s


def descrever_erro(erro):
    """Texto curto e claro para mostrar ao usuário."""
    if isinstance(erro, urllib.error.HTTPError):
        if erro.code == 429:
            return "o PC bloqueou por alguns minutos depois de várias tentativas com o código errado (confira o código)"
        if erro.code == 401:
            return "o PC não reconheceu este aparelho; confira o código de pareamento"
        return "código de pareamento incorreto" if erro.code == 403 else f"o PC recusou ({erro.code})"
    if isinstance(erro, RespostaNaoConfere):
        return "a resposta não veio do PC pareado (confira o código de pareamento)"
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
        base = sync.copiar_para_mesclar(tela.dados.d)  # a conta continua: a mesclagem só soma o que chegou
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


async def _trocar_dados(tela, ip, token, porta, compactar, meu, antes, tenho, incremental):
    """Manda os dados ao PC e devolve (resposta, ids_antes). Com 'incremental', vão só os eventos que o PC ainda não
    tem (os que não estão na base da última sincronização). Se o PC não reconhecer a base, manda tudo."""
    ids_antes = sync_incremental.ids_dos_eventos(antes)
    base = getattr(tela, "_sinc_base", None) if incremental else None
    if base and not base["ids"] <= ids_antes:  # dados trocados/restaurados aqui: a base não vale mais
        base = None
    resposta = {}
    for b in ([base, None] if base else [None]):
        pedido = {"dados": antes, "tenho": tenho, **meu}
        if incremental:
            pedido["dados"] = sync_incremental.sem_conhecidos(antes, b["ids"] if b else frozenset())
            pedido["incremental"] = sync_incremental.pedido_da_base(b)
        resposta = await asyncio.to_thread(_post, ip, token, '/sync', pedido, porta, 8, compactar)
        if incremental and isinstance(resposta, dict) and resposta.get("refazer") and b:
            tela._sinc_base = None  # o PC não reconhece a base: manda tudo
            continue
        break
    if isinstance(resposta, dict) and resposta.get("refazer"):
        raise ValueError("o PC pediu para refazer a sincronização completa e não aceitou")
    return resposta, ids_antes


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
    incremental = bool(info.get("incremental"))  # o PC sabe trocar só os eventos novos

    antes = sync.copiar_dados(tela.dados.d)
    tenho = pacote.imagens_presentes(tela.dados, pacote.imagens_usadas(antes))
    resposta, ids_antes = await _trocar_dados(tela, ip, token, porta, compactar, meu, antes, tenho, incremental)
    if "dados" in resposta and "versao_dados" not in resposta:
        _avisar_versao(tela, resposta)
        remoto, imagens, preciso = resposta["dados"], resposta.get("imagens") or {}, resposta.get("preciso") or []
    else:  # PC de versão antiga: só dados
        remoto, imagens, preciso = resposta, {}, []
    recebidas = await asyncio.to_thread(pacote.salvar_imagens_b64, tela.dados, imagens) if imagens else 0
    dados_mudaram = await _mesclar_fora_da_tela(tela, remoto)
    # Troca incremental concluída: os dois lados passam a ter os mesmos eventos (os que eu tinha + os que o PC mandou).
    if incremental and resposta.get("incremental"):
        ids_novos = ids_antes | sync_incremental.ids_dos_eventos(remoto)
        tela._sinc_base = await asyncio.to_thread(sync_incremental.nova_base, ids_novos)
    else:
        tela._sinc_base = None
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
