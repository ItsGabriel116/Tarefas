"""Conferências de manutenção: versão em um só lugar, manifesto do pacote e log com rotação."""
import logging
import logging.handlers
import os
import re
import sys
import tempfile
import threading
import unittest

import gerar_manifesto
import versao

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _ler(nome):
    with open(os.path.join(RAIZ, nome), "r", encoding="utf-8") as f:
        return f.read()


class VersaoTests(unittest.TestCase):
    def test_formato_da_versao(self):
        self.assertRegex(versao.VERSAO_PC, r"^\d+\.\d+\.\d+$")

    def test_leia_me_acompanha_a_versao_do_programa(self):
        leia_me = _ler("LEIA-ME.md")
        titulo = leia_me.splitlines()[0]
        self.assertIn(f"PC {versao.VERSAO_PC}", titulo, "o título do LEIA-ME.md está com outra versão")
        primeira_secao = re.search(r"^## PC (\d+\.\d+\.\d+)", _ler("HISTORICO.md"), re.M)
        self.assertIsNotNone(primeira_secao, "o HISTORICO.md não tem seção de novidades da versão")
        self.assertEqual(primeira_secao.group(1), versao.VERSAO_PC,
                         "a seção mais recente do HISTORICO.md não é a da versão atual")
        self.assertIsNone(re.search(r"^## PC \d", leia_me, re.M), "as novidades ficam no HISTORICO.md, não no LEIA-ME.md")

    def test_o_programa_mostra_a_versao_do_arquivo_versao_py(self):
        try:
            import ui_base
        except ImportError as erro:  # sem customtkinter/Pillow neste ambiente
            self.skipTest(f"interface indisponível: {erro}")
        self.assertEqual(ui_base.VERSAO, versao.VERSAO_PC)

    def test_o_atualizador_le_a_versao_do_mesmo_arquivo(self):
        # o atualizar.ps1 procura exatamente este padrão em versao.py; se o formato mudar, o aviso some em silêncio
        self.assertRegex(_ler("versao.py"), r'VERSAO_PC\s*=\s*"([^"]+)"')
        self.assertIn(r'VERSAO_PC\s*=\s*"([^"]+)"', _ler("atualizar.ps1"))


class ManifestoTests(unittest.TestCase):
    def test_manifesto_esta_em_dia(self):
        atual = _ler("MANIFESTO.txt")
        esperado = gerar_manifesto.conteudo(RAIZ)
        self.assertEqual(atual, esperado, "MANIFESTO.txt desatualizado: rode  python gerar_manifesto.py")

    def test_hashes_do_manifesto_estao_em_dia(self):
        self.assertEqual(_ler("MANIFESTO.sha256"), gerar_manifesto.conteudo_hashes(RAIZ),
                         "MANIFESTO.sha256 desatualizado: rode  python gerar_manifesto.py")
        self.assertEqual(gerar_manifesto.verificar_hashes(RAIZ), [])

    def test_hashes_cobrem_todos_os_arquivos_do_manifesto(self):
        caminhos = {l.partition("  ")[2] for l in _ler("MANIFESTO.sha256").splitlines() if l and not l.startswith("#")}
        self.assertEqual(caminhos, set(gerar_manifesto.listar(RAIZ)) | {"MANIFESTO.txt"})

    def test_arquivo_corrompido_ou_faltando_e_detectado(self):
        with tempfile.TemporaryDirectory() as raiz:
            for rel, texto in (("main.py", "print(1)"), ("LEIA-ME.md", "oi")):
                with open(os.path.join(raiz, rel), "w", encoding="utf-8", newline="\n") as f:
                    f.write(texto)
            with open(os.path.join(raiz, "MANIFESTO.txt"), "w", encoding="utf-8", newline="\n") as f:
                f.write(gerar_manifesto.conteudo(raiz))
            hashes = gerar_manifesto.conteudo_hashes(raiz)
            self.assertEqual(gerar_manifesto.verificar_hashes(raiz, hashes), [])
            with open(os.path.join(raiz, "main.py"), "w", encoding="utf-8", newline="\n") as f:
                f.write("print(2)")  # mesmo tamanho, conteúdo diferente
            self.assertEqual(gerar_manifesto.verificar_hashes(raiz, hashes), ["não confere: main.py"])
            os.remove(os.path.join(raiz, "LEIA-ME.md"))
            self.assertIn("falta LEIA-ME.md", gerar_manifesto.verificar_hashes(raiz, hashes))
            self.assertEqual(gerar_manifesto.verificar_hashes(raiz, ""), ["MANIFESTO.sha256 vazio"])

    def test_atualizador_confere_o_sha256(self):
        ps1 = _ler("atualizar.ps1")
        self.assertIn("MANIFESTO.sha256", ps1)
        self.assertIn("Get-FileHash", ps1)

    def test_todos_os_arquivos_do_manifesto_existem(self):
        for rel in gerar_manifesto.listar(RAIZ):
            self.assertTrue(os.path.isfile(os.path.join(RAIZ, *rel.split("/"))), rel)

    def test_manifesto_nao_inclui_dados_do_usuario(self):
        for rel in gerar_manifesto.listar(RAIZ):
            nome = os.path.basename(rel)
            self.assertFalse(nome.startswith(("dados.json", "dados.eventos", "dados.antes-")), rel)
            self.assertNotIn(nome, ("log.txt", "wifi_sync.json", "MANIFESTO.txt"))
            self.assertFalse(rel.startswith(("imagens/", "dist/", "build/", ".venv-build/")), rel)

    def test_manifesto_lista_o_essencial(self):
        lista = gerar_manifesto.listar(RAIZ)
        for obrigatorio in ("main.py", "app.py", "versao.py", "atualizar.ps1", "atualizacao.bat", "requirements.txt"):
            self.assertIn(obrigatorio, lista)

    def test_geracao_ignora_dados_pycache_e_pastas_alheias(self):
        with tempfile.TemporaryDirectory() as raiz:
            def criar(rel, texto="x"):
                caminho = os.path.join(raiz, *rel.split("/"))
                os.makedirs(os.path.dirname(caminho), exist_ok=True)
                with open(caminho, "w", encoding="utf-8") as f:
                    f.write(texto)
            for rel in ("main.py", "LEIA-ME.md", "icone.ico", "testes/test_a.py", "fontes/Roboto.ttf"):
                criar(rel)
            for rel in ("dados.json", "dados.eventos.jsonl", "log.txt", "log.txt.1", "MANIFESTO.txt", "wifi_sync.json",
                        "imagens/foto.png", "dist/app.exe", "__pycache__/x.pyc", "testes/__pycache__/y.pyc", "arquivo.dat"):
                criar(rel)
            self.assertEqual(gerar_manifesto.listar(raiz),
                             ["fontes/Roboto.ttf", "icone.ico", "LEIA-ME.md", "main.py", "testes/test_a.py"])


