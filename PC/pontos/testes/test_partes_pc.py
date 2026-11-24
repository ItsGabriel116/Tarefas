"""Atualização em partes: divisão da pasta do .exe, manifesto, partes que mudaram e o plano de download."""
import hashlib
import http.server
import os
import sys
import tempfile
import threading
import unittest
import zipfile

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import atualizador_pc as a  # noqa: E402
import partes_pc  # noqa: E402


def _escrever(pasta, rel, conteudo):
    caminho = os.path.join(pasta, *rel.split("/"))
    os.makedirs(os.path.dirname(caminho), exist_ok=True)
    with open(caminho, "wb") as f:
        f.write(conteudo)


ARQUIVOS = {
    "Lista de tarefas.exe": b"exe v1" * 1000,
    "_internal/python312.dll": os.urandom(40000),
    "_internal/base_library.zip": os.urandom(20000),
    "_internal/PIL/_imaging.pyd": os.urandom(30000),
    "_internal/customtkinter/assets/x.json": b"{}",
    "_internal/_tcl_data/init.tcl": b"tcl" * 3000,
    "_internal/fontes/Roboto.ttf": os.urandom(5000),
    "_internal/certifi/cacert.pem": b"pem" * 3000,
}


class PartesTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.pasta = os.path.join(self.tmp.name, "Lista de tarefas")
        for rel, conteudo in ARQUIVOS.items():
            _escrever(self.pasta, rel, conteudo)

    def tearDown(self):
        self.tmp.cleanup()

    def test_cada_arquivo_numa_parte(self):
        self.assertEqual(partes_pc.parte_do_arquivo("Lista de tarefas.exe"), "programa")
        self.assertEqual(partes_pc.parte_do_arquivo("_internal/fontes/Roboto.ttf"), "programa")
        self.assertEqual(partes_pc.parte_do_arquivo("_internal/python312.dll"), "python")
        self.assertEqual(partes_pc.parte_do_arquivo("_internal/base_library.zip"), "programa")
        self.assertEqual(partes_pc.parte_do_arquivo("_internal/PIL/_imaging.pyd"), "imagens")
        self.assertEqual(partes_pc.parte_do_arquivo("_internal/tcl86t.dll"), "tk")
        self.assertEqual(partes_pc.parte_do_arquivo("_internal/_tcl_data/init.tcl"), "tk")
        self.assertEqual(partes_pc.parte_do_arquivo("_internal/customtkinter/a.py"), "customtkinter")
        self.assertEqual(partes_pc.parte_do_arquivo("_internal/certifi/cacert.pem"), "outros")

    def test_gera_partes_e_so_a_que_mudou_precisa_baixar(self):
        saida = os.path.join(self.tmp.name, "release")
        m = partes_pc.gerar(self.pasta, saida, "1.9.0")
        self.assertTrue(partes_pc.manifesto_valido(m))
        self.assertTrue(os.path.exists(os.path.join(self.pasta, partes_pc.NOME_MANIFESTO)))
        self.assertTrue(os.path.exists(os.path.join(saida, partes_pc.nome_ativo_manifesto("1.9.0"))))
        self.assertEqual(sorted(m["partes"]), ["customtkinter", "imagens", "outros", "programa", "python", "tk"])
        with zipfile.ZipFile(os.path.join(saida, m["partes"]["programa"]["ativo"])) as z:
            self.assertEqual(sorted(z.namelist()),
                             ["Lista de tarefas.exe", "_internal/base_library.zip", "_internal/fontes/Roboto.ttf"])
        self.assertEqual(partes_pc.partes_necessarias(self.pasta, m), [])
        _escrever(self.pasta, "Lista de tarefas.exe", b"exe velho")
        os.remove(os.path.join(self.pasta, "_internal", "certifi", "cacert.pem"))
        self.assertEqual(partes_pc.partes_necessarias(self.pasta, m), ["outros", "programa"])

    def test_manifesto_estranho_nao_vale(self):
        self.assertFalse(partes_pc.manifesto_valido({}))
        self.assertFalse(partes_pc.manifesto_valido({"formato": 1, "arquivos": {"a": {"parte": "x"}}, "partes": {}}))
        self.assertFalse(partes_pc.manifesto_valido([]))


class _Servidor(http.server.BaseHTTPRequestHandler):
    conteudos = {}  # id do ativo -> bytes
    pedidos = []

    def log_message(self, *args):
        pass

    def do_GET(self):
        if self.path.startswith("/repos/d/r/releases/assets/"):
            id_ = int(self.path.rsplit("/", 1)[1])
            self.pedidos.append(id_)
            corpo = self.conteudos.get(id_)
            if corpo is None:
                self.send_response(404)
                self.end_headers()
                return
            self.send_response(200)
            self.send_header("Content-Length", str(len(corpo)))
            self.end_headers()
            self.wfile.write(corpo)
        else:
            self.send_response(404)
            self.end_headers()


class PlanoTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.servidor = http.server.HTTPServer(("127.0.0.1", 0), _Servidor)
        threading.Thread(target=cls.servidor.serve_forever, daemon=True).start()
        cls.api = f"http://127.0.0.1:{cls.servidor.server_port}"

    @classmethod
    def tearDownClass(cls):
        cls.servidor.shutdown()
        cls.servidor.server_close()

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        _Servidor.conteudos, _Servidor.pedidos = {}, []
        # versão nova publicada (pasta "nova") e a instalada (igual, menos o .exe)
        self.nova = os.path.join(self.tmp.name, "nova")
        self.instalada = os.path.join(self.tmp.name, "instalada")
        for rel, conteudo in ARQUIVOS.items():
            _escrever(self.nova, rel, conteudo)
            _escrever(self.instalada, rel, b"exe velho" if rel.endswith(".exe") else conteudo)
        saida = os.path.join(self.tmp.name, "release")
        partes_pc.gerar(self.nova, saida, "1.9.0")
        ativos = []
        for i, nome in enumerate(sorted(os.listdir(saida)), start=10):
            with open(os.path.join(saida, nome), "rb") as f:
                corpo = f.read()
            _Servidor.conteudos[i] = corpo
            ativos.append({"id": i, "name": nome, "size": len(corpo),
                           "digest": "sha256:" + hashlib.sha256(corpo).hexdigest()})
        inteiro = os.urandom(400000)  # o zip inteiro (maior que as partes)
        _Servidor.conteudos[1] = inteiro
        ativos.append({"id": 1, "name": "lista-de-tarefas-pc-v1.9.0-windows.zip", "size": len(inteiro),
                       "digest": "sha256:" + hashlib.sha256(inteiro).hexdigest()})
        self.info = a.escolher_release([{"tag_name": "pc-v1.9.0", "assets": ativos}])

    def tearDown(self):
        self.tmp.cleanup()

    def test_baixa_so_a_parte_do_programa(self):
        self.assertIn("manifesto", self.info)
        self.assertEqual(len(self.info["ativos_partes"]), 6)
        destino = os.path.join(self.tmp.name, "baixados")
        os.makedirs(destino)
        passos = []
        zips = a.baixar_atualizacao("d/r", "tok", self.info, destino, self.instalada, lambda f, t: passos.append((f, t)),
                                    api=self.api)
        self.assertEqual([os.path.basename(z) for z in zips], ["lista-de-tarefas-pc-v1.9.0-parte-programa.zip"])
        self.assertEqual(passos[-1][0], passos[-1][1])
        self.assertNotIn(1, _Servidor.pedidos)  # o zip inteiro não foi baixado
        script = a.script_instalacao(zips, r"C:\Programa", 42)
        self.assertEqual(script.count("Expand-Archive"), 1)

    def test_sem_pasta_ou_sem_manifesto_baixa_o_inteiro(self):
        self.assertEqual(a.planejar("d/r", "tok", self.info, None, api=self.api), [self.info])
        sem = dict(self.info)
        sem.pop("manifesto")
        self.assertEqual(a.planejar("d/r", "tok", sem, self.instalada, api=self.api), [sem])

    def test_parte_com_hash_diferente_volta_para_o_inteiro(self):
        nome = "lista-de-tarefas-pc-v1.9.0-parte-programa.zip"
        self.info["ativos_partes"][nome] = dict(self.info["ativos_partes"][nome], sha256="0" * 64)
        self.assertEqual(a.planejar("d/r", "tok", self.info, self.instalada, api=self.api), [self.info])

    def test_manifesto_corrompido_volta_para_o_inteiro(self):
        mid = self.info["manifesto"]["asset_id"]
        _Servidor.conteudos[mid] = b"nao e json"
        self.info["manifesto"]["sha256"] = hashlib.sha256(b"nao e json").hexdigest()
        self.info["manifesto"]["tamanho"] = len(b"nao e json")
        self.assertEqual(a.planejar("d/r", "tok", self.info, self.instalada, api=self.api), [self.info])

    def test_quando_quase_tudo_mudou_baixa_o_inteiro(self):
        self.info["tamanho"] = 10  # zip inteiro "pequeno": as partes passam de 80% dele
        self.assertEqual(a.planejar("d/r", "tok", self.info, self.instalada, api=self.api), [self.info])

    def test_workflow_publica_as_partes(self):
        raiz = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        workflow = os.path.join(raiz, "..", "..", ".github", "workflows", "testes-pc.yml")
        if not os.path.exists(workflow):
            self.skipTest("sem o workflow")
        with open(workflow, encoding="utf-8") as f:
            texto = f.read()
        self.assertIn("python partes_pc.py", texto)
        self.assertIn("lista-de-tarefas-pc-v*-arquivos.json --draft", texto)  # o JSON das partes vai no Release
        self.assertIn("--exclude-module PIL._avif", texto)


if __name__ == "__main__":
    unittest.main()


def setUpModule():
    # Coleta agora, na linha principal, o lixo dos testes de interface anteriores (fontes e imagens do Tk). Se a
    # coleta acontecesse dentro da linha do servidor HTTP, o Tk pediria a linha principal, que está esperando a
    # resposta desse mesmo servidor: os dois ficavam parados até estourar o tempo (falha intermitente).
    import gc
    gc.collect()
