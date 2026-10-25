"""Regras de tarefas: sequência diária (bônus), tarefas por intervalo e tarefas com limite de vezes."""
import os
import tempfile
import unittest
from datetime import date, timedelta

import dados


class BaseTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.m = dados.Dados(os.path.join(self.tmp.name, "dados.json"))

    def tearDown(self):
        self.tmp.cleanup()

    def tarefa(self, nome, tipo="diaria", dificuldade="facil", **extra):
        self.m.adicionar_tarefa(nome, tipo, dificuldade, **extra)
        return next(t for t in self.m.d["tarefas"] if t["nome"] == nome)

    def pts(self, t):
        return self.m.pontos_da_tarefa(t)

    def alternar(self, t):
        """Marca/desmarca como o usuário faz. Marcar deixa o resgate pendente: aqui o resgate já é feito junto
        (e a mensagem devolvida é a do resgate, com o aviso de sequência). Desmarcar uma resgatada desfaz."""
        ok, msg = self.m.alternar_tarefa(t["id"])
        self.assertTrue(ok, msg)
        if self.m._achar("tarefas", t["id"]).get("resgate_pendente"):
            ok, msg = self.m.resgatar_tarefa(t["id"])
            self.assertTrue(ok, msg)
        return msg

    def bonus_por_dia(self):
        return self.m.d["config"]["sequencia"]["bonus_por_dia"]

    def evento_de_bonus(self, dias_atras, dias, pontos):
        """Bônus de sequência já pago em um dia passado (como se o programa tivesse sido usado naquele dia)."""
        dia = (date.today() - timedelta(days=dias_atras)).isoformat()
        self.m.d["eventos"].append({
            "id": f"bonus-{dias_atras}", "ts": dia + "T20:00:00.000", "dispositivo": "x", "tipo": "bonus",
            "descricao": "Bônus de sequência", "pontos": pontos, "dia": dia, "dias": dias,
        })
        dados.reconstruir(self.m.d)


class SequenciaTests(BaseTests):
    def test_fechar_todas_as_recorrentes_paga_o_bonus_e_desfazer_tira(self):
        a, b = self.tarefa("A"), self.tarefa("B")
        self.alternar(a)
        self.assertEqual(self.m.pontos, self.pts(a))  # ainda falta a B: sem bônus
        self.assertEqual(self.m.info_sequencia()["dias"], 0)
        aviso = self.alternar(b)
        self.assertEqual(self.m.pontos, self.pts(a) + self.pts(b) + self.bonus_por_dia())
        self.assertEqual(self.m.info_sequencia()["dias"], 1)
        self.assertIn("Sequência de 1 dia", aviso)
        self.alternar(b)  # desfaz a B: o dia deixa de estar fechado e o bônus sai junto
        self.assertEqual(self.m.pontos, self.pts(a))
        self.assertEqual(self.m.info_sequencia()["dias"], 0)

    def test_bonus_desligado_nao_paga(self):
        self.m.d["config"]["sequencia"]["ativa"] = False
        a = self.tarefa("A")
        self.alternar(a)
        self.assertEqual(self.m.pontos, self.pts(a))

    def test_intervalo_e_limite_nao_entram_na_sequencia(self):
        a = self.tarefa("A")
        por_intervalo = self.tarefa("Por intervalo", intervalo={"cada": 1, "unidade": "dias", "inicio": date.today().isoformat()})
        com_limite = self.tarefa("Com limite", limite={"vezes": 1, "por": "dia"})
        # A é a única que conta para a sequência: concluí-la já fecha o dia, mesmo com as outras duas em aberto.
        self.alternar(a)
        self.assertEqual(self.m.info_sequencia()["dias"], 1)
        self.assertEqual(self.m.info_sequencia()["faltam"], 0)
        self.assertEqual(self.m.pontos, self.pts(a) + self.bonus_por_dia())
        # concluir as outras depois só soma os pontos delas: não há um segundo bônus
        self.alternar(por_intervalo)
        self.alternar(com_limite)
        self.assertEqual(self.m.info_sequencia()["dias"], 1)
        self.assertEqual(self.m.pontos, self.pts(a) + self.pts(por_intervalo) + self.pts(com_limite) + self.bonus_por_dia())

    def test_sequencia_continua_quando_ontem_foi_fechado(self):
        a = self.tarefa("A")
        self.evento_de_bonus(dias_atras=1, dias=3, pontos=15)
        self.assertEqual(self.m.info_sequencia()["dias"], 3)
        self.alternar(a)
        self.assertEqual(self.m.info_sequencia()["dias"], 4)
        self.assertEqual(self.m.pontos, 15 + self.pts(a) + self.bonus_por_dia() * 4)

    def test_bonus_para_de_crescer_no_teto(self):
        a = self.tarefa("A")
        teto = self.m.d["config"]["sequencia"]["teto_dias"]
        self.evento_de_bonus(dias_atras=1, dias=teto + 3, pontos=1)
        self.alternar(a)
        self.assertEqual(self.m.pontos, 1 + self.pts(a) + self.bonus_por_dia() * teto)

    def test_sequencia_recomeca_quando_um_dia_com_recorrente_ficou_em_branco(self):
        a = self.tarefa("A")  # todos os dias: os dias do meio contavam
        self.evento_de_bonus(dias_atras=3, dias=3, pontos=15)
        self.assertEqual(self.m.info_sequencia()["dias"], 0)
        self.alternar(a)
        self.assertEqual(self.m.info_sequencia()["dias"], 1)
        self.assertEqual(self.m.pontos, 15 + self.pts(a) + self.bonus_por_dia())

    def test_dias_sem_recorrente_agendada_nao_quebram_a_sequencia(self):
        hoje = date.today()
        # só existe recorrente para hoje e para anteontem: ontem não tinha nenhuma agendada (dia neutro)
        dias_com_tarefa = sorted({hoje.weekday(), (hoje - timedelta(days=2)).weekday()})
        if (hoje - timedelta(days=1)).weekday() in dias_com_tarefa:
            self.skipTest("combinação de dias da semana não permite o cenário")
        a = self.tarefa("A", dias=dias_com_tarefa)
        self.evento_de_bonus(dias_atras=2, dias=2, pontos=10)
        self.assertEqual(self.m.info_sequencia()["dias"], 2)
        self.alternar(a)
        self.assertEqual(self.m.info_sequencia()["dias"], 3)


