"""Cliente de sincronização Wi-Fi local para o app Flet."""
import asyncio, copy, json, os, urllib.request, urllib.error

INTERVALO = 30

def carregar_config(caminho):
    try:
        with open(caminho, 'r', encoding='utf-8') as f: return json.load(f)
    except (OSError, ValueError): return {"ip": "", "token": "", "ativa": True}

def salvar_config(caminho, cfg):
    os.makedirs(os.path.dirname(caminho), exist_ok=True)
    tmp = caminho + '.tmp'
    with open(tmp, 'w', encoding='utf-8') as f: json.dump(cfg, f, ensure_ascii=False)
    os.replace(tmp, caminho)

def enviar(ip, token, dados):
    url = f"http://{ip.strip()}:{8765}/sync"
    corpo = json.dumps(dados, ensure_ascii=False).encode('utf-8')
    req = urllib.request.Request(url, data=corpo, headers={"Content-Type":"application/json", "X-Lista-Token":token.strip()}, method='POST')
    with urllib.request.urlopen(req, timeout=5) as resp:
        return json.loads(resp.read().decode('utf-8'))

async def tentar_sincronizar(tela, ip, token):
    remoto = await asyncio.to_thread(enviar, ip, token, copy.deepcopy(tela.dados.d))
    import sync
    tela.dados.d = sync.mesclar(tela.dados.d, remoto)
    tela.dados.salvar()
    return True
