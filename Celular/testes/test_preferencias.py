import os
import tempfile
import unittest
from datetime import datetime, timedelta

import preferencias as p


class PreferenciasTests(unittest.TestCase):
    def test_ida_e_volta_e_arquivo_ruim(self):
        caminho = os.path.join(tempfile.mkdtemp(), "p.json")
        self.assertEqual(p.carregar(caminho), {})
        p.salvar(caminho, {"resgate_automatico": True})
        self.assertTrue(p.carregar(caminho)["resgate_automatico"])
        with open(caminho, "w", encoding="utf-8") as f:
            f.write("{quebrado")
        self.assertEqual(p.carregar(caminho), {})

    def test_aviso_so_depois_de_tres_dias(self):
        agora = datetime(2026, 10, 24, 12, 0)
        self.assertEqual(p.aviso_sinc_parada(None, agora), "")
        self.assertEqual(p.aviso_sinc_parada(agora - timedelta(days=2, hours=23), agora), "")
        self.assertIn("3 dias", p.aviso_sinc_parada(agora - timedelta(days=3), agora))
        self.assertIn("10 dias", p.aviso_sinc_parada(agora - timedelta(days=10, hours=1), agora))

    def test_momento_invalido(self):
        self.assertIsNone(p.ler_momento("lixo"))
        self.assertIsNone(p.ler_momento(None))
        self.assertEqual(p.ler_momento("2026-10-24T10:00:00").hour, 10)


if __name__ == "__main__":
    unittest.main()
