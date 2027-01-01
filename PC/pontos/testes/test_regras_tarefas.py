"""Regras de tarefas: sequência diária (bônus), tarefas por intervalo e tarefas com limite de vezes."""
import copy
import os
import tempfile
import unittest
from datetime import date, timedelta

import dados
import regras
import sync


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


class DataBrTests(unittest.TestCase):
    def test_parse_aceita_com_barras_e_so_com_numeros(self):
        esperado = date(2026, 12, 26)
        for texto in ("26/12/2026", "26122026", "26-12-2026", "26.12.2026", " 26 12 2026 ", "26/12/26", "261226"):
            self.assertEqual(regras.parse_data_br(texto), esperado, texto)
        self.assertEqual(regras.parse_data_br("2612"), date(date.today().year, 12, 26))
        self.assertEqual(regras.parse_data_br("26/12"), date(date.today().year, 12, 26))

    def test_parse_recusa_o_que_nao_e_data(self):
        for texto in ("", None, "26", "261", "26122", "2612202", "261220266", "32122026", "26132026", "abc", "26/12/20266"):
            self.assertIsNone(regras.parse_data_br(texto), texto)

    def test_mascara_poe_as_barras_enquanto_digita(self):
        passos = {"2": "2", "26": "26", "261": "26/1", "2612": "26/12", "26122": "26/12/2", "261220": "26/12/20",
                  "2612202": "26/12/202", "26122026": "26/12/2026", "261220261": "26/12/2026"}
        for digitado, mostrado in passos.items():
            self.assertEqual(regras.mascara_data_br(digitado), mostrado, digitado)

    def test_mascara_nao_mexe_no_que_ja_tem_barra(self):
        for texto in ("", "26/12/2026", "26/1", "26-12-2026"):
            self.assertEqual(regras.mascara_data_br(texto), texto)
        self.assertEqual(regras.mascara_data_br(None), "")

    def test_digitando_tecla_por_tecla_como_no_campo_do_celular(self):
        """O campo roda a máscara a cada tecla, sobre o texto que já tem barras (era o defeito do 2.3.2)."""
        valor, vistos = "", []
        for tecla in "26112026":
            valor = regras.mascara_data_br(valor + tecla)
            vistos.append(valor)
        self.assertEqual(vistos, ["2", "26", "26/1", "26/11", "26/11/2", "26/11/20", "26/11/202", "26/11/2026"])
        self.assertEqual(regras.parse_data_br(valor), date(2026, 11, 26))
        self.assertEqual(regras.mascara_data_br(valor + "9"), "26/11/2026")  # passou de 8 dígitos: não entra

    def test_apagando_tecla_por_tecla(self):
        valor, vistos = "26/11/2026", []
        while valor:
            valor = regras.mascara_data_br(valor[:-1])
            vistos.append(valor)
        self.assertEqual(vistos, ["26/11/202", "26/11/20", "26/11/2", "26/11", "26/1", "26", "2", ""])

    def test_barras_fora_do_lugar_ainda_viram_data(self):
        self.assertEqual(regras.parse_data_br("26/112026"), date(2026, 11, 26))
        self.assertEqual(regras.parse_data_br("26/11/20 26"), date(2026, 11, 26))
        self.assertEqual(regras.mascara_data_br("26/112026"), "26/11/2026")

    def test_data_digitada_a_mao_com_barras_curtas_nao_e_estragada(self):
        self.assertEqual(regras.mascara_data_br("2/6/2026"), "2/6/2026")
        self.assertEqual(regras.mascara_data_br("2/"), "2/")
        self.assertEqual(regras.parse_data_br("2/6/2026"), date(2026, 6, 2))

    def test_mascara_e_parse_juntos_dao_a_data_digitada(self):
        self.assertEqual(regras.parse_data_br(regras.mascara_data_br("26122026")), date(2026, 12, 26))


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
    def test_recompensa_fica_esgotada_ate_o_periodo_virar(self):
        self.m.adicionar_recompensa("Milkshake", 1, repetivel=True, limite={"vezes": 1, "por": "mes"})
        r = self.m.d["recompensas"][-1]
        self.m.d["pontos"] = 10
        self.assertFalse(self.m.limite_esgotado(r))
        self.assertTrue(self.m.resgatar(r["id"])[0])
        self.assertTrue(self.m.limite_esgotado(r))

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


class ReativarSemanalTests(BaseTests):
    """Semanal concluída pode ser reativada para ser feita de novo na mesma semana (e pontuar de novo)."""

    def atual(self, t):
        return self.m._achar("tarefas", t["id"])

    def test_reativar_abre_de_novo_e_pontua_outra_vez(self):
        t = self.tarefa("Varrer", "semanal")
        self.alternar(t)
        self.assertTrue(self.atual(t)["concluida"])
        ok, msg = self.m.reativar_tarefa(t["id"])
        self.assertTrue(ok, msg)
        self.assertIn("2ª vez", msg)
        self.assertFalse(self.atual(t)["concluida"])
        self.assertEqual(dados.rodada_da_semana(self.m.d, self.atual(t)), 2)
        self.assertEqual(self.m.pontos, self.pts(t))  # os pontos da primeira vez continuam
        self.alternar(t)
        self.assertTrue(self.atual(t)["concluida"])
        self.assertEqual(self.m.pontos, 2 * self.pts(t))
        self.assertTrue(self.m.reativar_tarefa(t["id"])[0])  # pode repetir quantas vezes quiser
        self.alternar(t)
        self.assertEqual(self.m.pontos, 3 * self.pts(t))
        self.assertEqual(dados.rodada_da_semana(self.m.d, self.atual(t)), 3)
        # o histórico mostra as conclusões, não as reativações (eventos ocultos, sem pontos)
        descricoes = [h["descricao"] for h in self.m.historico_exibicao()]
        self.assertEqual(sum(1 for x in descricoes if x.startswith("Concluiu: Varrer")), 3)
        self.assertFalse(any(x.startswith("Reativou") for x in descricoes))

    def test_desfazer_a_segunda_vez_tira_so_os_pontos_dela(self):
        t = self.tarefa("Varrer", "semanal")
        self.alternar(t)
        self.m.reativar_tarefa(t["id"])
        self.alternar(t)
        self.alternar(t)  # desmarca a 2ª vez
        self.assertFalse(self.atual(t)["concluida"])
        self.assertEqual(self.m.pontos, self.pts(t))

    def test_so_semanal_concluida_e_resgatada_pode_ser_reativada(self):
        s = self.tarefa("Semanal", "semanal")
        self.assertFalse(self.m.reativar_tarefa(s["id"])[0])  # ainda em aberto
        self.m.alternar_tarefa(s["id"])  # marcada, aguardando resgate
        ok, msg = self.m.reativar_tarefa(s["id"])
        self.assertFalse(ok)
        self.assertIn("Resgate", msg)
        for tipo in ("diaria", "outra"):
            x = self.tarefa(tipo, tipo)
            self.alternar(x)
            self.assertFalse(self.m.reativar_tarefa(x["id"])[0])
        self.assertFalse(self.m.reativar_tarefa("nao-existe")[0])

    def test_reativada_arquivada_volta_para_em_aberto(self):
        t = self.tarefa("Varrer", "semanal")
        self.alternar(t)
        self.m.limpar_concluidas()
        self.assertTrue(self.atual(t)["arquivada"])
        self.m.reativar_tarefa(t["id"])
        self.assertFalse(self.atual(t)["arquivada"])

    def test_semana_seguinte_volta_ao_normal(self):
        t = self.tarefa("Varrer", "semanal")
        semana_passada = date.today() - timedelta(days=7)
        base = dados.periodo_da_tarefa(self.m.d, t, semana_passada)
        for i, (tipo, extra) in enumerate((
            ("concluir", {"periodo": base}),
            ("reativar", {"periodo": base, "rodada": 2}),
            ("concluir", {"periodo": base + "#2"}),
        )):
            self.m.d["eventos"].append({
                "id": f"ev{i}", "ts": semana_passada.isoformat() + f"T1{i}:00:00.000", "dispositivo": "x",
                "tipo": tipo, "descricao": tipo, "pontos": 0 if tipo == "reativar" else 25, "tarefa": t["id"], **extra,
            })
        dados.reconstruir(self.m.d)
        t = self.atual(t)
        self.assertFalse(t["concluida"])
        self.assertEqual(dados.rodada_da_semana(self.m.d, t), 1)
        self.assertNotIn("#", dados.periodo_da_tarefa(self.m.d, t))
        self.assertEqual(self.m.pontos, 50)

    def test_pendencia_da_segunda_vez_resgatada_no_dia_seguinte_nao_se_perde(self):
        t = self.tarefa("Varrer", "semanal")
        self.alternar(t)
        self.m.reativar_tarefa(t["id"])
        self.m.alternar_tarefa(t["id"])  # marcada (2ª vez), mas sem resgatar
        ontem = (date.today() - timedelta(days=1)).isoformat()
        if dados.inicio_da_semana(self.m.d, date.today()) == date.today():
            self.skipTest("hoje é o início da semana: ontem é outra semana")
        # simula que a marcação foi ontem (mesma semana): o resgate automático usa o período da 2ª vez
        for e in self.m.d["eventos"]:
            e["ts"] = ontem + e["ts"][10:]
        self.atual(t)["resgate_pendente_em"] = ontem
        dados.reconstruir(self.m.d)
        self.assertTrue(self.m.resgatar_pendentes())
        self.assertTrue(self.atual(t)["concluida"])
        self.assertEqual(self.m.pontos, 2 * self.pts(t))

    def test_reativar_nos_dois_aparelhos_vale_uma_vez(self):
        import copy
        import sync
        t = self.tarefa("Varrer", "semanal")
        self.alternar(t)
        outro = dados.Dados(os.path.join(self.tmp.name, "outro.json"))
        outro.d = copy.deepcopy(self.m.d)
        outro.d["dispositivo_id"] = "celular"
        # os dois reativam e concluem a 2ª vez sem sincronizar entre si
        for m in (self.m, outro):
            self.assertTrue(m.reativar_tarefa(t["id"])[0])
            ok, _ = m.alternar_tarefa(t["id"])
            m.resgatar_tarefa(t["id"])
        junto = sync.mesclar(self.m.d, outro.d)
        tj = next(x for x in junto["tarefas"] if x["id"] == t["id"])
        self.assertTrue(tj["concluida"])
        self.assertEqual(dados.rodada_da_semana(junto, tj), 2)
        self.assertEqual(junto["pontos"], 2 * self.pts(t))  # a 2ª vez feita nos dois aparelhos conta uma só