class LogTests(unittest.TestCase):
    def setUp(self):
        try:
            import ui_base
        except ImportError as erro:
            self.skipTest(f"interface indisponível: {erro}")
        self.ui_base = ui_base
        self.tmp = tempfile.TemporaryDirectory()
        self._ganchos = (sys.excepthook, getattr(threading, "excepthook", None))
        self._nivel = logging.getLogger().level

    def tearDown(self):
        sys.excepthook = self._ganchos[0]
        if self._ganchos[1] is not None:
            threading.excepthook = self._ganchos[1]
        raiz = logging.getLogger()
        raiz.setLevel(self._nivel)
        for h in list(raiz.handlers):
            if isinstance(h, logging.FileHandler) and os.path.abspath(h.baseFilename).startswith(os.path.abspath(self.tmp.name)):
                raiz.removeHandler(h)
                h.close()
        self.tmp.cleanup()

    def _handler(self):
        caminho = os.path.abspath(os.path.join(self.tmp.name, "log.txt"))
        achados = [h for h in logging.getLogger().handlers
                   if isinstance(h, logging.FileHandler) and os.path.abspath(h.baseFilename) == caminho]
        self.assertEqual(len(achados), 1)
        return achados[0]

    def test_log_usa_rotacao(self):
        self.ui_base.configurar_log(self.tmp.name)
        handler = self._handler()
        self.assertIsInstance(handler, logging.handlers.RotatingFileHandler)
        self.assertGreater(handler.maxBytes, 0)
        self.assertGreaterEqual(handler.backupCount, 1)

    def test_configurar_duas_vezes_nao_duplica_o_handler(self):
        self.ui_base.configurar_log(self.tmp.name)
        self.ui_base.configurar_log(self.tmp.name)
        self._handler()  # falha se houver mais de um

    def test_o_arquivo_do_log_nunca_passa_do_limite(self):
        self.ui_base.configurar_log(self.tmp.name)
        handler = self._handler()
        handler.maxBytes = 3000  # limite pequeno só para o teste
        for i in range(200):
            logging.info("linha de teste número %s com algum texto para ocupar espaço", i)
        caminho = os.path.join(self.tmp.name, "log.txt")
        self.assertLessEqual(os.path.getsize(caminho), 3000 + 300)
        self.assertTrue(os.path.exists(caminho + ".1"))
        self.assertFalse(os.path.exists(caminho + ".3"))  # só guarda os backups configurados


if __name__ == "__main__":
    unittest.main()
