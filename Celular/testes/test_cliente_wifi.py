"""Cliente de sincronização do celular contra servidores falsos: PC novo e PC antigo (sem /rev, sem protocolo)."""
import asyncio
import json
import os
import tempfile
import threading
import urllib.error
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import dados
import sync
import sync_incremental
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
    _desligar = srv.shutdown
    srv.shutdown = lambda: (_desligar(), srv.server_close())  # também fecha o socket (sem ResourceWarning)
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


def servidor_incremental(pc, recusar_base=False):
    """PC novo que sabe a troca incremental (mesma regra do servidor do PC). Devolve (servidor, porta, pedidos)."""
    pedidos = []
    estado = {"base": None}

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
                return self._json({"rev": "x:1", "gzip": False, "incremental": True, "protocolo": dados.PROTOCOLO})
            inc = pedido["incremental"]
            ids_pc = sync_incremental.ids_dos_eventos(pc.d)
            if inc["n"] == 0:
                conhecidos = frozenset()
            elif not recusar_base and sync_incremental.base_confere(estado["base"], inc, ids_pc):
                conhecidos = estado["base"]["ids"]
            else:
                return self._json({"refazer": True, "rev": "x:1"})
            conhecidos = conhecidos | sync_incremental.ids_dos_eventos(pedido["dados"])
            mesclado = sync.mesclar(pc.d, pedido["dados"])
            pc.d = mesclado
            estado["base"] = sync_incremental.nova_base(sync_incremental.ids_dos_eventos(mesclado))
            return self._json({"dados": sync_incremental.sem_conhecidos(mesclado, conhecidos), "imagens": {},
                               "preciso": [], "rev": "x:2", "incremental": True, "protocolo": dados.PROTOCOLO})

    srv = ThreadingHTTPServer(("127.0.0.1", 0), H)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    _desligar = srv.shutdown
    srv.shutdown = lambda: (_desligar(), srv.server_close())  # também fecha o socket (sem ResourceWarning)
    return srv, srv.server_address[1], pedidos


class SincronizacaoIncrementalTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.tmp_pc = tempfile.TemporaryDirectory()
        self.tela = TelaFalsa(self.tmp.name)
        self.pc = dados.Dados(os.path.join(self.tmp_pc.name, "dados.json"))
        self.tela.dados.adicionar_tarefa("do celular 1", "outra", "facil")
        self.pc.adicionar_tarefa("do PC 1", "outra", "facil")
        for modelo in (self.tela.dados, self.pc):
            t = modelo.d["tarefas"][-1]
            modelo.alternar_tarefa(t["id"])
            modelo.resgatar_tarefa(t["id"])

    def tearDown(self):
        self.tmp.cleanup()
        self.tmp_pc.cleanup()

    def sincronizar(self, porta):
        return asyncio.run(wifi_cliente.tentar_sincronizar(self.tela, "127.0.0.1", "123456", porta=porta))

    def _novo_evento(self, modelo, nome):
        modelo.adicionar_tarefa(nome, "outra", "facil")
        t = next(x for x in modelo.d["tarefas"] if x["nome"] == nome)
        modelo.alternar_tarefa(t["id"])
        modelo.resgatar_tarefa(t["id"])

    def _ids(self, modelo):
        return {e["id"] for e in modelo.d["eventos"]}

    def test_primeira_troca_manda_tudo_e_as_seguintes_so_o_que_e_novo(self):
        srv, porta, pedidos = servidor_incremental(self.pc)
        try:
            self.sincronizar(porta)
            self.assertEqual(self._ids(self.tela.dados), self._ids(self.pc))
            primeiro = [p for c, p in pedidos if c == "/sync"][-1]
            self.assertEqual(primeiro["incremental"]["n"], 0)
            self.assertEqual(len(primeiro["dados"]["eventos"]), len(self._ids(self.tela.dados)) - 1)  # o do PC veio na resposta

            self._novo_evento(self.tela.dados, "do celular 2")
            self._novo_evento(self.pc, "do PC 2")
            self.tela._ultima_sinc_ok = None
            self.sincronizar(porta)
            segundo = [p for c, p in pedidos if c == "/sync"][-1]
            novos_celular = [e for e in self.tela.dados.d["eventos"] if e["tarefa"] in {t["id"] for t in self.tela.dados.d["tarefas"] if t["nome"] == "do celular 2"}]
            self.assertEqual(len(segundo["dados"]["eventos"]), len(novos_celular))  # só os novos do celular
            self.assertGreater(segundo["incremental"]["n"], 0)
        finally:
            srv.shutdown()
        self.assertEqual(self._ids(self.tela.dados), self._ids(self.pc))
        self.assertEqual(self.tela.dados.pontos, self.pc.pontos)

    def test_base_que_o_pc_nao_reconhece_refaz_tudo_sem_perder_nada(self):
        srv, porta, pedidos = servidor_incremental(self.pc, recusar_base=True)
        try:
            self.sincronizar(porta)
            self._novo_evento(self.tela.dados, "do celular 2")
            self.tela._ultima_sinc_ok = None
            self.sincronizar(porta)
            envios = [p for c, p in pedidos if c == "/sync"]
        finally:
            srv.shutdown()
        self.assertEqual([e["incremental"]["n"] == 0 for e in envios], [True, False, True])  # 2ª recusada, 3ª completa
        self.assertEqual(self._ids(self.tela.dados), self._ids(self.pc))

    def test_dados_trocados_no_celular_descartam_a_base(self):
        srv, porta, pedidos = servidor_incremental(self.pc)
        try:
            self.sincronizar(porta)
            self.assertIsNotNone(self.tela._sinc_base)
            self.tela.dados.d["eventos"] = self.tela.dados.d["eventos"][:1]  # ex.: cópia antiga restaurada
            self.tela._ultima_sinc_ok = None
            self.sincronizar(porta)
            ultimo = [p for c, p in pedidos if c == "/sync"][-1]
        finally:
            srv.shutdown()
        self.assertEqual(ultimo["incremental"]["n"], 0)
        self.assertEqual(self._ids(self.tela.dados), self._ids(self.pc))

    def test_pc_sem_incremental_continua_como_sempre(self):
        srv, porta, pedidos = servidor(True, dados.PROTOCOLO)
        try:
            self.sincronizar(porta)
        finally:
            srv.shutdown()
        enviado = next(p for c, p in pedidos if c == "/sync")
        self.assertNotIn("incremental", enviado)
        self.assertEqual(len(enviado["dados"]["eventos"]), len(self._ids(self.tela.dados)))
        self.assertIsNone(getattr(self.tela, "_sinc_base", None))

    def test_mensagem_clara_para_codigo_errado_e_para_bloqueio(self):
        def erro(codigo):
            return urllib.error.HTTPError("http://x", codigo, "x", {}, None)

        self.assertIn("incorreto", wifi_cliente.descrever_erro(erro(403)))
        self.assertIn("bloqueou", wifi_cliente.descrever_erro(erro(429)))
        self.assertIn("500", wifi_cliente.descrever_erro(erro(500)))

    def test_resumo_nao_depende_da_ordem_e_muda_com_o_conteudo(self):
        a = sync_incremental.resumo(["x", "y", "z"])
        self.assertEqual(a, sync_incremental.resumo(["z", "x", "y"]))
        self.assertNotEqual(a, sync_incremental.resumo(["x", "y", "w"]))
        self.assertNotEqual(a, sync_incremental.resumo(["x", "y"]))


if __name__ == "__main__":
    unittest.main()