class DesfazerReativacaoTests(BaseTests):
    def atual(self, t):
        return self.m._achar("tarefas", t["id"])

    def test_desfazer_volta_para_concluida_sem_mexer_nos_pontos(self):
        t = self.tarefa("Varrer", "semanal")
        self.alternar(t)
        self.assertFalse(self.m.pode_desfazer_reativacao(t["id"]))
        self.m.reativar_tarefa(t["id"])
        self.assertTrue(self.m.pode_desfazer_reativacao(t["id"]))
        ok, msg = self.m.desfazer_reativacao(t["id"])
        self.assertTrue(ok, msg)
        self.assertTrue(self.atual(t)["concluida"])
        self.assertEqual(dados.rodada_da_semana(self.m.d, self.atual(t)), 1)
        self.assertEqual(self.m.pontos, self.pts(t))
        self.assertFalse(any("reativação" in h["descricao"] for h in self.m.historico_exibicao()))
        # reativar de novo depois de desfazer funciona normalmente
        self.assertTrue(self.m.reativar_tarefa(t["id"])[0])
        self.alternar(t)
        self.assertEqual(self.m.pontos, 2 * self.pts(t))

    def test_desfazer_a_terceira_volta_para_a_segunda(self):
        t = self.tarefa("Varrer", "semanal")
        for _ in range(2):
            self.alternar(t)
            self.m.reativar_tarefa(t["id"])
        self.assertEqual(dados.rodada_da_semana(self.m.d, self.atual(t)), 3)
        self.m.desfazer_reativacao(t["id"])
        self.assertEqual(dados.rodada_da_semana(self.m.d, self.atual(t)), 2)
        self.assertTrue(self.atual(t)["concluida"])

    def test_nao_desfaz_depois_de_marcar(self):
        t = self.tarefa("Varrer", "semanal")
        self.alternar(t)
        self.m.reativar_tarefa(t["id"])
        self.m.alternar_tarefa(t["id"])  # marcada, aguardando resgate
        ok, msg = self.m.desfazer_reativacao(t["id"])
        self.assertFalse(ok)
        self.assertIn("Desmarque", msg)
        self.assertFalse(self.m.desfazer_reativacao(self.tarefa("Outra", "semanal")["id"])[0])

    def test_reativacao_feita_nos_dois_aparelhos_e_desfeita_num_so(self):
        import copy
        import sync
        t = self.tarefa("Varrer", "semanal")
        self.alternar(t)
        outro = dados.Dados(os.path.join(self.tmp.name, "outro.json"))
        outro.d = copy.deepcopy(self.m.d)
        outro.d["dispositivo_id"] = "celular"
        self.m.reativar_tarefa(t["id"])
        outro.reativar_tarefa(t["id"])
        self.m.d = sync.mesclar(self.m.d, outro.d)
        self.assertTrue(self.m.desfazer_reativacao(t["id"])[0])  # desfaz as duas cópias do evento
        self.assertTrue(self.atual(t)["concluida"])


class SemanalComLimiteTests(BaseTests):
    def atual(self, t):
        return self.m._achar("tarefas", t["id"])

    def test_ate_3_vezes_por_semana(self):
        t = self.tarefa("Academia", "semanal", limite={"vezes": 3, "por": "dia"})  # o período é sempre a semana
        self.assertEqual(self.atual(t)["limite"], {"vezes": 3, "por": "semana"})
        self.assertEqual(dados.resumo_recorrencia(self.atual(t)), "Até 3x por semana")
        for i in range(3):
            self.assertFalse(self.atual(t)["concluida"])
            ok, msg = self.m.registrar_tarefa(t["id"])
            self.assertTrue(ok, msg)
        self.assertTrue(self.atual(t)["concluida"])
        self.assertIn("3 de 3 na semana", dados.texto_progresso(self.atual(t)))
        self.assertFalse(self.m.registrar_tarefa(t["id"])[0])
        self.assertEqual(self.m.pontos, 3 * self.pts(t))
        self.assertFalse(self.m.reativar_tarefa(t["id"])[0])  # com limite não precisa reativar
        self.assertTrue(self.m.alternar_tarefa(t["id"])[0])  # na concluída, a caixa desfaz a última
        self.assertEqual(self.m.pontos, 2 * self.pts(t))

    def test_uma_vez_por_semana_e_semanal_comum(self):
        t = self.tarefa("Varrer", "semanal", limite={"vezes": 1, "por": "semana"})
        self.assertIsNone(self.atual(t)["limite"])
        o = self.tarefa("Pagar", "outra", limite={"vezes": 3, "por": "semana"})
        self.assertIsNone(self.atual(o)["limite"])

    def test_editar_para_recorrente_e_de_volta(self):
        t = self.tarefa("Academia", "semanal", limite={"vezes": 2, "por": "semana"})
        self.m.editar_tarefa(t["id"], "Academia", "diaria", "facil", limite={"vezes": 2, "por": "dia"})
        self.assertEqual(self.atual(t)["limite"], {"vezes": 2, "por": "dia"})
        self.m.editar_tarefa(t["id"], "Academia", "semanal", "facil", limite=None)
        self.assertIsNone(self.atual(t)["limite"])


class FrequenciaSemanaisTests(BaseTests):
    def test_conta_esta_semana_e_media_das_anteriores(self):
        t = self.tarefa("Varrer", "semanal")
        a = self.tarefa("Academia", "semanal", limite={"vezes": 3, "por": "semana"})
        self.tarefa("Ler", "diaria")
        self.alternar(t)
        self.m.reativar_tarefa(t["id"])
        self.alternar(t)
        self.m.registrar_tarefa(a["id"])
        # 2 vezes há duas semanas (fora do período "s:", com o período de cada uma)
        passada = date.today() - timedelta(days=14)
        base = "s:" + dados.inicio_da_semana(self.m.d, passada).isoformat()
        for i, per in enumerate((base, base + "#2")):
            self.m.d["eventos"].append({"id": f"x{i}", "ts": passada.isoformat() + "T10:00:00.000", "dispositivo": "x",
                                        "tipo": "concluir", "descricao": "c", "pontos": 25, "tarefa": t["id"], "periodo": per})
        dados.reconstruir(self.m.d)
        freq = {f["nome"]: f for f in self.m.frequencia_semanais()}
        self.assertEqual(set(freq), {"Varrer", "Academia"})
        self.assertEqual(freq["Varrer"]["esta_semana"], 2)
        self.assertAlmostEqual(freq["Varrer"]["media"], 0.5)  # 2 vezes em 4 semanas
        self.assertEqual(freq["Academia"]["esta_semana"], 1)

    def test_sem_semanais_lista_vazia(self):
        self.assertEqual(self.m.frequencia_semanais(), [])


