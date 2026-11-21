"""Atualizador do PC: escolha do Release, download (com redirecionamento e SHA-256) e o script de instalação."""
import hashlib
import http.server
import json
import os
import sys
import tempfile
import threading
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import atualizador_pc as a  # noqa: E402

ZIP = b"PK\x03\x04 conteudo de teste " * 5000


def _release(tag, nome=None, digest=None, draft=False):
    ativo = {"id": hash(tag) & 0xFFFF, "name": nome or f"lista-de-tarefas-{tag}-windows.zip", "size": len(ZIP)}
    if digest:
        ativo["digest"] = digest
    return {"tag_name": tag, "draft": draft, "html_url": f"https://github.com/x/y/releases/tag/{tag}",
            "assets": [ativo, {"id": 1, "name": f"lista-de-tarefas-{tag}.zip"}]}


class EscolhaTests(unittest.TestCase):
    def test_pega_o_pc_mais_novo_com_zip_do_windows(self):
        releases = [_release("v1.2.1", "app.apk"), _release("pc-v1.4.2"), _release("pc-v1.10.0", draft=True),
                    _release("pc-v1.5.0"), _release("pc-v1.4.9"), _release("pc-v2.0.0", "outro.zip")]
        info = a.escolher_release(releases)
        self.assertEqual(info["versao"], "1.5.0")
        self.assertTrue(info["nome"].endswith("-windows.zip"))
        self.assertIsNone(a.escolher_release([_release("v1.2.1", "app.apk")]))

    def test_digest_vira_sha256(self):
        info = a.escolher_release([_release("pc-v1.5.0", digest="sha256:ABC")])
        self.assertEqual(info["sha256"], "abc")

    def test_versoes(self):
        self.assertEqual(a.numeros_da_versao("pc-v1.4.2"), (1, 4, 2))
        self.assertEqual(a.numeros_da_versao("1.4.2"), (1, 4, 2))
        self.assertIsNone(a.numeros_da_versao("pc-v1.4"))
        self.assertEqual(a.normalizar_repo("https://github.com/Dono/Repo.git"), "Dono/Repo")


class _GitHubFalso(http.server.BaseHTTPRequestHandler):
    releases = []
    com_token = []

    def log_message(self, *args):
        pass

    def do_GET(self):
        if self.path.startswith("/repos/d/r/releases?"):
            corpo = json.dumps(self.releases).encode()
            self.send_response(200)
            self.send_header("Content-Length", str(len(corpo)))
            self.end_headers()
            self.wfile.write(corpo)
        elif self.path.startswith("/repos/d/r/releases/assets/"):
            self.com_token.append(self.headers.get("Authorization"))
            self.send_response(302)
            self.send_header("Location", f"http://127.0.0.1:{self.server.server_port}/arquivo")
            self.end_headers()
        elif self.path == "/arquivo":
            self.com_token.append(self.headers.get("Authorization"))
            self.send_response(200)
            self.send_header("Content-Length", str(len(ZIP)))
            self.end_headers()
            self.wfile.write(ZIP)
        else:
            self.send_response(404)
            self.end_headers()


class DownloadTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.servidor = http.server.HTTPServer(("127.0.0.1", 0), _GitHubFalso)
        threading.Thread(target=cls.servidor.serve_forever, daemon=True).start()
        cls.api = f"http://127.0.0.1:{cls.servidor.server_port}"

    @classmethod
    def tearDownClass(cls):
        cls.servidor.shutdown()
        cls.servidor.server_close()

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        _GitHubFalso.com_token.clear()

    def tearDown(self):
        self.tmp.cleanup()

    def test_procurar_e_baixar(self):
        _GitHubFalso.releases = [_release("pc-v1.5.0", digest="sha256:" + hashlib.sha256(ZIP).hexdigest())]
        info, texto = a.procurar_atualizacao("d/r", "tok", "1.4.2", api=self.api)
        self.assertEqual(info["versao"], "1.5.0")
        self.assertIn("1.5.0", texto)
        self.assertIsNone(a.procurar_atualizacao("d/r", "tok", "1.5.0", api=self.api)[0])
        passos = []
        destino = os.path.join(self.tmp.name, info["nome"])
        a.baixar("d/r", "tok", info, destino, lambda f, t: passos.append(f), api=self.api)
        with open(destino, "rb") as f:
            self.assertEqual(f.read(), ZIP)
        self.assertEqual(passos[-1], len(ZIP))
        # o token vai para a API, mas não para o link temporário de download
        self.assertEqual(_GitHubFalso.com_token, ["Bearer tok", None])

    def test_sha256_errado_nao_deixa_arquivo(self):
        _GitHubFalso.releases = [_release("pc-v1.5.0", digest="sha256:" + "0" * 64)]
        info = a.buscar_ultima("d/r", "tok", api=self.api)
        destino = os.path.join(self.tmp.name, "x.zip")
        with self.assertRaises(a.ErroAtualizacao):
            a.baixar("d/r", "tok", info, destino, api=self.api)
        self.assertEqual(os.listdir(self.tmp.name), [])

    def test_sem_conexao_vira_erro_legivel(self):
        with self.assertRaises(a.ErroAtualizacao):
            a.buscar_ultima("d/r", "tok", api="http://127.0.0.1:9", tempo=2)


class CertificadosTests(unittest.TestCase):
    def test_contexto_usa_os_certificados_do_certifi(self):
        import ssl
        from unittest import mock
        a._CONTEXTO = None
        falso = mock.MagicMock(where=mock.MagicMock(return_value="/caminho/cacert.pem"))
        with mock.patch.dict(sys.modules, {"certifi": falso}), \
                mock.patch.object(ssl.SSLContext, "load_verify_locations") as carregar:
            ctx = a.contexto_ssl()
        carregar.assert_any_call(cafile="/caminho/cacert.pem")  # no Windows, também carrega os do sistema
        self.assertIsInstance(ctx, ssl.SSLContext)
        a._CONTEXTO = None

    def test_erro_de_certificado_vira_mensagem_clara(self):
        import ssl
        import urllib.error
        erro = urllib.error.URLError(ssl.SSLCertVerificationError(1, "[SSL: CERTIFICATE_VERIFY_FAILED] certificate verify failed"))
        self.assertIn("certificado do GitHub", str(a._sem_conexao(erro)))
        self.assertIn("sem conexão", str(a._sem_conexao(urllib.error.URLError("timed out"))))

    def test_certifi_vai_para_o_exe(self):
        raiz = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        with open(os.path.join(raiz, "requirements.txt"), encoding="utf-8") as f:
            self.assertIn("certifi==", f.read())
        with open(os.path.join(raiz, "atualizacao.bat"), encoding="utf-8") as f:
            self.assertIn("--collect-data certifi", f.read())
        workflow = os.path.join(raiz, "..", "..", ".github", "workflows", "testes-pc.yml")
        if os.path.exists(workflow):
            with open(workflow, encoding="utf-8") as f:
                self.assertIn("--collect-data certifi", f.read())


class ScriptTests(unittest.TestCase):
    def test_script_espera_extrai_e_reabre(self):
        texto = a.script_instalacao(r"C:\Temp\nova.zip", r"C:\Programas\Lista d'tarefas", 4242)
        self.assertIn("Wait-Process -Id 4242", texto)
        self.assertIn("Expand-Archive -LiteralPath 'C:\\Temp\\nova.zip'", texto)
        self.assertIn("'C:\\Programas\\Lista d''tarefas'", texto)  # aspas simples escapadas
        self.assertIn("Start-Process", texto)
        self.assertIn("Lista de tarefas.exe", texto)

    def test_fora_do_exe_nao_instala(self):
        self.assertFalse(a.instalacao_possivel())
        with self.assertRaises(a.ErroAtualizacao):
            a.iniciar_instalacao("x.zip")


if __name__ == "__main__":
    unittest.main()


def setUpModule():
    # Coleta agora, na linha principal, o lixo dos testes de interface anteriores (fontes e imagens do Tk). Se a
    # coleta acontecesse dentro da linha do servidor HTTP, o Tk pediria a linha principal, que está esperando a
    # resposta desse mesmo servidor: os dois ficavam parados até estourar o tempo (falha intermitente).
    import gc
    gc.collect()
