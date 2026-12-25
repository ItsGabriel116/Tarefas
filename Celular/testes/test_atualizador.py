import json
import threading
import unittest
from http.server import BaseHTTPRequestHandler, HTTPServer

import atualizador as at


class Falso(BaseHTTPRequestHandler):
    release = {"tag_name": "v0.9.3", "assets": [{"id": 77, "name": "lista-de-tarefas-v0.9.3.apk", "size": 5}]}
    visto = []

    def log_message(self, *a):
        pass

    def do_GET(self):
        Falso.visto.append((self.path, self.headers.get("Authorization"), self.headers.get("Accept")))
        if self.path == "/repos/ItsGabriel116/Tarefas/releases/latest":
            corpo = json.dumps(Falso.release).encode()
            self.send_response(200); self.send_header("Content-Length", str(len(corpo))); self.end_headers(); self.wfile.write(corpo)
        elif self.path == "/repos/ItsGabriel116/Tarefas/releases/assets/77":
            self.send_response(302); self.send_header("Location", "https://exemplo.test/temp?sig=abc"); self.end_headers()
        else:
            self.send_response(404); self.end_headers()


class AtualizadorTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.srv = HTTPServer(("127.0.0.1", 0), Falso)
        threading.Thread(target=cls.srv.serve_forever, daemon=True).start()
        cls.api = f"http://127.0.0.1:{cls.srv.server_port}"

    @classmethod
    def tearDownClass(cls):
        cls.srv.shutdown()
        cls.srv.server_close()

    def test_comparacao_de_versoes(self):
        self.assertTrue(at.versao_maior("0.10.0", "0.9.9"))
        self.assertTrue(at.versao_maior("v1.0.0", "0.9.9"))
        self.assertFalse(at.versao_maior("0.9.2", "0.9.2"))
        self.assertFalse(at.versao_maior("0.9.1", "0.9.2"))
        self.assertFalse(at.versao_maior("beta", "0.9.2"))

    def test_versao_nova_e_link_temporario(self):
        info, texto = at.procurar_atualizacao("0.9.2", self.api)
        self.assertEqual(info["versao"], "0.9.3")
        self.assertIn("nova", texto)
        link = at.link_do_apk(info["asset_id"], self.api)
        self.assertEqual(link, "https://exemplo.test/temp?sig=abc")
        self.assertEqual(Falso.visto[-1][2], "application/octet-stream")

    def test_em_dia(self):
        info, texto = at.procurar_atualizacao("0.9.3", self.api)
        self.assertIsNone(info)
        self.assertIn("mais recente", texto)

    def test_erros_claros(self):
        with self.assertRaises(at.ErroAtualizacao):
            at.buscar_ultima("http://127.0.0.1:1")

    def test_nao_manda_token_e_apaga_o_antigo(self):
        import os, tempfile
        at.buscar_ultima(self.api)
        self.assertIsNone(Falso.visto[-1][1])
        p = os.path.join(tempfile.mkdtemp(), "c.json")
        at.salvar_config(p, {"repo": "eu/app", "token": "x"})
        self.assertEqual(at.carregar_config(p), {})
        with open(p, encoding="utf-8") as f:
            self.assertNotIn("token", f.read())

    def test_release_sem_apk(self):
        antigo = Falso.release
        Falso.release = {"tag_name": "v0.9.4", "assets": []}
        try:
            with self.assertRaises(at.ErroAtualizacao):
                at.buscar_ultima(self.api)
        finally:
            Falso.release = antigo

    def test_pagina_do_release(self):
        self.assertEqual(at.pagina_do_release(), "https://github.com/ItsGabriel116/Tarefas/releases/latest")
        self.assertEqual(at.pagina_do_release("v0.9.8"), "https://github.com/ItsGabriel116/Tarefas/releases/tag/v0.9.8")



if __name__ == "__main__":
    unittest.main()