class RemoverEDesfazerTests(BaseTests):
    def test_restaurar_traz_a_tarefa_de_volta_com_os_pontos_dela(self):
        t = self.tarefa("Varrer", "semanal")
        self.alternar(t)
        self.m.remover_tarefa(t["id"])
        self.assertIsNone(self.m._achar("tarefas", t["id"]))
        ok, msg = self.m.restaurar_tarefa()
        self.assertTrue(ok, msg)
        volta = self.m._achar("tarefas", t["id"])
        self.assertTrue(volta["concluida"])  # a conclusão desta semana continua valendo
        self.assertNotIn(t["id"], self.m.d["removidos"]["tarefas"])
        self.assertFalse(self.m.restaurar_tarefa()[0])  # só uma vez

    def test_restaurar_vence_a_remocao_que_ja_chegou_ao_outro_aparelho(self):
        import copy
        import sync
        t = self.tarefa("Varrer", "outra")
        outro = copy.deepcopy(self.m.d)
        outro["dispositivo_id"] = "celular"
        self.m.remover_tarefa(t["id"])
        outro = sync.mesclar(outro, self.m.d)  # o celular recebe a remoção
        self.assertEqual(outro["tarefas"], [])
        self.m.restaurar_tarefa()
        outro = sync.mesclar(outro, self.m.d)
        self.assertEqual([x["nome"] for x in outro["tarefas"]], ["Varrer"])
        self.assertEqual([x["nome"] for x in sync.mesclar(self.m.d, outro)["tarefas"]], ["Varrer"])


class OrdemEBuscaTests(BaseTests):
    def test_ordens(self):
        for nome, dif in (("Bola", "facil"), ("abacate", "dificil"), ("Casa", "media")):
            self.tarefa(nome, "outra", dif)
        nomes = lambda: [t["nome"] for t in self.m.tarefas_em_ordem(self.m.d["tarefas"])]
        self.assertEqual(nomes(), ["abacate", "Bola", "Casa"])
        self.m.definir_ordenacao_tarefas("pontos")
        self.assertEqual(nomes(), ["abacate", "Casa", "Bola"])
        self.m.definir_ordenacao_tarefas("dificuldade")
        self.assertEqual(nomes(), ["Bola", "Casa", "abacate"])
        for i, t in enumerate(self.m.d["tarefas"]):  # datas de criação distintas (no mesmo milissegundo empatariam)
            t["criada_em"] = f"2026-01-0{i + 1}T10:00:00.000"
        self.m.definir_ordenacao_tarefas("recentes")
        self.assertEqual(nomes(), ["Casa", "abacate", "Bola"])
        self.m.definir_ordenacao_tarefas("inexistente")
        self.assertEqual(self.m.d["config"]["ordenacao_tarefas"], "recentes")

    def test_busca_ignora_acentos_e_maiusculas(self):
        self.assertTrue(dados.nome_contem("Lavar louça", "LOUCA"))
        self.assertTrue(dados.nome_contem("Lavar louça", "  "))
        self.assertFalse(dados.nome_contem("Lavar louça", "carro"))


class SubtarefasTests(BaseTests):
    def atual(self, t):
        return self.m._achar("tarefas", t["id"])

    def test_marcar_todas_conclui_e_volta_no_dia_seguinte(self):
        t = self.tarefa("Limpar o quarto", "diaria", subtarefas=["Cama", "Chão", " Chão ", "", "Mesa"])
        subs = self.atual(t)["subtarefas"]
        self.assertEqual([s["nome"] for s in subs], ["Cama", "Chão", "Mesa"])  # vazias e repetidas ficam de fora
        self.assertEqual(dados.subtarefas_feitas(self.m.d, self.atual(t)), (0, 3))
        self.assertEqual(self.m.alternar_subtarefa(t["id"], subs[0]["id"]), (True, ""))
        self.assertEqual(self.m.alternar_subtarefa(t["id"], subs[1]["id"]), (True, ""))
        self.assertEqual(dados.subtarefas_feitas(self.m.d, self.atual(t)), (2, 3))
        ok, msg = self.m.alternar_subtarefa(t["id"], subs[2]["id"])  # a última marca a tarefa
        self.assertTrue(ok, msg)
        self.assertTrue(self.atual(t).get("resgate_pendente") or self.atual(t)["concluida"])
        self.assertFalse(self.m.alternar_subtarefa(t["id"], subs[0]["id"])[0])  # marcada: subtarefas travadas
        # no dia seguinte (outro período), as subtarefas voltam a ficar em aberto sozinhas
        amanha = date.today() + timedelta(days=1)
        self.atual(t)["concluida"] = False
        self.atual(t).pop("resgate_pendente", None)
        self.assertEqual(dados.subtarefas_feitas(self.m.d, self.atual(t), amanha), (0, 3))

    def test_desmarcar_uma_subtarefa(self):
        t = self.tarefa("Limpar", "outra", subtarefas=["A", "B"])
        a = self.atual(t)["subtarefas"][0]["id"]
        self.m.alternar_subtarefa(t["id"], a)
        self.m.alternar_subtarefa(t["id"], a)
        self.assertEqual(dados.subtarefas_feitas(self.m.d, self.atual(t)), (0, 2))
        self.assertFalse(self.m.alternar_subtarefa(t["id"], "nao-existe")[0])

    def test_tarefa_com_limite_recomeca_a_lista(self):
        t = self.tarefa("Treino", "semanal", limite={"vezes": 3, "por": "semana"}, subtarefas=["Aquecer", "Correr"])
        for _ in range(2):
            for s in self.atual(t)["subtarefas"]:
                self.m.alternar_subtarefa(t["id"], s["id"])
        self.assertEqual(self.m.pontos, 2 * self.pts(t))
        self.assertEqual(dados.subtarefas_feitas(self.m.d, self.atual(t)), (0, 2))

    def test_editar_mantem_estado_e_o_pc_nao_apaga(self):
        t = self.tarefa("Limpar", "outra", subtarefas=["A", "B"])
        a = self.atual(t)["subtarefas"][0]
        self.m.alternar_subtarefa(t["id"], a["id"])
        self.m.editar_tarefa(t["id"], "Limpar", "outra", "facil", subtarefas=["A", "C"])
        subs = self.atual(t)["subtarefas"]
        self.assertEqual([s["nome"] for s in subs], ["A", "C"])
        self.assertEqual(subs[0]["id"], a["id"])
        self.assertEqual(dados.subtarefas_feitas(self.m.d, self.atual(t)), (1, 2))
        self.m.editar_tarefa(t["id"], "Limpar tudo", "outra", "facil")  # sem subtarefas (como o PC edita): mantém
        self.assertEqual(len(self.atual(t)["subtarefas"]), 2)

    def test_sincroniza_entre_aparelhos(self):
        import copy
        import sync
        t = self.tarefa("Limpar", "outra", subtarefas=["A", "B"])
        outro = copy.deepcopy(self.m.d)
        outro["dispositivo_id"] = "celular"
        self.m.alternar_subtarefa(t["id"], self.atual(t)["subtarefas"][0]["id"])
        junto = sync.mesclar(outro, self.m.d)
        tj = next(x for x in junto["tarefas"] if x["id"] == t["id"])
        self.assertEqual(dados.subtarefas_feitas(junto, tj), (1, 2))


