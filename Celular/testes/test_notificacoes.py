"""Lembrete diário por notificação: o plano dos 7 dias (puro) e o agendador sem o plugin."""
import asyncio
import os
import tempfile
import unittest
from datetime import datetime, timedelta
from unittest import mock

import dados
import notificacoes


class PlanejarTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.m = dados.Dados(os.path.join(self.tmp.name, "dados.json"))
        hoje = datetime.now().date()
        self.manha = datetime(hoje.year, hoje.month, hoje.day, 8)
        self.noite = datetime(hoje.year, hoje.month, hoje.day, 22)

    def tearDown(self):
        self.tmp.cleanup()

    def test_sem_recorrentes_nao_agenda_nada(self):
        self.m.adicionar_tarefa("Ler", "outra", "facil")
        self.assertEqual(notificacoes.planejar(self.m, self.manha), [])

    def test_hoje_diz_quantas_faltam_e_os_proximos_dias_lembram(self):
        self.m.adicionar_tarefa("Varrer", "diaria", "facil")
        self.m.adicionar_tarefa("Lavar", "diaria", "facil")
        planos = notificacoes.planejar(self.m, self.manha, hora=19)
        self.assertEqual(len(planos), 7)
        id_, quando, _, texto, acoes = planos[0]
        self.assertEqual(acoes, [])  # nada aguardando resgate: sem botão
        self.assertEqual((id_, quando), (notificacoes.PRIMEIRO_ID, self.manha.replace(hour=19)))
        self.assertIn("Faltam 2 tarefas recorrentes hoje", texto)
        self.assertEqual([p[0] for p in planos], list(range(notificacoes.PRIMEIRO_ID, notificacoes.PRIMEIRO_ID + 7)))
        self.assertIn("2 tarefas recorrentes para hoje", planos[1][3])
        self.assertEqual(planos[6][1].date(), self.manha.date() + timedelta(days=6))

    def test_tudo_feito_hoje_nao_avisa_hoje(self):
        self.m.adicionar_tarefa("Varrer", "diaria", "facil")
        t = self.m.d["tarefas"][0]
        self.m.alternar_tarefa(t["id"])
        if t.get("resgate_pendente"):
            self.m.resgatar_tarefa(t["id"])
        planos = notificacoes.planejar(self.m, self.manha)
        self.assertNotIn(notificacoes.PRIMEIRO_ID, [p[0] for p in planos])
        self.assertEqual(len(planos), 6)

    def test_aguardando_resgate_avisa(self):
        self.m.adicionar_tarefa("Ler", "outra", "facil")
        self.m.alternar_tarefa(self.m.d["tarefas"][0]["id"])
        if not self.m.quantas_aguardando_resgate():
            self.skipTest("este núcleo credita na hora")
        planos = notificacoes.planejar(self.m, self.manha)
        self.assertIn("1 tarefa aguardando resgate", planos[0][3])
        self.assertEqual(planos[0][4], [notificacoes.ACAO_RESGATAR])  # botão "Resgatar tudo"

    def test_depois_da_hora_comeca_amanha(self):
        self.m.adicionar_tarefa("Varrer", "diaria", "facil")
        planos = notificacoes.planejar(self.m, self.noite, hora=19)
        self.assertEqual(planos[0][0], notificacoes.PRIMEIRO_ID + 1)
        self.assertEqual(len(planos), 6)

    def test_dias_da_semana_escolhidos(self):
        amanha = (self.manha + timedelta(days=1)).weekday()
        self.m.adicionar_tarefa("Academia", "diaria", "media", dias=[amanha])
        planos = notificacoes.planejar(self.m, self.manha)
        self.assertEqual([p[1].weekday() for p in planos], [amanha])


class AcaoTests(unittest.TestCase):
    def test_acao_tocada(self):
        self.assertEqual(notificacoes.acao_tocada(mock.MagicMock(data='{"action_id": "resgatar"}')), "resgatar")
        self.assertEqual(notificacoes.acao_tocada(mock.MagicMock(data='{"action_id": ""}')), "")
        self.assertEqual(notificacoes.acao_tocada(mock.MagicMock(data="lixo")), "")


class NotificadorTests(unittest.TestCase):
    def test_sem_plugin_fica_indisponivel_e_nao_quebra(self):
        with mock.patch.dict("sys.modules", {"flet_android_notifications": None}):
            n = notificacoes.Notificador(mock.MagicMock(services=[]))
        self.assertFalse(n.disponivel)
        self.assertFalse(asyncio.run(n.pedir_permissao()))
        self.assertFalse(asyncio.run(n.reagendar([])))

    def test_reagenda_so_quando_muda(self):
        servico = mock.MagicMock()
        servico.cancel = mock.AsyncMock()
        servico.schedule_notification = mock.AsyncMock()
        falso = mock.MagicMock(FletAndroidNotifications=mock.MagicMock(return_value=servico))
        with mock.patch.dict("sys.modules", {"flet_android_notifications": falso}):
            n = notificacoes.Notificador(mock.MagicMock(services=[]))
        self.assertTrue(n.disponivel)
        quando = datetime.now() + timedelta(hours=1)
        planos = [(4100, quando, "Lista de tarefas", "Faltam 1 tarefa")]
        self.assertTrue(asyncio.run(n.reagendar(planos)))
        self.assertTrue(asyncio.run(n.reagendar(planos)))  # igual: não refaz
        self.assertEqual(servico.schedule_notification.await_count, 1)
        self.assertEqual(servico.cancel.await_count, notificacoes.DIAS)
        args = servico.schedule_notification.await_args
        self.assertIsNotNone(args.args[3].tzinfo)  # vai com fuso: o instante não depende do fuso do Python
        self.assertEqual(args.kwargs["channel_id"], "lembretes")
        asyncio.run(n.reagendar([]))  # desligado: só cancela
        self.assertEqual(servico.schedule_notification.await_count, 1)
        self.assertEqual(servico.cancel.await_count, 2 * notificacoes.DIAS)


if __name__ == "__main__":
    unittest.main()
