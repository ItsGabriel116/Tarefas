"""Horários com fuso: quem alterou por último, ordem dos eventos e dia de cada ação."""
import copy
import os
import tempfile
import unittest
from datetime import date, datetime, timedelta, timezone

import dados
import sync


class AgoraEInstanteTests(unittest.TestCase):
    def test_agora_tem_fuso_e_o_dia_local_nos_10_primeiros_caracteres(self):
        a = dados.agora()
        momento = datetime.fromisoformat(a)
        self.assertIsNotNone(momento.tzinfo)
        self.assertEqual(a[:10], date.today().isoformat())
        self.assertRegex(a, r"^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d\.\d{3}[+-]\d\d:\d\d$")

    def test_mesmo_momento_em_fusos_diferentes_tem_a_mesma_chave(self):
        self.assertEqual(dados.instante("2026-10-24T01:00:00.000-03:00"), dados.instante("2026-10-24T04:00:00.000+00:00"))
        self.assertEqual(dados.instante("2026-10-24T01:00:00.000-03:00"), dados.instante("2026-10-24T13:00:00.000+09:00"))

    def test_ordem_certa_onde_o_texto_ordenaria_errado(self):
        toquio = "2026-10-24T09:00:00.000+09:00"  # 00:00 UTC
        brasil = "2026-10-24T08:00:00.000-03:00"  # 11:00 UTC
        self.assertGreater(toquio, brasil)  # por texto, o de Tóquio pareceria o mais novo...
        self.assertLess(dados.instante(toquio), dados.instante(brasil))  # ...mas é 11 horas mais antigo

    def test_hora_antiga_sem_fuso_vale_como_hora_local_do_aparelho(self):
        agora_local = datetime.now().astimezone()
        naive = agora_local.replace(tzinfo=None).isoformat(timespec="milliseconds")
        self.assertEqual(dados.instante(naive), dados.instante(agora_local.isoformat(timespec="milliseconds")))

    def test_textos_estranhos_nao_quebram(self):
        self.assertEqual(dados.instante(""), "")
        self.assertEqual(dados.instante(None), "")
        self.assertEqual(dados.instante("não é data"), "não é data")
        self.assertTrue(dados.instante(dados.MUITO_ANTIGO) < dados.instante(dados.agora()))

    def test_fim_do_dia_fica_no_proprio_dia(self):
        ontem = date.today() - timedelta(days=1)
        f = dados.fim_do_dia(ontem)
        self.assertEqual(f[:10], ontem.isoformat())
        self.assertTrue(f[11:19] == "23:59:59")


def _modelo(pasta, nome):
    return dados.Dados(os.path.join(pasta, nome))


class SincronizacaoComFusosTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.a = _modelo(self.tmp.name, "a.json")
        self.a.adicionar_tarefa("Ler", "outra", "facil")
        self.b = _modelo(self.tmp.name, "b.json")
        self.b.d = sync.novo_aparelho_a_partir_de(self.a.d)

    def tearDown(self):
        self.tmp.cleanup()

    def test_a_edicao_mais_recente_vence_mesmo_com_fusos_diferentes(self):
        ta, tb = self.a.d["tarefas"][0], self.b.d["tarefas"][0]
        # A (Brasil) editou às 23:00 local = 02:00 UTC do dia 25. B (Tóquio) editou às 11:00 local do dia 24 =
        # 02:00 UTC do dia 24, ou seja, um dia ANTES. Por texto, o B ("…-24T11…") também seria menor: o caso difícil
        # é o inverso, então o B usa o dia 25 no relógio dele, que em texto é maior, mas no tempo real é anterior.
        ta["nome"], ta["modificado_em"] = "Nome do A", "2026-10-24T23:00:00.000-03:00"
        tb["nome"], tb["modificado_em"] = "Nome do B", "2026-10-25T09:00:00.000+09:00"  # 00:00 UTC do dia 25: antes do A
        r1 = sync.mesclar(self.a.d, self.b.d)
        r2 = sync.mesclar(self.b.d, self.a.d)
        self.assertEqual(r1["tarefas"][0]["nome"], "Nome do A")
        self.assertEqual(r2["tarefas"][0]["nome"], "Nome do A")  # os dois lados chegam ao mesmo resultado

    def test_edicao_antiga_sem_fuso_contra_nova_com_fuso(self):
        ta, tb = self.a.d["tarefas"][0], self.b.d["tarefas"][0]
        antiga = (datetime.now().astimezone() - timedelta(hours=2)).replace(tzinfo=None).isoformat(timespec="milliseconds")
        ta["nome"], ta["modificado_em"] = "Antiga", antiga
        tb["nome"], tb["modificado_em"] = "Nova", dados.agora()
        self.assertEqual(sync.mesclar(self.a.d, self.b.d)["tarefas"][0]["nome"], "Nova")
        self.assertEqual(sync.mesclar(self.b.d, self.a.d)["tarefas"][0]["nome"], "Nova")

    def test_remocao_mais_recente_que_a_edicao_apaga_e_mais_antiga_nao(self):
        tid = self.a.d["tarefas"][0]["id"]
        for remocao, esperado in (("2026-10-24T10:00:00.000+00:00", 0), ("2026-10-24T06:00:00.000+00:00", 1)):
            a = copy.deepcopy(self.a.d)
            b = copy.deepcopy(self.b.d)
            a["tarefas"][0]["modificado_em"] = "2026-10-24T08:00:00.000+00:00"
            b["tarefas"] = []
            b["removidos"]["tarefas"][tid] = remocao
            self.assertEqual(len(sync.mesclar(a, b)["tarefas"]), esperado, remocao)

    def test_configuracao_vence_a_mais_recente(self):
        chave = next(iter(dados.CONFIG_SINC))
        a, b = copy.deepcopy(self.a.d), copy.deepcopy(self.b.d)
        a["config_mod"][chave] = "2026-10-24T20:00:00.000-03:00"  # 23:00 UTC
        b["config_mod"][chave] = "2026-10-24T22:00:00.000+09:00"  # 13:00 UTC (mais antigo)
        valor_a = a["config"][chave]
        b["config"][chave] = "valor-do-b"
        self.assertEqual(sync.mesclar(a, b)["config"][chave], valor_a)

    def test_eventos_de_dois_fusos_ficam_na_ordem_real(self):
        self.a.d["eventos"].append({"id": "x1", "ts": "2026-10-24T09:00:00.000+09:00", "dispositivo": "a", "tipo": "bonus",
                                    "descricao": "x", "pontos": 0, "dia": "2026-10-24", "dias": 1, "oculto": True})
        self.a.d["eventos"].append({"id": "x2", "ts": "2026-10-24T08:00:00.000-03:00", "dispositivo": "a", "tipo": "quebra",
                                    "descricao": "y", "pontos": 0, "dia": "2026-10-24", "oculto": True})
        dados.reconstruir(self.a.d)
        ids = [e["id"] for e in self.a.d["eventos"] if e["id"] in ("x1", "x2")]
        self.assertEqual(ids, ["x1", "x2"])  # 09:00 em Tóquio (00:00 UTC) vem antes de 08:00 no Brasil (11:00 UTC)

    def test_nova_acao_registra_dia_local_e_sobrevive_a_gravar_e_reabrir(self):
        self.a.alternar_tarefa(self.a.d["tarefas"][0]["id"])
        self.a.resgatar_tarefa(self.a.d["tarefas"][0]["id"])
        ev = self.a.d["eventos"][-1]
        self.assertEqual(ev["ts"][:10], date.today().isoformat())
        self.assertIsNotNone(datetime.fromisoformat(ev["ts"]).tzinfo)
        novo = _modelo(self.tmp.name, "a.json")
        self.assertEqual(novo.pontos, self.a.pontos)


if __name__ == "__main__":
    unittest.main()