class MinhaOrdemTests(unittest.TestCase):
    """"Minha ordem": posição manual das tarefas (arrastar no celular), sincronizada."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.m = dados.Dados(os.path.join(self.tmp.name, "dados.json"))
        for nome in ("Banho", "Arroz", "Cama"):
            self.m.adicionar_tarefa(nome, "outra", "facil")
        self.ids = {t["nome"]: t["id"] for t in self.m.d["tarefas"]}

    def tearDown(self):
        self.tmp.cleanup()

    def _ordem(self):
        return [t["nome"] for t in dados.ordenar_tarefas(self.m.d["tarefas"], "manual", self.m.pontos_da_tarefa)]

    def test_novas_vao_para_o_fim_na_ordem_de_criacao(self):
        self.assertEqual(self._ordem(), ["Banho", "Arroz", "Cama"])
        self.assertIn("manual", dados.ORDENS_TAREFAS)

    def test_mover_entre_vizinhas_e_para_as_pontas(self):
        self.m.mover_tarefa(self.ids["Cama"], None, self.ids["Banho"])  # para o começo
        self.assertEqual(self._ordem(), ["Cama", "Banho", "Arroz"])
        self.m.mover_tarefa(self.ids["Cama"], self.ids["Banho"], self.ids["Arroz"])  # para o meio
        self.assertEqual(self._ordem(), ["Banho", "Cama", "Arroz"])
        self.m.mover_tarefa(self.ids["Banho"], self.ids["Arroz"], None)  # para o fim
        self.assertEqual(self._ordem(), ["Cama", "Arroz", "Banho"])

    def test_so_a_movida_e_tocada_e_a_posicao_sincroniza(self):
        import sync
        antes = {t["id"]: t["modificado_em"] for t in self.m.d["tarefas"]}
        self.m.mover_tarefa(self.ids["Cama"], None, self.ids["Banho"])
        mudaram = [t["nome"] for t in self.m.d["tarefas"] if t["modificado_em"] != antes[t["id"]]]
        self.assertEqual(mudaram, ["Cama"])
        self.assertIn("posicao", sync.CAMPOS["tarefas"])

    def test_posicoes_coladas_sao_reorganizadas(self):
        for t in self.m.d["tarefas"]:
            t["posicao"] = 5.0
        self.m.mover_tarefa(self.ids["Cama"], self.ids["Arroz"], self.ids["Banho"])
        posicoes = [t["posicao"] for t in self.m.d["tarefas"]]
        self.assertEqual(len(set(posicoes)), 3)
        self.assertEqual(self._ordem().index("Cama"), self._ordem().index("Arroz") + 1)

    def test_tarefas_antigas_ganham_posicao_pelo_nome(self):
        for t in self.m.d["tarefas"]:
            del t["posicao"]
        self.m.salvar()
        m2 = dados.Dados(os.path.join(self.tmp.name, "dados.json"))
        self.assertEqual([t["nome"] for t in dados.ordenar_tarefas(m2.d["tarefas"], "manual", m2.pontos_da_tarefa)],
                         ["Arroz", "Banho", "Cama"])


class NovidadesNucleoTests(unittest.TestCase):
    """Hábitos a evitar, lembrete por tarefa, limite nas recompensas, calendário de constância e CSV."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.m = dados.Dados(os.path.join(self.tmp.name, "dados.json"))

    def tearDown(self):
        self.tmp.cleanup()

    def _t(self, nome):
        return next(t for t in self.m.d["tarefas"] if t["nome"] == nome)

    def test_habito_a_evitar_tira_pontos_e_nao_conclui(self):
        self.m.adicionar_tarefa("Comer besteira", "diaria", "media", dias=[0, 1], evitar=True)
        t = self._t("Comer besteira")
        self.assertEqual((t["tipo"], t["dias"], t["evitar"]), ("outra", [], True))
        ok, msg = self.m.alternar_tarefa(t["id"])
        self.assertTrue(ok)
        self.m.alternar_tarefa(t["id"])
        pts = self.m.pontos_da_tarefa(t)
        self.assertEqual(self.m.pontos, -2 * pts)  # o saldo pode ficar negativo
        self.assertEqual(self._t("Comer besteira")["deslizes_hoje"], 2)
        self.assertFalse(self._t("Comer besteira")["concluida"])
        self.assertTrue(self.m.desfazer_deslize(t["id"])[0])
        self.assertEqual(self.m.pontos, -pts)
        self.assertEqual(self._t("Comer besteira")["deslizes_hoje"], 1)

    def test_evitar_nao_entra_na_sequencia_nem_nas_recorrentes(self):
        from regras import conta_na_sequencia
        self.m.adicionar_tarefa("Varrer", "diaria", "facil")
        self.m.adicionar_tarefa("Roer unha", "outra", "facil", evitar=True)
        self.assertEqual([t["nome"] for t in self.m._diarias_do_dia(date.today())], ["Varrer"])
        self.assertFalse(conta_na_sequencia(self._t("Roer unha")))

    def test_lembrete_da_tarefa(self):
        from regras import hora_valida
        self.m.adicionar_tarefa("Remédio", "diaria", "facil", lembrete="8")
        t = self._t("Remédio")
        self.assertEqual(t["lembrete"], "08:00")
        self.m.editar_tarefa(t["id"], "Remédio", "diaria", "facil")  # sem informar: mantém
        self.assertEqual(self._t("Remédio")["lembrete"], "08:00")
        self.m.editar_tarefa(t["id"], "Remédio", "diaria", "facil", lembrete="")
        self.assertIsNone(self._t("Remédio")["lembrete"])
        self.assertEqual(hora_valida("21h05"), "21:05")
        self.assertIsNone(hora_valida("24:00"))

    def test_limite_nas_recompensas(self):
        self.m.adicionar_tarefa("Ler", "outra", "dificil")
        t = self._t("Ler")
        self.m.alternar_tarefa(t["id"])
        self.m.resgatar_tarefa(t["id"])
        self.m.adicionar_recompensa("Doce", 1, repetivel=True, limite={"vezes": 1, "por": "semana"})
        r = self.m.d["recompensas"][0]
        self.assertEqual(r["limite"], {"vezes": 1, "por": "semana"})
        self.assertTrue(self.m.resgatar(r["id"])[0])
        self.assertEqual(self.m.texto_limite_recompensa(r), "1/1 na semana")
        ok, msg = self.m.resgatar(r["id"])
        self.assertFalse(ok)
        self.assertIn("Limite de 1x por semana", msg)
        self.m.editar_recompensa(r["id"], "Doce", 1, None, True)  # sem informar: mantém
        self.assertEqual(r["limite"], {"vezes": 1, "por": "semana"})
        self.m.editar_recompensa(r["id"], "Doce", 1, None, True, limite=None)
        self.assertTrue(self.m.resgatar(r["id"])[0])
        self.m.adicionar_recompensa("Viagem", 1, repetivel=False, limite={"vezes": 2, "por": "mes"})
        self.assertIsNone(self.m.d["recompensas"][1]["limite"])  # única: o limite não faz sentido

    def test_limite_sincroniza(self):
        import sync
        self.assertIn("limite", sync.CAMPOS["recompensas"])
        self.assertIn("lembrete", sync.CAMPOS["tarefas"])
        self.assertIn("evitar", sync.CAMPOS["tarefas"])

    def test_calendario_de_constancia(self):
        self.m.adicionar_tarefa("Varrer", "diaria", "facil")
        self.m.adicionar_tarefa("Lavar", "diaria", "facil")
        cal = self.m.calendario_constancia(semanas=3)
        self.assertEqual(len(cal), 3)
        self.assertTrue(all(len(c) == 7 for c in cal))
        hoje = date.today().isoformat()
        dia_hoje = next(x for c in cal for x in c if x and x["dia"] == hoje)
        self.assertEqual(dia_hoje["nivel"], 0)
        self.m.alternar_tarefa(self._t("Varrer")["id"])
        self.m.resgatar_tarefa(self._t("Varrer")["id"])
        dia_hoje = next(x for c in self.m.calendario_constancia(3) for x in c if x and x["dia"] == hoje)
        self.assertIn(dia_hoje["nivel"], (1, 2, 3))
        self.assertIn("1 de 2", dia_hoje["texto"])
        self.m.alternar_tarefa(self._t("Lavar")["id"])
        self.m.resgatar_tarefa(self._t("Lavar")["id"])
        dia_hoje = next(x for c in self.m.calendario_constancia(3) for x in c if x and x["dia"] == hoje)
        self.assertEqual(dia_hoje["nivel"], 4)
        ultima = self.m.calendario_constancia(3)[-1]  # a semana atual: hoje está nela, e o que vem depois é futuro
        i = next(k for k, x in enumerate(ultima) if x and x["dia"] == hoje)
        self.assertTrue(all(x is None for x in ultima[i + 1:]))

    def test_exportar_csv(self):
        self.m.adicionar_tarefa("Ler", "outra", "facil")
        t = self._t("Ler")
        self.m.alternar_tarefa(t["id"])
        self.m.resgatar_tarefa(t["id"])
        self.m.adicionar_tarefa("Roer unha", "outra", "facil", evitar=True)
        self.m.alternar_tarefa(self._t("Roer unha")["id"])
        texto = self.m.exportar_csv()
        self.assertTrue(texto.startswith("﻿Data;Hora;Tipo;Descrição;Pontos;Saldo"))
        linhas = texto.strip().splitlines()
        self.assertEqual(len(linhas), 3)
        self.assertIn(";Tarefa;Concluiu: Ler;", linhas[1])
        self.assertIn(";Hábito a evitar;", linhas[2])
        self.assertTrue(linhas[2].endswith(";0"))  # +10 e -10: saldo zero


class LembretesDoDiaTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.m = dados.Dados(os.path.join(self.tmp.name, "dados.json"))
        self.hoje = date.today()

    def tearDown(self):
        self.tmp.cleanup()

    def _nomes(self, dia):
        return sorted(t["nome"] for t in self.m.lembretes_do_dia(dia, self.hoje))

    def test_quem_avisa_hoje_e_nos_proximos_dias(self):
        amanha = self.hoje + timedelta(days=1)
        self.m.adicionar_tarefa("Remédio", "diaria", "facil", lembrete="08:00")
        self.m.adicionar_tarefa("Academia", "diaria", "media", dias=[amanha.weekday()], lembrete="18:00")
        self.m.adicionar_tarefa("Dentista", "outra", "media", lembrete="10:00")
        self.m.adicionar_tarefa("Faxina", "semanal", "media", lembrete="09:00")
        self.m.adicionar_tarefa("Sem lembrete", "diaria", "facil")
        self.assertEqual(self._nomes(self.hoje), ["Dentista", "Faxina", "Remédio"])
        self.assertEqual(self._nomes(amanha), ["Academia", "Dentista", "Faxina", "Remédio"])
        for nome in ("Remédio", "Dentista", "Faxina"):
            t = next(x for x in self.m.d["tarefas"] if x["nome"] == nome)
            self.m.alternar_tarefa(t["id"])
        self.assertEqual(self._nomes(self.hoje), [])  # feitas hoje: não avisam mais hoje
        self.assertIn("Remédio", self._nomes(amanha))  # recorrente: amanhã avisa de novo
        self.assertNotIn("Dentista", self._nomes(amanha))  # outra já feita: acabou
        semana_que_vem = self.m._inicio_semana_de(self.hoje) + timedelta(days=7)
        self.assertIn("Faxina", self._nomes(semana_que_vem))


class AnotacoesTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.m = dados.Dados(os.path.join(self.tmp.name, "dados.json"))

    def tearDown(self):
        self.tmp.cleanup()

    def test_criar_editar_e_manter(self):
        self.m.adicionar_tarefa("Dentista", "outra", "media", notas="  Rua X, 10\r\nLevar exames  ")
        t = self.m.d["tarefas"][0]
        self.assertEqual(t["notas"], "Rua X, 10\nLevar exames")
        self.m.editar_tarefa(t["id"], "Dentista", "outra", "media")  # sem informar: mantém
        self.assertEqual(self.m.d["tarefas"][0]["notas"], "Rua X, 10\nLevar exames")
        self.m.editar_tarefa(t["id"], "Dentista", "outra", "media", notas="x" * 5000)
        self.assertEqual(len(self.m.d["tarefas"][0]["notas"]), 2000)
        self.m.editar_tarefa(t["id"], "Dentista", "outra", "media", notas="")
        self.assertEqual(self.m.d["tarefas"][0]["notas"], "")

    def test_sincroniza_e_migra(self):
        import sync
        self.assertIn("notas", sync.CAMPOS["tarefas"])
        self.m.adicionar_tarefa("Velha", "outra", "facil")
        del self.m.d["tarefas"][0]["notas"]
        self.m.salvar()
        self.assertEqual(dados.Dados(self.m.caminho).d["tarefas"][0]["notas"], "")

    def test_links(self):
        from regras import links_do_texto
        texto = "Veja https://exemplo.com/a?b=1, e www.site.com.br. De novo: https://exemplo.com/a?b=1"
        self.assertEqual(links_do_texto(texto), ["https://exemplo.com/a?b=1", "https://www.site.com.br"])
        self.assertEqual(links_do_texto(""), [])


