"""Servidor de sincronização local. Acessível apenas na rede local e protegido por token."""
import json, os, secrets, socket, threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

PORTA = 8765


def configuracao(caminho):
    cfg = {}
    if os.path.exists(caminho):
        try:
            with open(caminho, 'r', encoding='utf-8') as f:
                cfg = json.load(f)
        except (OSError, ValueError):
            cfg = {}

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
    def __init__(self, app, token):
        self.app, self.token = app, token
        app_ref = app
        token_ref = token
        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *_): pass
            def do_POST(self):
                if self.path != '/sync': self.send_error(404); return
                if self.headers.get('X-Lista-Token', '') != token_ref:
                    self.send_error(403); return
                try:
                    tamanho = int(self.headers.get('Content-Length', '0'))
                    if tamanho < 2 or tamanho > 8_000_000: self.send_error(413); return
                    remoto = json.loads(self.rfile.read(tamanho).decode('utf-8'))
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
                    corpo = json.dumps(resultado['dados'], ensure_ascii=False).encode('utf-8')
                    self.send_response(200); self.send_header('Content-Type','application/json; charset=utf-8')
                    self.send_header('Content-Length', str(len(corpo))); self.end_headers(); self.wfile.write(corpo)
                except Exception:
                    self.send_error(400, 'Dados inválidos')
        self.server = ThreadingHTTPServer(('0.0.0.0', PORTA), Handler)
        self.server.daemon_threads = True
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
    def fechar(self):
        try: self.server.shutdown(); self.server.server_close()
        except Exception: pass
