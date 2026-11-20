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

    def _notificador(self, pendentes=()):
        servico = mock.MagicMock()
        servico.cancel = mock.AsyncMock()
        servico.schedule_notification = mock.AsyncMock()
        servico.get_pending_notifications = mock.AsyncMock(return_value=[{"id": i} for i in pendentes])
        falso = mock.MagicMock(FletAndroidNotifications=mock.MagicMock(return_value=servico))
        with mock.patch.dict("sys.modules", {"flet_android_notifications": falso}):
            n = notificacoes.Notificador(mock.MagicMock(services=[]))
        return n, servico

    def test_reagenda_so_o_que_muda(self):
        n, servico = self._notificador(pendentes=[4101, 5003, 9999])  # 9999 não é deste app
        self.assertTrue(n.disponivel)
        quando = datetime.now() + timedelta(hours=1)
        planos = [(4100, quando, "Tarefas", "Falta 1 tarefa", [])]
        self.assertTrue(asyncio.run(n.reagendar(planos)))
        # primeira vez: limpa só o que era deste app e ficou de uma execução anterior
        self.assertEqual(sorted(c.args[0] for c in servico.cancel.await_args_list), [4101, 5003])
        self.assertTrue(asyncio.run(n.reagendar(planos)))  # igual: não refaz
        self.assertEqual(servico.schedule_notification.await_count, 1)
        args = servico.schedule_notification.await_args
        self.assertIsNotNone(args.args[3].tzinfo)  # vai com fuso: o instante não depende do fuso do Python
        self.assertEqual(args.kwargs["channel_id"], "lembretes")
        lembrete = (5000, quando + timedelta(minutes=5), "Tarefas", "Lembrete: Remédio", [])
        asyncio.run(n.reagendar(planos + [lembrete]))  # entrou um: só ele é agendado
        self.assertEqual(servico.schedule_notification.await_count, 2)
        servico.cancel.reset_mock()
        asyncio.run(n.reagendar([lembrete]))  # saiu um que ainda não tocou: é cancelado
        self.assertEqual([c.args[0] for c in servico.cancel.await_args_list], [4100])

    def test_o_que_ja_tocou_nao_e_cancelado(self):
        n, servico = self._notificador()
        tocou = (5000, datetime.now() - timedelta(minutes=1), "Tarefas", "Lembrete: X", [])
        n._agendados = {5000: (tocou[1], notificacoes._sig(tocou))}
        asyncio.run(n.reagendar([]))
        servico.cancel.assert_not_awaited()  # continua na tela do celular

    def test_lembretes_das_tarefas_e_foco(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        m = dados.Dados(os.path.join(tmp.name, "dados.json"))
        m.adicionar_tarefa("Remédio", "diaria", "facil", lembrete="23:59")
        m.adicionar_tarefa("Comer besteira", "outra", "facil", evitar=True, lembrete="23:58")
        agora = datetime.now().replace(hour=0, minute=1)
        planos = notificacoes.planejar_tarefas(m, agora)
        self.assertEqual(len(planos), 2 * notificacoes.DIAS)  # um por dia para cada
        textos = {p[3] for p in planos}
        self.assertEqual(textos, {"Lembrete: Remédio", "Hora de evitar: Comer besteira"})
        self.assertEqual(len({p[0] for p in planos}), len(planos))  # ids diferentes
        self.assertTrue(all(notificacoes.ids_reservados(p[0]) for p in planos))
        fim = (datetime.now() + timedelta(minutes=25)).isoformat()
        self.assertEqual(notificacoes.plano_foco({"nome": "Estudar", "fim": fim})[0][0], notificacoes.ID_FOCO)
        self.assertEqual(notificacoes.plano_foco({"nome": "x", "fim": "2000-01-01T00:00:00"}), [])

if __name__ == "__main__":
    unittest.main()