class NovidadesTresADezTests(unittest.TestCase):
    """Hora em que foi feita, histórico da tarefa, horário produtivo, modelos de rotina e lixeira."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.m = dados.Dados(os.path.join(self.tmp.name, "dados.json"))

    def tearDown(self):
        self.tmp.cleanup()

    def _t(self, nome):
        return next(t for t in self.m.d["tarefas"] if t["nome"] == nome)

    def test_hora_feita_historico_e_horario(self):
        self.m.adicionar_tarefa("Ler", "diaria", "facil")
        t = self._t("Ler")
        self.assertIsNone(t["feita_as"])
        self.m.alternar_tarefa(t["id"])
        self.m.resgatar_tarefa(t["id"])
        self.assertRegex(self._t("Ler")["feita_as"], r"^\d\d:\d\d$")
        h = self.m.historico_da_tarefa(t["id"])
        self.assertEqual((h["total"], h["no_mes"], h["nos_30_dias"], h["sequencia"]), (1, 1, 1, 1))
        self.assertEqual(h["vezes"][0][0], date.today().strftime("%d/%m/%Y"))
        prod = self.m.horario_produtivo()
        self.assertEqual(prod["total"], 1)
        self.assertEqual(prod["parte"], 1.0)
        self.assertIsNone(dados.Dados(os.path.join(self.tmp.name, "outro.json")).horario_produtivo())

    def test_modelos_de_rotina(self):
        self.m.adicionar_tarefa("Cama", "diaria", "facil", lembrete="07:00", subtarefas=["Lençol"])
        self.m.adicionar_tarefa("Café", "diaria", "facil", notas="sem açúcar")
        ids = [t["id"] for t in self.m.d["tarefas"]]
        ok, msg = self.m.salvar_modelo("Rotina da manhã", ids)
        self.assertTrue(ok, msg)
        modelo = self.m.modelos()[0]
        self.assertEqual([x["nome"] for x in modelo["tarefas"]], ["Cama", "Café"])
        ok, msg = self.m.aplicar_modelo(modelo["id"])
        self.assertIn("0 tarefas criadas; 2 já existiam", msg)  # não duplica
        for i in ids:
            self.m.remover_tarefa(i)
        ok, msg = self.m.aplicar_modelo(modelo["id"])
        self.assertIn("2 tarefas criadas", msg)
        cama = self._t("Cama")
        self.assertEqual((cama["lembrete"], [s["nome"] for s in cama["subtarefas"]]), ("07:00", ["Lençol"]))
        self.assertEqual(self._t("Café")["notas"], "sem açúcar")
        self.assertFalse(self.m.salvar_modelo("", ids)[0])
        self.m.remover_modelo(modelo["id"])
        self.assertEqual(self.m.modelos(), [])

    def test_lixeira(self):
        self.m.adicionar_tarefa("Velha", "outra", "facil")
        self.m.adicionar_recompensa("Pizza", 50)
        t, r = self._t("Velha"), self.m.d["recompensas"][0]
        self.m.remover_tarefa(t["id"])
        self.m.remover_recompensa(r["id"])
        self.assertEqual([(e["lista"], e["item"]["nome"]) for e in self.m.lixeira()],
                         [("recompensas", "Pizza"), ("tarefas", "Velha")])
        ok, msg = self.m.restaurar_da_lixeira("tarefas", t["id"])
        self.assertTrue(ok, msg)
        self.assertNotIn(t["id"], self.m.d["removidos"]["tarefas"])
        self.assertEqual([e["item"]["nome"] for e in self.m.lixeira()], ["Pizza"])
        self.assertFalse(self.m.restaurar_da_lixeira("tarefas", t["id"])[0])
        # mais de 30 dias: some
        self.m.d["lixeira"][0]["removida_em"] = (date.today() - timedelta(days=31)).isoformat() + "T10:00:00"
        self.assertEqual(self.m.lixeira(), [])
        self.m.remover_tarefa(t["id"])
        self.assertEqual(self.m.esvaziar_lixeira(), 1)
        self.assertEqual(self.m.lixeira(), [])

    def test_desfazer_remocao_tira_da_lixeira(self):
        self.m.adicionar_tarefa("X", "outra", "facil")
        t = self._t("X")
        self.m.remover_tarefa(t["id"])
        self.m.restaurar_tarefa(t["id"])
        self.assertEqual(self.m.lixeira(), [])

    def test_sincronizacao_de_modelos_e_lixeira(self):
        import copy
        import sync
        self.m.adicionar_tarefa("Comum", "outra", "facil")
        outro = copy.deepcopy(self.m.d)
        self.m.salvar_modelo("Rotina", [self._t("Comum")["id"]])
        juntos = sync.mesclar(outro, self.m.d)
        self.assertEqual([m["nome"] for m in juntos["modelos"]], ["Rotina"])
        # um aparelho antigo, sem "modelos" nos dados, continua sincronizando
        antigo = copy.deepcopy(outro)
        antigo.pop("modelos", None)
        antigo["removidos"].pop("modelos", None)
        self.assertEqual(len(sync.mesclar(self.m.d, antigo)["modelos"]), 1)
        # removida no outro aparelho: aqui vai para a lixeira
        comum = self._t("Comum")["id"]
        dados_outro = dados.Dados(os.path.join(self.tmp.name, "outro.json"))
        dados_outro.d = copy.deepcopy(self.m.d)
        dados_outro.remover_tarefa(comum)
        juntos = sync.mesclar(self.m.d, dados_outro.d)
        self.assertFalse(any(t["id"] == comum for t in juntos["tarefas"]))
        self.assertTrue(any(e["item"]["id"] == comum for e in juntos["lixeira"]))


class GeraisFixarPausarTests(unittest.TestCase):
    """Fixar no topo, pausar até uma data, bônus por sequência da tarefa, resumo da semana e criar várias."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.m = dados.Dados(os.path.join(self.tmp.name, "dados.json"))

    def tearDown(self):
        self.tmp.cleanup()

    def _t(self, nome):
        return next(t for t in self.m.d["tarefas"] if t["nome"] == nome)

    def _feita_em(self, t, dia):
        e = self.m._evento("concluir", f"Concluiu: {t['nome']}", 5, tarefa=t["id"],
                           periodo=regras.periodo_da_tarefa(self.m.d, t, dia))
        e["ts"] = f"{dia.isoformat()}T09:00:00.000-03:00"

    def test_fixada_vem_primeiro_em_qualquer_ordem(self):
        for nome in ("Ana", "Bia", "Caio"):
            self.m.adicionar_tarefa(nome, "outra", "facil")
        self.assertTrue(self.m.fixar_tarefa(self._t("Caio")["id"]))
        self.assertEqual([t["nome"] for t in self.m.tarefas_em_ordem(self.m.d["tarefas"])], ["Caio", "Ana", "Bia"])
        self.assertFalse(self.m.fixar_tarefa(self._t("Caio")["id"]))
        self.assertEqual(self.m.tarefas_em_ordem(self.m.d["tarefas"])[0]["nome"], "Ana")

    def test_pausada_some_de_hoje_nao_quebra_a_sequencia_e_volta_sozinha(self):
        self.m.adicionar_tarefa("Academia", "diaria", "facil", lembrete="07:00")
        t = self._t("Academia")
        hoje = date.today()
        ok, msg = self.m.pausar_tarefa(t["id"], hoje + timedelta(days=3))
        self.assertTrue(ok, msg)
        self.assertFalse(self.m.tarefa_visivel_hoje(t))
        self.assertEqual(self.m._diarias_do_dia(hoje), [])
        self.assertNotIn(t, self.m.lembretes_do_dia(hoje))
        self.assertIn(t, self.m.lembretes_do_dia(hoje + timedelta(days=4)))
        self.assertEqual(self.m._diarias_do_dia(hoje + timedelta(days=4)), [t])
        self.assertFalse(self.m.pausar_tarefa(t["id"], hoje - timedelta(days=1))[0])
        self.assertFalse(self.m.pausar_tarefa(t["id"], hoje + timedelta(days=400))[0])
        self.assertTrue(self.m.pausar_tarefa(t["id"], None)[0])
        self.assertTrue(self.m.tarefa_visivel_hoje(t))

    def test_bonus_por_sequencia_da_propria_tarefa(self):
        self.m.adicionar_tarefa("Ler", "diaria", "facil")
        t = self._t("Ler")
        hoje = date.today()
        for i in range(1, 7):  # 6 dias seguidos antes de hoje: hoje é o 7º
            self._feita_em(t, hoje - timedelta(days=i))
        regras.reconstruir(self.m.d)
        self.assertEqual(self.m.sequencia_da_tarefa(t, hoje - timedelta(days=1)), 6)
        pts = self.m.pontos_da_tarefa(t)
        self.m.alternar_tarefa(t["id"])
        ok, msg = self.m.resgatar_tarefa(t["id"])
        self.assertIn("+10% por 7 dias seguidos", msg)
        ev = next(e for e in self.m.d["eventos"] if e.get("bonus_seq"))
        self.assertEqual(ev["pontos"], pts + max(1, round(pts * 0.1)))
        self.assertEqual(self.m.historico_da_tarefa(t["id"])["sequencia"], 7)
        # dá para desligar
        self.m.d["config"]["sequencia"]["bonus_tarefa"] = False
        self.assertEqual(self.m._bonus_sequencia(t, hoje + timedelta(days=1)), (0, 0))
        self.assertEqual(regras.bonus_da_sequencia_da_tarefa(30), 20)
        self.assertEqual(regras.bonus_da_sequencia_da_tarefa(150), 30)
        self.assertEqual(regras.bonus_da_sequencia_da_tarefa(6), 0)

    def test_dia_sem_agendamento_nao_quebra_a_sequencia_da_tarefa(self):
        hoje = date.today()
        ontem, anteontem = hoje - timedelta(days=1), hoje - timedelta(days=2)
        # agendada só hoje e anteontem: ontem é neutro
        self.m.adicionar_tarefa("Piano", "diaria", "facil", dias=[hoje.weekday(), anteontem.weekday()])
        t = self._t("Piano")
        self._feita_em(t, anteontem)
        self._feita_em(t, hoje)
        regras.reconstruir(self.m.d)
        self.assertEqual(self.m.sequencia_da_tarefa(t, hoje), 2)
        self.assertNotEqual(ontem.weekday(), hoje.weekday())

    def test_resumo_da_semana(self):
        from datetime import datetime
        self.m.adicionar_tarefa("Ler", "diaria", "facil")
        t = self._t("Ler")
        inicio = self.m._inicio_semana_de(date.today()) - timedelta(days=7)
        t["criada_em"] = (inicio - timedelta(days=30)).isoformat() + "T08:00:00"
        self._feita_em(t, inicio + timedelta(days=1))
        self._feita_em(t, inicio + timedelta(days=2))
        regras.reconstruir(self.m.d)
        r = self.m.resumo_da_semana(inicio)
        self.assertEqual((r["pontos"], r["tarefas"]), (10, 2))
        self.assertEqual(r["melhor_dia"][0], inicio + timedelta(days=1))
        self.assertEqual(r["esquecida"]["nome"], "Ler")
        self.assertEqual((r["esquecida"]["feitas"], r["esquecida"]["programadas"]), (2, 7))
        linhas = self.m.texto_resumo_da_semana(r)
        self.assertTrue(linhas[1].startswith("10 pontos · 2 tarefas"))
        self.assertTrue(any("Mais esquecida: Ler (2 de 7 dias)" in x for x in linhas))
        # a partir das 18h do último dia, o resumo é da semana atual
        ultimo = self.m._inicio_semana_de(date.today()) + timedelta(days=6)
        self.assertEqual(self.m.semana_do_resumo(datetime.combine(ultimo, datetime.min.time()).replace(hour=19)),
                         ultimo - timedelta(days=6))
        self.assertEqual(self.m.semana_do_resumo(datetime.combine(ultimo, datetime.min.time()).replace(hour=10)),
                         ultimo - timedelta(days=13))

    def test_criar_varias_colando_uma_lista(self):
        self.m.adicionar_tarefa("Ler", "outra", "facil")
        texto = "- Beber água\n\n• Alongar\r\nler\nAlongar\n   "
        self.assertEqual(self.m.linhas_de_tarefas(texto), 4)
        self.assertEqual(self.m.adicionar_varias(texto, "diaria", "media"), (2, 2))
        self.assertEqual(self._t("Beber água")["tipo"], "diaria")
        self.assertEqual(self._t("Alongar")["dificuldade"], "media")

    def test_fixada_e_pausa_sincronizam(self):
        self.m.adicionar_tarefa("Ler", "diaria", "facil")
        outro = copy.deepcopy(self.m.d)
        t = next(x for x in outro["tarefas"] if x["nome"] == "Ler")
        t["fixada"], t["pausada_ate"] = True, (date.today() + timedelta(days=2)).isoformat()
        t["modificado_em"] = "2999-01-01T00:00:00.000-03:00"
        r = sync.mesclar(self.m.d, outro)
        t2 = next(x for x in r["tarefas"] if x["nome"] == "Ler")
        self.assertTrue(t2["fixada"])
        self.assertEqual(t2["pausada_ate"], t["pausada_ate"])


