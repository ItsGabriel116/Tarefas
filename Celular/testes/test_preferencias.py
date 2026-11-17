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


class LembreteResgateTests(unittest.TestCase):
    NOITE = datetime(2026, 11, 14, 20, 0)

    def test_lembra_a_noite_uma_vez_por_dia(self):
        texto = p.lembrete_resgate({}, 2, self.NOITE)
        self.assertIn("2 tarefas", texto)
        self.assertEqual(p.lembrete_resgate({"lembrete_resgate_dia": "2026-11-14"}, 2, self.NOITE), "")
        self.assertTrue(p.lembrete_resgate({"lembrete_resgate_dia": "2026-11-13"}, 1, self.NOITE))
        self.assertIn("1 tarefa marcada hoje ainda aguarda resgate", p.lembrete_resgate({}, 1, self.NOITE))

    def test_nao_lembra_de_dia_sem_pendencia_ou_desligado(self):
        self.assertEqual(p.lembrete_resgate({}, 2, datetime(2026, 11, 14, 15, 0)), "")
        self.assertEqual(p.lembrete_resgate({}, 0, self.NOITE), "")
        self.assertEqual(p.lembrete_resgate({"lembrete_resgate": False}, 2, self.NOITE), "")


class ResumoDesempenhoTests(unittest.TestCase):
    def test_sem_medidas(self):
        self.assertIsNone(p.resumo_desempenho([]))

    def test_tipico_pior_caso_e_por_tela(self):
        r = p.resumo_desempenho([("tarefas", 10, 30), ("tarefas", 12, 200), ("dados", 5, 20), ("xyz", 1, 1)])
        self.assertEqual(r["telas"], 4)
        self.assertEqual(r["montar"], (10, 12))
        self.assertEqual(r["enviar"], (30, 200))
        # nomes legíveis, das mais lentas (pior caso) para as mais rápidas
        self.assertEqual(r["por_tela"], [("Tarefas", 2, 212, 212), ("Dados", 1, 25, 25), ("Xyz", 1, 2, 2)])
