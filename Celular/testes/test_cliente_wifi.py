"""Cliente de sincronização do celular contra servidores falsos: PC novo e PC antigo (sem /rev, sem protocolo)."""
import asyncio
import json
import os
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import dados
import wifi_cliente


class TelaFalsa:
    def __init__(self, pasta):
        self.dados = dados.Dados(os.path.join(pasta, "dados.json"))
        self.cache_imagens = {}
        self.versao_app = "0.9.2"
        self.aviso_versao = "?"


def servidor(com_rev, protocolo):
    """Devolve (servidor, porta, pedidos). com_rev=False: PC antigo (404 em /rev e resposta só com os dados).
    protocolo=None: não informa versão."""
    pedidos = []

    class H(BaseHTTPRequestHandler):
        def log_message(self, *_):
            pass

        def _json(self, objeto, status=200):
            corpo = json.dumps(objeto).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(corpo)))
            self.end_headers()
            self.wfile.write(corpo)

        def do_POST(self):
            n = int(self.headers.get("Content-Length", "0"))
            pedido = json.loads(self.rfile.read(n).decode("utf-8") or "{}")
            pedidos.append((self.path, pedido))
            if self.path == "/rev":
                if not com_rev:
                    return self._json({}, 404)
                extra = {} if protocolo is None else {"protocolo": protocolo, "app_versao": "1.2.3"}
                return self._json({"rev": "x:1", "gzip": False, **extra})
            dados_remotos = pedido["dados"] if "dados" in pedido else pedido
            if not com_rev:  # PC antigo: devolve só os dados
                return self._json(dados_remotos)
            extra = {} if protocolo is None else {"protocolo": protocolo, "app_versao": "1.2.3"}
            return self._json({"dados": dados_remotos, "imagens": {}, "preciso": [], "rev": "x:2", **extra})

    srv = ThreadingHTTPServer(("127.0.0.1", 0), H)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv, srv.server_address[1], pedidos


class ClienteWifiTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.tela = TelaFalsa(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def sincronizar(self, porta):
        return asyncio.run(wifi_cliente.tentar_sincronizar(self.tela, "127.0.0.1", "123456", porta=porta))

    def test_pc_na_mesma_versao_nao_avisa_e_recebe_a_versao_do_celular(self):
        srv, porta, pedidos = servidor(True, dados.PROTOCOLO)
        try:
            self.sincronizar(porta)
        finally:
            srv.shutdown()
        self.assertEqual(self.tela.aviso_versao, "")
        rev = next(p for caminho, p in pedidos if caminho == "/rev")
        self.assertEqual(rev["protocolo"], dados.PROTOCOLO)
        self.assertEqual(rev["app_versao"], "0.9.2")
        sync_ = next(p for caminho, p in pedidos if caminho == "/sync")
        self.assertEqual(sync_["protocolo"], dados.PROTOCOLO)

    def test_pc_sem_protocolo_avisa_versao_antiga(self):
        srv, porta, _ = servidor(True, None)
        try:
            self.sincronizar(porta)
        finally:
            srv.shutdown()
        self.assertIn("versão antiga", self.tela.aviso_versao)
        self.assertIn("PC", self.tela.aviso_versao)

    def test_pc_mais_novo_pede_para_atualizar_o_celular(self):
        srv, porta, _ = servidor(True, dados.PROTOCOLO + 1)
        try:
            self.sincronizar(porta)
        finally:
            srv.shutdown()
        self.assertIn("mais nova", self.tela.aviso_versao)
        self.assertIn("(1.2.3)", self.tela.aviso_versao)

    def test_pc_antigo_sem_rev_continua_sincronizando_e_avisa(self):
        srv, porta, pedidos = servidor(False, None)
        try:
            self.sincronizar(porta)
        finally:
            srv.shutdown()
        self.assertIn("versão antiga", self.tela.aviso_versao)
        self.assertTrue(any(caminho == "/sync" for caminho, _ in pedidos))

    def test_aviso_aparece_no_resumo_da_tela(self):
        # o texto de resumo_sinc vem da Tela (Flet); aqui só garantimos que o aviso é um texto curto e legível
        self.tela.aviso_versao = dados.texto_versao_remota(1, "0.8.8", "PC")
        self.assertTrue(self.tela.aviso_versao.startswith("o PC está com uma versão antiga (0.8.8)"))


if __name__ == "__main__":
    unittest.main()