class OtimizacoesTests(unittest.TestCase):
    """Abertura rápida (sem recalcular quando nada mudou), índice de conclusões por tarefa e gravação em lote."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.caminho = os.path.join(self.tmp.name, "dados.json")
        self.m = dados.Dados(self.caminho)
        for nome in ("Ler", "Correr"):
            self.m.adicionar_tarefa(nome, "diaria", "facil")
        t = self.m.d["tarefas"][0]
        self.m.alternar_tarefa(t["id"])
        self.m.resgatar_tarefa(t["id"])

    def tearDown(self):
        self.tmp.cleanup()

    def _abrir_contando(self):
        from unittest import mock
        import dados_persistencia
        with mock.patch.object(dados_persistencia, "reconstruir", wraps=dados_persistencia.reconstruir) as r:
            outro = dados.Dados(self.caminho)
        return outro, r.call_count

    def test_abre_sem_recalcular_quando_nada_mudou(self):
        outro, chamadas = self._abrir_contando()
        self.assertEqual(chamadas, 0)
        self.assertEqual(outro.pontos, self.m.pontos)
        self.assertEqual([t["concluida"] for t in outro.d["tarefas"]], [t["concluida"] for t in self.m.d["tarefas"]])
        self.assertTrue(regras.derivados_em_dia(outro.d))

    def test_recalcula_se_o_dia_ou_as_tarefas_mudaram(self):
        import json
        with open(self.caminho, encoding="utf-8") as f:
            bruto = json.load(f)
        bruto["derivados"]["dia"] = "2000-01-01"
        with open(self.caminho, "w", encoding="utf-8") as f:
            json.dump(bruto, f)
        self.assertEqual(self._abrir_contando()[1], 1)
        bruto["derivados"]["dia"] = date.today().isoformat()
        bruto["tarefas"][0]["limite"] = {"vezes": 3, "por": "semana"}
        with open(self.caminho, "w", encoding="utf-8") as f:
            json.dump(bruto, f)
        self.assertEqual(self._abrir_contando()[1], 1)

    def test_recalcula_se_ha_evento_novo_no_arquivo(self):
        e = self.m._evento("bonus", "x", 3, dia=date.today().isoformat(), dias=1)
        with open(self.m.caminho_eventos, "a", encoding="utf-8") as f:
            f.write(self.m._linha_evento(e))
        outro, chamadas = self._abrir_contando()
        self.assertEqual(chamadas, 1)

    def test_indice_de_conclusoes_acompanha_os_eventos(self):
        t = self.m.d["tarefas"][1]
        self.assertEqual(regras.conclusoes_por_tarefa(self.m.d).get(t["id"], []), [])
        self.m.alternar_tarefa(t["id"])
        self.m.resgatar_tarefa(t["id"])
        self.assertEqual(len(regras.conclusoes_por_tarefa(self.m.d)[t["id"]]), 1)
        self.assertEqual(self.m.historico_da_tarefa(t["id"])["total"], 1)
        self.m.alternar_tarefa(t["id"])  # desfaz
        self.assertNotIn(t["id"], regras.conclusoes_por_tarefa(self.m.d))

    def test_lote_grava_uma_vez(self):
        from unittest import mock
        with mock.patch.object(self.m, "_salvar_agora", wraps=self.m._salvar_agora) as gravar:
            with self.m.lote():
                t = self.m.d["tarefas"][1]
                self.m.alternar_tarefa(t["id"])
                with self.m.lote():
                    self.m.resgatar_tarefa(t["id"])
                self.assertEqual(gravar.call_count, 0)
            self.assertEqual(gravar.call_count, 1)
        self.assertEqual(dados.Dados(self.caminho).pontos, self.m.pontos)


class QuantidadeEDesfazerTests(unittest.TestCase):
    """Tarefa com quantidade (meta numérica), gráfico por mês e desfazer qualquer ação."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.m = dados.Dados(os.path.join(self.tmp.name, "dados.json"))

    def tearDown(self):
        self.tmp.cleanup()

    def _t(self, nome):
        return next(t for t in self.m.d["tarefas"] if t["nome"] == nome)

    def test_quantidade_soma_e_marca_ao_chegar_na_meta(self):
        self.m.adicionar_tarefa("Beber água", "diaria", "facil", quantidade={"meta": "2000", "unidade": "ml"})
        t = self._t("Beber água")
        self.assertEqual(t["quantidade"], {"meta": 2000.0, "unidade": "ml"})
        self.assertEqual(regras.texto_quantidade(t), "0/2000 ml")
        self.assertFalse(self.m.registrar_progresso(t["id"], "abc")[0])
        ok, msg = self.m.registrar_progresso(t["id"], "500")
        self.assertTrue(ok)
        self.assertIn("500/2000 ml", msg)
        self.m.registrar_progresso(t["id"], "1000")
        self.assertTrue(self.m.desfazer_progresso(t["id"])[0])
        self.assertEqual(self._t("Beber água")["progresso"], 500)
        ok, msg = self.m.registrar_progresso(t["id"], "1500,5")
        self.assertIn("Meta atingida", msg)
        t = self._t("Beber água")
        self.assertTrue(t["resgate_pendente"])
        self.assertFalse(self.m.registrar_progresso(t["id"], "1")[0])  # já bateu a meta
        self.m.desfazer_progresso(t["id"])  # voltou para baixo da meta: desmarca
        self.assertFalse(self._t("Beber água").get("resgate_pendente"))
        self.m.registrar_progresso(t["id"], "2000")
        ok, msg = self.m.resgatar_tarefa(t["id"])
        self.assertTrue(ok)
        self.assertGreater(self.m.pontos, 0)
        # os registros não aparecem no histórico (só a conclusão)
        self.assertFalse(any(h["tipo"] == "progresso" for h in self.m.historico_exibicao()))

    def test_quantidade_sincroniza_somando_os_dois_aparelhos(self):
        self.m.adicionar_tarefa("Ler", "diaria", "facil", quantidade={"meta": 20, "unidade": "páginas"})
        t = self._t("Ler")
        outro = copy.deepcopy(self.m.d)
        self.m.registrar_progresso(t["id"], 5)
        outro_dados = dados.Dados(os.path.join(self.tmp.name, "outro.json"))
        outro_dados.d = outro
        outro_dados.registrar_progresso(t["id"], 7)
        r = sync.mesclar(self.m.d, outro_dados.d)
        self.assertEqual(next(x for x in r["tarefas"] if x["id"] == t["id"])["progresso"], 12)

    def test_quantidade_nao_vale_com_limite_nem_habito(self):
        self.m.adicionar_tarefa("X", "diaria", "facil", limite={"vezes": 3, "por": "semana"}, quantidade={"meta": 5})
        self.m.adicionar_tarefa("Y", "outra", "facil", evitar=True, quantidade={"meta": 5})
        self.assertIsNone(self._t("X")["quantidade"])
        self.assertIsNone(self._t("Y")["quantidade"])
        self.assertIsNone(regras.quantidade_valida({"meta": "0"}))
        self.assertEqual(regras.fmt_quantidade(1.5), "1,5")

    def test_serie_por_mes(self):
        from datetime import date as d_
        self.m.d["estatisticas"]["dias"] = {"2026-01-10": {"ganhos": 30, "tarefas": 3},
                                            "2026-01-20": {"ganhos": 10, "tarefas": 1},
                                            "2025-12-31": {"ganhos": 5, "tarefas": 1}}
        serie = self.m.serie_meses(3, hoje=d_(2026, 2, 5))
        self.assertEqual(serie, [("dez/25", 5), ("jan/26", 40), ("fev/26", 0)])

    def test_desfazer_marcar_resgatar_remover_e_resgate_de_recompensa(self):
        self.m.adicionar_tarefa("Ler", "outra", "facil")
        t = self._t("Ler")
        self.assertEqual(self.m.pode_desfazer(), "a criação de “Ler”")
        self.m.alternar_tarefa(t["id"])
        self.m.resgatar_tarefa(t["id"])
        pontos = self.m.pontos
        self.assertGreater(pontos, 0)
        self.assertEqual(self.m.pode_desfazer(), "o resgate de “Ler”")
        ok, msg = self.m.desfazer_acao()
        self.assertTrue(ok, msg)
        self.assertEqual(self.m.pontos, 0)
        self.assertTrue(self._t("Ler")["resgate_pendente"])  # volta a aguardar resgate
        self.m.desfazer_acao()  # desfaz a marcação
        self.assertFalse(self._t("Ler").get("resgate_pendente"))
        self.m.remover_tarefa(t["id"])
        self.assertTrue(self.m.desfazer_acao()[0])
        self.assertIsNotNone(self.m._achar("tarefas", t["id"]))
        self.assertNotIn(t["id"], self.m.d["removidos"]["tarefas"])
        self.m.desfazer_acao()  # desfaz a criação
        self.assertIsNone(self.m._achar("tarefas", t["id"]))
        self.assertIsNone(self.m.pode_desfazer())
        self.assertFalse(self.m.desfazer_acao()[0])

    def test_desfazer_resgate_de_recompensa_e_refazer_o_que_foi_anulado(self):
        self.m.adicionar_tarefa("Ler", "outra", "facil")
        t = self._t("Ler")
        self.m.alternar_tarefa(t["id"])
        self.m.resgatar_tarefa(t["id"])
        pontos = self.m.pontos
        self.m.adicionar_recompensa("Doce", 1)
        r = next(x for x in self.m.d["recompensas"] if x["nome"] == "Doce")
        self.assertTrue(self.m.resgatar(r["id"])[0])
        self.assertEqual(self.m.pontos, pontos - 1)
        self.m.desfazer_acao()
        self.assertEqual(self.m.pontos, pontos)
        # desmarcar a já resgatada anula os pontos; desfazer isso devolve (refaz a conclusão)
        self.m.alternar_tarefa(t["id"])
        self.assertEqual(self.m.pontos, 0)
        self.m.desfazer_acao()
        self.assertEqual(self.m.pontos, pontos)
        self.assertTrue(self._t("Ler")["concluida"])

    def test_nao_desfaz_se_os_pontos_ja_foram_gastos(self):
        self.m.adicionar_tarefa("Ler", "outra", "facil")
        t = self._t("Ler")
        self.m.alternar_tarefa(t["id"])
        self.m.resgatar_tarefa(t["id"])
        self.m.adicionar_recompensa("Doce", self.m.pontos)
        r = next(x for x in self.m.d["recompensas"] if x["nome"] == "Doce")
        self.m.resgatar(r["id"])
        pilha = self.m._desfazer_pilha
        entrada_resgate_tarefa = pilha[-3]  # resgate da tarefa (antes: criar e resgatar a recompensa)
        pilha[:] = [entrada_resgate_tarefa]
        ok, msg = self.m.desfazer_acao()
        self.assertFalse(ok)
        self.assertIn("gastos", msg)
        self.assertEqual(self.m.pontos, 0)

    def test_sincronizacao_invalida_a_pilha(self):
        self.m.adicionar_tarefa("Ler", "outra", "facil")
        self.m.d = sync.mesclar(self.m.d, copy.deepcopy(self.m.d))
        self.assertIsNone(self.m.pode_desfazer())


