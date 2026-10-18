"""Cliente de sincronização Wi-Fi local para o app Flet (dados + fotos das recompensas)."""
import asyncio, copy, json, os, urllib.request, urllib.error

import pacote

INTERVALO = 30
PORTA = 8765
LOTE_IMAGENS = 4_000_000  # tamanho aproximado (em base64) de cada envio de fotos

def carregar_config(caminho):
    try:
        with open(caminho, 'r', encoding='utf-8') as f: return json.load(f)
    except (OSError, ValueError): return {"ip": "", "token": "", "ativa": True}

def salvar_config(caminho, cfg):
    os.makedirs(os.path.dirname(caminho), exist_ok=True)
    tmp = caminho + '.tmp'
    with open(tmp, 'w', encoding='utf-8') as f: json.dump(cfg, f, ensure_ascii=False)
    os.replace(tmp, caminho)

def _post(ip, token, caminho, conteudo, porta=PORTA, tempo=30):
    url = f"http://{ip.strip()}:{porta}{caminho}"
    corpo = json.dumps(conteudo, ensure_ascii=False).encode('utf-8')
    req = urllib.request.Request(url, data=corpo, headers={"Content-Type": "application/json", "X-Lista-Token": token.strip()}, method='POST')
    with urllib.request.urlopen(req, timeout=tempo) as resp:
        return json.loads(resp.read().decode('utf-8'))

def enviar(ip, token, dados, porta=PORTA):
    """Compatibilidade: manda só os dados (formato antigo)."""
    return _post(ip, token, '/sync', dados, porta)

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

async def tentar_sincronizar(tela, ip, token, porta=PORTA):
    """Junta os dados com o PC e troca as fotos das recompensas nos dois sentidos.
    Retorna True se algo mudou neste aparelho (dados ou fotos)."""
    import sync
    antes = copy.deepcopy(tela.dados.d)
    tenho = pacote.imagens_presentes(tela.dados, pacote.imagens_usadas(antes))
    resposta = await asyncio.to_thread(_post, ip, token, '/sync', {"dados": antes, "tenho": tenho}, porta)
    if "dados" in resposta and "versao_dados" not in resposta:
        remoto, imagens, preciso = resposta["dados"], resposta.get("imagens") or {}, resposta.get("preciso") or []
    else:  # PC de versão antiga: só dados
        remoto, imagens, preciso = resposta, {}, []
    recebidas = pacote.salvar_imagens_b64(tela.dados, imagens)
    tela.dados.d = sync.mesclar(tela.dados.d, remoto)
    tela.dados.salvar()
    # o PC avisou quais fotos ele não tem: manda
    for lote in _lotes(pacote.codificar_imagens(tela.dados, preciso)):
        await asyncio.to_thread(_post, ip, token, '/imagens', {"imagens": lote}, porta)
    if recebidas:
        tela.cache_imagens.clear()  # fotos que faltavam ficaram guardadas como "sem foto": esquece
    return recebidas > 0 or tela.dados.d != antes
