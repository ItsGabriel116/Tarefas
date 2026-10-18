"""Servidor de sincronização local. Acessível apenas na rede local e protegido por token.

Protocolo (o celular sempre inicia):
  POST /sync    {"dados": {...}, "tenho": [fotos que o celular já tem]}
                -> {"dados": {...juntados...}, "imagens": {foto: base64}, "preciso": [fotos que o PC não tem]}
                (um celular de versão antiga manda só os dados e recebe só os dados)
  POST /imagens {"imagens": {foto: base64}}  -> o celular envia as fotos que o PC pediu em "preciso"
"""
import json, os, secrets, socket, threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pacote

PORTA = 8765
LIMITE_SYNC = 8_000_000
LIMITE_IMAGENS = 40_000_000


def configuracao(caminho):
    cfg = {}
    if os.path.exists(caminho):
        try:
            with open(caminho, 'r', encoding='utf-8') as f:
                cfg = json.load(f)
        except (OSError, ValueError):
            cfg = {}

    # Mantém códigos válidos de 6 dígitos; migra tokens antigos automaticamente.
    token = str(cfg.get("token", ""))
    if len(token) != 6 or not token.isdigit():
        cfg["token"] = f"{secrets.randbelow(1_000_000):06d}"
        with open(caminho, 'w', encoding='utf-8') as f:
            json.dump(cfg, f)
    return cfg


def ip_local():
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(('192.0.2.1', 80)); return s.getsockname()[0]
    except OSError: return 'IP não detectado'
    finally: s.close()


class ServidorSinc:
    def __init__(self, app, token, porta=PORTA):
        self.app, self.token = app, token
        app_ref = app
        token_ref = token

        def atualizar_tela():
            """Fotos novas chegaram: esquece as miniaturas que falharam e redesenha."""
            try:
                for nome in ('_cache_mini', '_cache_poster'):
                    getattr(app_ref, nome).clear()
                app_ref.atualizar()
            except Exception:
                pass

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *_): pass

            def _ler_json(self, limite):
                tamanho = int(self.headers.get('Content-Length', '0'))
                if tamanho < 2 or tamanho > limite:
                    self.send_error(413); return None
                return json.loads(self.rfile.read(tamanho).decode('utf-8'))

            def _responder(self, objeto):
                corpo = json.dumps(objeto, ensure_ascii=False).encode('utf-8')
                self.send_response(200); self.send_header('Content-Type', 'application/json; charset=utf-8')
                self.send_header('Content-Length', str(len(corpo))); self.end_headers(); self.wfile.write(corpo)

            def do_POST(self):
                if self.path not in ('/sync', '/imagens'): self.send_error(404); return
                if self.headers.get('X-Lista-Token', '') != token_ref:
                    self.send_error(403); return
                try:
                    if self.path == '/imagens':
                        corpo = self._ler_json(LIMITE_IMAGENS)
                        if corpo is None: return
                        gravadas = pacote.salvar_imagens_b64(app_ref.dados, corpo.get('imagens'))
                        if gravadas:
                            app_ref.after(0, atualizar_tela)
                        self._responder({'gravadas': gravadas}); return

                    pedido = self._ler_json(LIMITE_SYNC)
                    if pedido is None: return
                    novo_formato = 'dados' in pedido and 'versao_dados' not in pedido
                    remoto = pedido['dados'] if novo_formato else pedido
                    tenho = set(pedido.get('tenho') or []) if novo_formato else set()
                    resultado = {}
                    evento = threading.Event()
                    def aplicar():
                        try:
                            import sync
                            import shutil
                            caminho = app_ref.dados.caminho
                            if os.path.exists(caminho):
                                shutil.copyfile(caminho, caminho + '.antes-da-sinc-wifi.json')
                            app_ref.dados.d = sync.mesclar(app_ref.dados.d, remoto)
                            app_ref.dados.salvar()
                            app_ref.atualizar()
                            resultado['dados'] = app_ref.dados.d
                        except Exception as exc: resultado['erro'] = str(exc)
                        finally: evento.set()
                    app_ref.after(0, aplicar)
                    if not evento.wait(20): self.send_error(503, 'Interface ocupada'); return
                    if 'erro' in resultado: self.send_error(400, resultado['erro']); return
                    juntados = resultado['dados']
                    if not novo_formato:
                        self._responder(juntados); return
                    usadas = pacote.imagens_usadas(juntados)
                    enviar = [r for r in usadas if r not in tenho]
                    self._responder({
                        'dados': juntados,
                        'imagens': pacote.codificar_imagens(app_ref.dados, enviar),
                        'preciso': pacote.imagens_ausentes(app_ref.dados, usadas),
                    })
                except Exception:
                    self.send_error(400, 'Dados inválidos')
        self.server = ThreadingHTTPServer(('0.0.0.0', porta), Handler)
        self.server.daemon_threads = True
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
    def fechar(self):
        try: self.server.shutdown(); self.server.server_close()
        except Exception: pass