class IntervaloTests(BaseTests):
    def test_intervalo_valido_normaliza_e_rejeita(self):
        self.assertIsNone(dados.intervalo_valido(None))
        self.assertIsNone(dados.intervalo_valido("a cada 3 dias"))
        self.assertIsNone(dados.intervalo_valido({"cada": 0, "unidade": "dias"}))
        self.assertIsNone(dados.intervalo_valido({"cada": 1000, "unidade": "dias"}))
        self.assertIsNone(dados.intervalo_valido({"cada": 3, "unidade": "anos"}))
        self.assertIsNone(dados.intervalo_valido({"cada": "x", "unidade": "dias"}))
        valido = dados.intervalo_valido({"cada": "3", "unidade": "dias", "inicio": "2026-03-01"})
        self.assertEqual(valido, {"cada": 3, "unidade": "dias", "inicio": "2026-03-01"})
        sem_inicio = dados.intervalo_valido({"cada": 2, "unidade": "semanas"}, hoje=date(2026, 5, 4))
        self.assertEqual(sem_inicio["inicio"], "2026-05-04")

    def test_somar_intervalo_em_dias_semanas_e_meses(self):
        def soma(dia, cada, unidade):
            return dados.somar_intervalo(dia, {"cada": cada, "unidade": unidade})
        self.assertEqual(soma(date(2026, 1, 30), 3, "dias"), date(2026, 2, 2))
        self.assertEqual(soma(date(2026, 1, 30), 2, "semanas"), date(2026, 2, 13))
        self.assertEqual(soma(date(2026, 1, 15), 1, "meses"), date(2026, 2, 15))
        self.assertEqual(soma(date(2026, 1, 31), 1, "meses"), date(2026, 2, 28))  # o mês seguinte não tem dia 31
        self.assertEqual(soma(date(2026, 11, 30), 3, "meses"), date(2027, 2, 28))  # vira o ano

    def test_tarefa_por_intervalo_aparece_quando_vence_e_reagenda_ao_concluir(self):
        hoje = date.today()
        t = self.tarefa("Trocar filtro", intervalo={"cada": 3, "unidade": "dias", "inicio": hoje.isoformat()})
        self.assertTrue(self.m.tarefa_visivel_hoje(t))
        self.alternar(t)
        t = next(x for x in self.m.d["tarefas"] if x["id"] == t["id"])
        self.assertTrue(t["concluida"])
        self.assertEqual(dados.data_proxima(t), hoje + timedelta(days=3))

    def test_tarefa_por_intervalo_futura_nao_aparece_hoje(self):
        amanha = date.today() + timedelta(days=1)
        t = self.tarefa("Futura", intervalo={"cada": 1, "unidade": "semanas", "inicio": amanha.isoformat()})
        self.assertFalse(self.m.tarefa_visivel_hoje(t))
        self.assertEqual(dados.data_proxima(t), amanha)

    def test_atrasada_continua_aparecendo_ate_ser_feita(self):
        ha_cinco_dias = date.today() - timedelta(days=5)
        t = self.tarefa("Atrasada", intervalo={"cada": 7, "unidade": "dias", "inicio": ha_cinco_dias.isoformat()})
        self.assertTrue(self.m.tarefa_visivel_hoje(t))

    def test_intervalo_substitui_os_dias_da_semana(self):
        t = self.tarefa("X", dias=[0, 2], intervalo={"cada": 2, "unidade": "dias", "inicio": date.today().isoformat()})
        self.assertEqual(t["dias"], [])
        self.assertIsNotNone(t["intervalo"])

    def test_intervalo_so_vale_para_recorrente(self):
        t = self.tarefa("Semanal", tipo="semanal", intervalo={"cada": 2, "unidade": "dias", "inicio": date.today().isoformat()})
        self.assertIsNone(t["intervalo"])


