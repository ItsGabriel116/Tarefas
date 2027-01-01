"""Moeda e etiquetas guardadas no disco (icone.imagem_em_cache) e abas montadas em segundo plano."""
import os
import tempfile
import time
import unittest
from unittest import mock

import icone


class ImagemEmCacheTests(unittest.TestCase):
    def setUp(self):
        self.pasta = tempfile.mkdtemp()
        self._troca = mock.patch.object(icone, "_PASTA_CACHE", self.pasta)
        self._troca.start()

    def tearDown(self):
        self._troca.stop()

    def test_segunda_vez_le_do_disco_igual_sem_desenhar(self):
        chamadas = []

        def gerar():
            chamadas.append(1)
            return icone._desenhar_moeda_grande().resize((40, 40))
        primeira = icone.imagem_em_cache(("teste", 40), gerar)
        segunda = icone.imagem_em_cache(("teste", 40), gerar)
        self.assertEqual(len(chamadas), 1)
        self.assertEqual(primeira.tobytes(), segunda.tobytes())
        self.assertEqual(len(os.listdir(self.pasta)), 1)

    def test_arquivo_estragado_e_redesenhado(self):
        icone.imagem_em_cache(("x",), lambda: icone._desenhar_moeda_grande().resize((8, 8)))
        (nome,) = os.listdir(self.pasta)
        with open(os.path.join(self.pasta, nome), "wb") as f:
            f.write(b"lixo")
        img = icone.imagem_em_cache(("x",), lambda: icone._desenhar_moeda_grande().resize((8, 8)))
        self.assertEqual(img.size, (8, 8))

    def test_moeda_devolve_copias_independentes(self):
        icone._MOEDAS.clear()
        a, b = icone.desenhar_moeda(24), icone.desenhar_moeda(24)
        a.putpixel((12, 12), (1, 2, 3, 4))
        self.assertNotEqual(b.getpixel((12, 12)), (1, 2, 3, 4))
        self.assertEqual(a.size, (24, 24))


try:
    import ui_base  # noqa: F401
except ImportError as erro:
    ui_base = None


@unittest.skipIf(ui_base is None, "interface indisponível")
class AbasEmSegundoPlanoTests(unittest.TestCase):
    def setUp(self):
        self.pasta = tempfile.mkdtemp()
        self._amb = mock.patch.dict(os.environ, {"LISTA_TAREFAS_DATA_DIR": self.pasta, "LISTA_TAREFAS_SEM_REDE": "1"})
        self._amb.start()

    def tearDown(self):
        try:
            self.app.destroy()
        except Exception:
            pass
        self.app = None
        import gc
        gc.collect()  # o lixo do Tk morre aqui, na linha principal (ver setUpModule dos testes de rede)
        self._amb.stop()

    def test_monta_as_outras_abas_so_com_o_usuario_parado(self):
        from app import App
        try:
            self.app = app = App()
        except Exception as erro:
            self.skipTest(str(erro))
        app.withdraw()
        app.update()
        self.assertEqual(app._abas_montadas, {"Tarefas"})
        app._ultima_interacao = time.perf_counter()  # usuário mexendo agora: não monta
        app._aquecer_proxima_aba()
        self.assertEqual(app._abas_montadas, {"Tarefas"})
        self.assertIsNotNone(app._aquecer_job)  # tenta de novo depois
        app._ultima_interacao = 0
        for _ in range(10):
            app._aquecer_proxima_aba()
            while app._rec_gerador is not None:  # recompensas montam em lotes
                app._continuar_render_rec(orcamento=1.0)
        self.assertEqual(app._abas_montadas, app._abas_visiveis)
        self.assertEqual(app.abas.get(), "Tarefas")  # a aba na tela não mudou


if __name__ == "__main__":
    unittest.main()
