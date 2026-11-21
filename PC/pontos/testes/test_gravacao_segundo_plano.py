"""Gravação em segundo plano (dados_persistencia.GravadorDisco): o PC liga; o resultado no disco é o mesmo."""
import json
import os
import tempfile
import threading
import time
import unittest
from unittest import mock

import dados


def _ler(pasta):
    with open(os.path.join(pasta, "dados.json"), encoding="utf-8") as f:
        estado = json.load(f)
    with open(os.path.join(pasta, "dados.eventos.jsonl"), encoding="utf-8") as f:
        eventos = [json.loads(linha) for linha in f]
    return estado, eventos


class GravacaoEmSegundoPlanoTests(unittest.TestCase):
    def _usar(self, pasta, fundo):
        m = dados.Dados(os.path.join(pasta, "dados.json"))
        if fundo:
            m.gravar_em_segundo_plano()
        ids = [m.adicionar_tarefa(f"T{i}", "diaria", "facil")["id"] for i in range(3)]
        for id_ in ids:
            m.alternar_tarefa(id_)
            m.resgatar_tarefa(id_)
        m.alternar_tarefa(ids[0])
        self.assertTrue(m.esperar_disco())
        return m

    def test_mesmo_resultado_no_disco_que_gravando_na_hora(self):
        p1, p2 = tempfile.mkdtemp(), tempfile.mkdtemp()
        a, b = self._usar(p1, False), self._usar(p2, True)
        (est_a, ev_a), (est_b, ev_b) = _ler(p1), _ler(p2)
        self.assertEqual(len(ev_a), len(ev_b))
        self.assertEqual([e["tipo"] for e in ev_a], [e["tipo"] for e in ev_b])
        self.assertEqual(est_b["eventos_selo"]["tamanho"], os.path.getsize(os.path.join(p2, "dados.eventos.jsonl")))
        # reabre do disco: o selo confere e o saldo é o mesmo da memória
        reaberto = dados.Dados(os.path.join(p2, "dados.json"))
        self.assertEqual(reaberto.pontos, b.pontos)
        self.assertEqual(len(reaberto.d["eventos"]), len(b.d["eventos"]))
        self.assertIsNone(reaberto.aviso_recuperacao)

    def test_clique_nao_espera_o_disco_lento(self):
        pasta = tempfile.mkdtemp()
        m = dados.Dados(os.path.join(pasta, "dados.json"))
        m.gravar_em_segundo_plano()
        liberar = threading.Event()
        fsync_original = os.fsync

        def fsync_lento(fd):
            liberar.wait(5)
            return fsync_original(fd)
        with mock.patch("dados_persistencia.os.fsync", fsync_lento):
            inicio = time.perf_counter()
            m.adicionar_tarefa("Lenta", "diaria", "facil")
            self.assertLess(time.perf_counter() - inicio, 1.0)  # o disco está "travado", a ação não
            self.assertFalse(m.esperar_disco(0.05))
            liberar.set()
            self.assertTrue(m.esperar_disco())
        self.assertEqual(_ler(pasta)[0]["tarefas"][0]["nome"], "Lenta")

    def test_falha_de_gravacao_e_refeita_no_proximo_salvamento(self):
        pasta = tempfile.mkdtemp()
        m = dados.Dados(os.path.join(pasta, "dados.json"))
        m.gravar_em_segundo_plano()
        a = m.adicionar_tarefa("A", "diaria", "facil")["id"]
        b = m.adicionar_tarefa("B", "diaria", "facil")["id"]
        m.alternar_tarefa(a)
        m.resgatar_tarefa(a)
        m.esperar_disco()
        with mock.patch.object(dados.Dados, "_acrescentar_no_arquivo", side_effect=OSError("disco cheio")):
            with self.assertLogs(level="ERROR"):
                m.alternar_tarefa(b)
                m.resgatar_tarefa(b)  # o evento novo não chega ao arquivo
                m.esperar_disco()
        self.assertTrue(m._reescrever_eventos)
        m.adicionar_tarefa("C", "diaria", "facil")  # próximo salvamento: reescreve o arquivo inteiro da memória
        m.esperar_disco()
        _estado, eventos = _ler(pasta)
        self.assertEqual({e["id"] for e in eventos}, {e["id"] for e in m.d["eventos"]})
        reaberto = dados.Dados(os.path.join(pasta, "dados.json"))
        self.assertEqual(reaberto.pontos, m.pontos)
        self.assertIsNone(reaberto.aviso_recuperacao)

    def test_sem_ligar_grava_na_hora(self):
        pasta = tempfile.mkdtemp()
        m = dados.Dados(os.path.join(pasta, "dados.json"))
        m.adicionar_tarefa("Na hora", "diaria", "facil")
        self.assertEqual(_ler(pasta)[0]["tarefas"][0]["nome"], "Na hora")  # sem esperar nada


if __name__ == "__main__":
    unittest.main()