class LimiteTests(BaseTests):
    def test_limite_valido_normaliza_e_rejeita(self):
        self.assertIsNone(dados.limite_valido(None))
        self.assertIsNone(dados.limite_valido({"vezes": 0, "por": "dia"}))
        self.assertIsNone(dados.limite_valido({"vezes": 100, "por": "dia"}))
        self.assertIsNone(dados.limite_valido({"vezes": 2, "por": "ano"}))
        self.assertIsNone(dados.limite_valido({"vezes": "x", "por": "dia"}))
        self.assertEqual(dados.limite_valido({"vezes": "3", "por": "semana"}), {"vezes": 3, "por": "semana"})

    def test_registra_ate_o_limite_e_recusa_a_vez_seguinte(self):
        t = self.tarefa("Alongar", limite={"vezes": 2, "por": "dia"})
        for esperado in (1, 2):
            ok, msg = self.m.registrar_tarefa(t["id"])
            self.assertTrue(ok, msg)
            self.assertEqual(next(x for x in self.m.d["tarefas"] if x["id"] == t["id"])["contagem"], esperado)
        ok, msg = self.m.registrar_tarefa(t["id"])
        self.assertFalse(ok)
        self.assertIn("Limite de 2x", msg)
        self.assertEqual(self.m.pontos, 2 * self.pts(t))

    def test_desfazer_ultima_vez_devolve_so_uma(self):
        t = self.tarefa("Alongar", limite={"vezes": 2, "por": "dia"})
        self.m.registrar_tarefa(t["id"])
        self.m.registrar_tarefa(t["id"])
        ok, _ = self.m.desfazer_ultima(t["id"])
        self.assertTrue(ok)
        atual = next(x for x in self.m.d["tarefas"] if x["id"] == t["id"])
        self.assertEqual(atual["contagem"], 1)
        self.assertEqual(self.m.pontos, self.pts(t))

    def test_desfazer_sem_nada_registrado_e_recusado(self):
        t = self.tarefa("Alongar", limite={"vezes": 2, "por": "dia"})
        ok, msg = self.m.desfazer_ultima(t["id"])
        self.assertFalse(ok)
        self.assertIn("Nada para desfazer", msg)

    def test_alternar_numa_tarefa_com_limite_registra_ou_desfaz(self):
        t = self.tarefa("Beber água", limite={"vezes": 1, "por": "dia"})
        self.alternar(t)
        self.assertEqual(self.m.pontos, self.pts(t))
        self.alternar(t)  # já atingiu o limite: alternar desfaz a última vez
        self.assertEqual(self.m.pontos, 0)

    def test_limite_por_semana_conta_a_semana_toda(self):
        t = self.tarefa("Corrida", limite={"vezes": 3, "por": "semana"})
        for _ in range(3):
            self.assertTrue(self.m.registrar_tarefa(t["id"])[0])
        self.assertFalse(self.m.registrar_tarefa(t["id"])[0])
        atual = next(x for x in self.m.d["tarefas"] if x["id"] == t["id"])
        self.assertIn("3 de 3", dados.texto_progresso(atual))
        self.assertIn("Limite atingido", dados.texto_progresso(atual))

    def test_nao_desfaz_quando_os_pontos_ja_foram_gastos(self):
        t = self.tarefa("Alongar", limite={"vezes": 2, "por": "dia"})
        self.m.registrar_tarefa(t["id"])
        self.m.adicionar_recompensa("Doce", self.pts(t))
        recompensa = self.m.d["recompensas"][0]
        self.assertTrue(self.m.resgatar(recompensa["id"])[0])
        ok, msg = self.m.desfazer_ultima(t["id"])
        self.assertFalse(ok)
        self.assertIn("Não dá para desfazer", msg)

    def test_limite_so_vale_para_recorrente_e_anula_o_intervalo(self):
        outra = self.tarefa("Outra", tipo="outra", limite={"vezes": 2, "por": "dia"})
        self.assertIsNone(outra["limite"])
        ambos = self.tarefa("Ambos", limite={"vezes": 2, "por": "dia"},
                            intervalo={"cada": 2, "unidade": "dias", "inicio": date.today().isoformat()})
        self.assertIsNotNone(ambos["limite"])
        self.assertIsNone(ambos["intervalo"])


class DesfazerComGastoTests(BaseTests):
    def test_nao_desfaz_tarefa_comum_cujos_pontos_ja_foram_gastos(self):
        t = self.tarefa("Outra", tipo="outra")
        self.alternar(t)
        self.m.adicionar_recompensa("Doce", self.pts(t))
        self.assertTrue(self.m.resgatar(self.m.d["recompensas"][0]["id"])[0])
        ok, msg = self.m.alternar_tarefa(t["id"])
        self.assertFalse(ok)
        self.assertIn("Não dá para desfazer", msg)
        self.assertEqual(self.m.pontos, 0)


if __name__ == "__main__":
    unittest.main()