class ReconstrucaoIncrementalTests(unittest.TestCase):
    """A conta incremental (só os eventos novos) tem que dar exatamente o mesmo que a conta do zero."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.m = dados.Dados(os.path.join(self.tmp.name, "dados.json"))

    def tearDown(self):
        self.tmp.cleanup()

    def _confere(self):
        import json
        # o selo "derivados" pode estar velho quando a ação não recalcula (ex.: só marcar): fica de fora; ao abrir,
        # selo diferente = conta do zero (o lado seguro)
        atual = json.loads(json.dumps({k: v for k, v in self.m.d.items() if k != "derivados"}, sort_keys=True, default=str))
        copia = copy.deepcopy(self.m.d)
        guardados = dict(regras._INCREMENTAL), dict(regras._ULTIMA_ANALISE)
        regras.reconstruir(copia, completa=True)
        regras._INCREMENTAL.clear()  # devolve o estado incremental dos dados de verdade (a cópia não pode trocá-lo)
        regras._INCREMENTAL.update(guardados[0])
        regras._ULTIMA_ANALISE.clear()
        regras._ULTIMA_ANALISE.update(guardados[1])
        copia.pop("derivados")
        self.assertEqual(atual, json.loads(json.dumps(copia, sort_keys=True, default=str)))

    def test_sequencia_aleatoria_de_acoes_da_o_mesmo_resultado(self):
        import random
        aleatorio = random.Random(int(os.environ.get("LT_SEMENTE", "42")))
        m = self.m
        m.adicionar_tarefa("Ler", "diaria", "facil")
        m.adicionar_tarefa("Correr", "diaria", "media")
        m.adicionar_tarefa("Água", "diaria", "facil", quantidade={"meta": 4, "unidade": "copos"})
        m.adicionar_tarefa("Limite", "diaria", "facil", limite={"vezes": 2, "por": "dia"})
        m.adicionar_tarefa("Semana", "semanal", "dificil")
        m.adicionar_tarefa("Doce", "outra", "facil", evitar=True)
        m.adicionar_recompensa("Filme", 5, repetivel=True)
        acoes = 0
        for _ in range(120):
            t = aleatorio.choice(m.d["tarefas"])
            escolha = aleatorio.random()
            if t.get("quantidade"):
                m.registrar_progresso(t["id"], aleatorio.choice([1, 2])) if escolha < .7 else m.desfazer_progresso(t["id"])
            elif escolha < .5:
                m.alternar_tarefa(t["id"])
            elif escolha < .75:
                m.resgatar_tarefa(t["id"])
            elif escolha < .85:
                if m.d["recompensas"]:  # o desfazer pode ter tirado a recompensa criada no começo
                    m.resgatar(m.d["recompensas"][0]["id"])
            elif escolha < .9:
                m.desfazer_acao()
            else:
                m.resgatar_todas()
            acoes += 1
            self._confere()
        self.assertEqual(acoes, 120)

    def test_usa_o_caminho_incremental_ao_marcar(self):
        from unittest import mock
        self.m.adicionar_tarefa("Ler", "outra", "facil")
        t = self.m.d["tarefas"][0]
        self.m.alternar_tarefa(t["id"])
        with mock.patch.object(regras, "_reconstrucao_completa", wraps=regras._reconstrucao_completa) as completa:
            self.m.resgatar_tarefa(t["id"])
            self.assertEqual(completa.call_count, 0)
            import time
            time.sleep(0.003)  # outro milissegundo: no mesmo, a ordem depende do id e a conta do zero é o seguro
            self.m.alternar_tarefa(t["id"])  # desmarcar cria um "desfazer": tira só aquele evento da conta
            self.assertEqual(completa.call_count, 0)
            # desfazer o desmarcar "refaz" a conclusão com a data antiga (conta do zero, ou incremental se tudo
            # caiu no mesmo milissegundo): o resultado tem que ser o mesmo nos dois casos
            self.m.desfazer_acao()
        self._confere()

    def test_sincronizacao_continua_a_conta_e_da_o_mesmo_resultado(self):
        import random
        aleatorio = random.Random(int(os.environ.get("LT_SEMENTE", "7")))
        pc = self.m
        for nome in ("Ler", "Correr", "Meditar"):
            pc.adicionar_tarefa(nome, "diaria", "facil")
        cel = dados.Dados(os.path.join(self.tmp.name, "cel.json"))
        cel.d = sync.novo_aparelho_a_partir_de(pc.d)
        for rodada in range(25):
            for aparelho in (pc, cel):
                t = aleatorio.choice(aparelho.d["tarefas"])
                (aparelho.alternar_tarefa if aleatorio.random() < .6 else aparelho.resgatar_tarefa)(t["id"])
            regras.reconstruir(pc.d)  # o PC com a conta em dia, como no programa
            pc.d = sync.mesclar(pc.d, cel.d)
            self.m = pc
            self._confere()
            cel.d = sync.mesclar(cel.d, pc.d)
        self.assertEqual(pc.pontos, cel.pontos)


class AberturaConfiavelTests(unittest.TestCase):
    """Ao abrir: se o arquivo de eventos é exatamente o que foi gravado (selo), não confere evento por evento."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.caminho = os.path.join(self.tmp.name, "dados.json")
        self.m = dados.Dados(self.caminho)
        for nome in ("Ler", "Correr"):
            self.m.adicionar_tarefa(nome, "outra", "facil")
            t = self.m.d["tarefas"][-1]
            self.m.alternar_tarefa(t["id"])
            self.m.resgatar_tarefa(t["id"])

    def tearDown(self):
        self.tmp.cleanup()

    def _abrir_contando(self):
        from unittest import mock
        import dados_persistencia
        with mock.patch.object(dados_persistencia.PersistenciaMixin, "_evento_valido",
                               wraps=dados_persistencia.PersistenciaMixin._evento_valido) as valido:
            outro = dados.Dados(self.caminho)
        return outro, valido.call_count

    def test_arquivo_igual_ao_gravado_nao_e_conferido_de_novo(self):
        outro, conferidos = self._abrir_contando()
        self.assertEqual(conferidos, 0)
        self.assertEqual(outro.pontos, self.m.pontos)
        self.assertEqual(len(outro.d["eventos"]), len(self.m.d["eventos"]))

    def test_arquivo_mexido_por_fora_e_conferido(self):
        with open(self.m.caminho_eventos, "ab") as f:
            f.write(b'{"id": 5}\n')
        outro, conferidos = self._abrir_contando()
        self.assertGreater(conferidos, 0)
        self.assertEqual(outro.pontos, self.m.pontos)  # a linha estranha é ignorada

    def test_selo_acompanha_acrescimos_e_reescrita(self):
        import json
        t = self.m.d["tarefas"][0]
        self.m.alternar_tarefa(t["id"])  # desmarcar: "desfazer" no fim (acréscimo)
        self.assertEqual(self._abrir_contando()[1], 0)
        self.m._reescrever_eventos = True
        self.m.salvar()  # reescrita completa
        outro, conferidos = self._abrir_contando()
        self.assertEqual(conferidos, 0)
        with open(self.caminho, encoding="utf-8") as f:
            self.assertTrue(json.load(f)["eventos_selo"]["ordenado"])
        self.assertEqual(outro.pontos, self.m.pontos)
