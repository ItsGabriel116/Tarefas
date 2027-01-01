"""Fontes do programa: Roboto (texto) e Roboto Mono (código de pareamento e IP), com reserva se faltar arquivo."""
import os
import tempfile
import unittest
from unittest import mock

import fontes_app

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PASTA_FONTES = os.path.join(RAIZ, "fontes")


class ArquivosDeFonteTests(unittest.TestCase):
    def test_os_arquivos_de_fonte_estao_no_pacote(self):
        for nome in fontes_app.ARQUIVOS_ROBOTO + fontes_app.ARQUIVOS_MONO:
            caminho = os.path.join(PASTA_FONTES, nome)
            self.assertTrue(os.path.isfile(caminho), f"falta {nome}")
            self.assertGreater(os.path.getsize(caminho), 50_000, nome)
            with open(caminho, "rb") as f:
                self.assertEqual(f.read(4), b"\x00\x01\x00\x00", f"{nome} não é um TrueType estático")

    def test_licencas_das_fontes_acompanham_o_pacote(self):
        for licenca in ("OFL.txt", "OFL-RobotoMono.txt"):
            with open(os.path.join(PASTA_FONTES, licenca), "r", encoding="utf-8") as f:
                self.assertIn("SIL Open Font License", f.read(), licenca)


class CarregamentoTests(unittest.TestCase):
    def setUp(self):
        try:
            import customtkinter  # noqa: F401
        except ImportError as erro:
            self.skipTest(f"customtkinter indisponível: {erro}")

    def tearDown(self):
        fontes_app.carregar_fontes()  # deixa o estado global como o programa o deixaria

    def test_carregamento_normal_registra_roboto_e_roboto_mono(self):
        fontes_app.carregar_fontes()
        self.assertEqual(fontes_app.STATUS_FONTES["erros"], [], "alguma fonte não carregou: veja o log.txt")
        self.assertEqual(fontes_app.familia_mono(), "Roboto Mono")

    def test_carregar_duas_vezes_nao_duplica_entradas(self):
        fontes_app.carregar_fontes()
        primeira = list(fontes_app.STATUS_FONTES["carregadas"]) + list(fontes_app.STATUS_FONTES["fallback_windows"])
        fontes_app.carregar_fontes()
        segunda = list(fontes_app.STATUS_FONTES["carregadas"]) + list(fontes_app.STATUS_FONTES["fallback_windows"])
        self.assertEqual(sorted(primeira), sorted(segunda))

    def test_sem_a_roboto_mono_cai_na_fonte_reserva_e_avisa(self):
        with tempfile.TemporaryDirectory() as base:
            pasta = os.path.join(base, "fontes")
            os.makedirs(pasta)
            for nome in fontes_app.ARQUIVOS_ROBOTO:  # só a Roboto comum: o arquivo da Mono "sumiu"
                with open(os.path.join(PASTA_FONTES, nome), "rb") as origem, open(os.path.join(pasta, nome), "wb") as destino:
                    destino.write(origem.read())
            with mock.patch.object(fontes_app, "_pasta_base", return_value=base):
                fontes_app.carregar_fontes()
            self.assertEqual(fontes_app.familia_mono(), fontes_app.FAMILIA_MONO_RESERVA)
            self.assertNotEqual(fontes_app.familia_mono(), "Roboto Mono")
            self.assertTrue(any("Roboto Mono" in e for e in fontes_app.STATUS_FONTES["erros"]))


if __name__ == "__main__":
    unittest.main()
