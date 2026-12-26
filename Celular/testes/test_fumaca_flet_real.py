"""Fumaça com o Flet DE VERDADE (roda só onde o Flet está instalado: o job "fumaca-flet" do CI e o seu PC, se tiver o Flet).

O teste com Flet de mentira (test_telas_fumaca.py) confere nomes e métodos, mas aceita qualquer argumento. Aqui as telas são
montadas com os controles reais do Flet instalado: um argumento que a versão não aceita mais (o erro típico ao trocar de
versão do Flet) aparece como TypeError/AttributeError. A página é simulada (não abre janela nem servidor).
Não confere a aparência; só que nada quebra ao montar."""
import os
import sys
import tempfile
import unittest

try:
    import flet as t_ft
except ImportError:  # sem o Flet: estes testes são pulados
    t_ft = None
from unittest import mock

try:
    import flet  # noqa: F401
    TEM_FLET = True
except ImportError:
    TEM_FLET = False

MODULOS = ("tela", "tela_base", "tela_tarefas", "tela_recompensas", "tela_mais", "tela_dados")


@unittest.skipUnless(TEM_FLET, "o Flet não está instalado (a fumaça com Flet de mentira cobre os nomes)")
class FumacaFletRealTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        os.environ["LT_DADOS"] = self.tmp.name
        self.antes = {k: sys.modules.get(k) for k in MODULOS}
        for k in MODULOS:
            sys.modules.pop(k, None)
        import tela
        pagina = mock.MagicMock()
        pagina.services = []
        self.tela = tela.Tela(pagina, tela.caminho_dados())

    def tearDown(self):
        for k, v in self.antes.items():
            if v is None:
                sys.modules.pop(k, None)
            else:
                sys.modules[k] = v
        os.environ.pop("LT_DADOS", None)
        self.tmp.cleanup()

    def test_monta_todas_as_abas_e_sub_telas(self):
        t = self.tela
        for nome, tipo in (("Ler", "diaria"), ("Correr", "semanal"), ("Pagar conta", "outra")):
            t.dados.adicionar_tarefa(nome, tipo, "facil")
        for aba in range(4):
            t.aba, t.sub = aba, None
            t.render()
        t.aba = 3
        for sub in ("historico", "config", "dados"):
            t.sub = sub
            t.render()
        t.sub = None

    def test_tarefa_complementar_pelo_formulario(self):
        t = self.tela
        salvos = []
        t.dialogo = lambda titulo, conteudo, ao_salvar, texto_ok="Salvar": salvos.append(ao_salvar)
        t.dados.adicionar_tarefa("Banho", "diaria", "facil")
        banho = t.dados.d["tarefas"][-1]["id"]
        t.dialogo_tarefa()
        t.campos["nome"].value, t.campos["origem"].value = "Trocar toalha", banho
        t.campos["vezes_gatilho"].value = "3"
        salvos[-1]()
        toalha = t.dados.d["tarefas"][-1]
        self.assertEqual(t.dados.texto_gatilho(toalha), "Após 3× Banho (0/3)")
        t.aba, t.sub, t.tipo = 0, None, "diaria"
        t.render()

    def test_aba_saude_agua_e_academia(self):
        t = self.tela
        t.aba, t.sub = 4, None
        t.render()
        self.assertEqual(t.nav.selected_index, 1)  # entre Tarefas e Mais
        t.ir_aba(2)
        self.assertEqual(t.nav.selected_index, 2)
        t.dados.registrar_agua(500)
        treino = t.dados.salvar_treino(None, "A", [0])
        t.dados.salvar_exercicio(treino, None, {"nome": "Esteira", "tipo": "cardio", "tempo": "20"})
        t.saude_parte = "academia"
        t.render()
        dados = t.dados.treinos()[0]
        for abrir in (lambda: t.dialogo_treino(dados), lambda: t.dialogo_exercicio(treino, dados["exercicios"][0]),
                      lambda: t.dialogo_evolucao(dados["exercicios"][0])):
            abrir()

    def test_marcar_resgatar_e_redesenhar_a_lista_de_tarefas(self):
        t = self.tela
        t.tipo = "outra"
        for nome in ("A", "B"):
            t.dados.adicionar_tarefa(nome, "outra", "facil")
        t.aba, t.sub = 0, None
        t.render()
        primeira = t.dados.d["tarefas"][0]["id"]
        t.alternar(primeira)  # marca: só o cartão dela é refeito
        t.render()
        self.assertTrue(t.dados.d["tarefas"][0]["resgate_pendente"])
        t.resgatar_todas()
        t.render()
        self.assertGreater(t.dados.pontos, 0)

    def test_semanal_concluida_reativar_e_concluir_de_novo(self):
        t = self.tela
        t.tipo = "semanal"
        t.dados.adicionar_tarefa("Varrer", "semanal", "facil")
        id_ = t.dados.d["tarefas"][0]["id"]
        t.aba, t.sub = 0, None
        t.alternar(id_)
        t.resgatar_tarefa(id_)
        for estado in ("concluidas", "abertas"):  # cartão com o botão Reativar e, depois, com "2ª vez nesta semana"
            t.estado_tarefas = estado
            t.render()
            if estado == "concluidas":
                t.reativar_tarefa(id_)
        tarefa = t.dados.d["tarefas"][0]
        self.assertFalse(tarefa["concluida"])
        t.alternar(id_)
        t.resgatar_tarefa(id_)
        self.assertEqual(t.dados.pontos, 2 * t.dados.pontos_da_tarefa(tarefa))

    def test_semanal_com_limite_desfazer_reativacao_estatisticas_e_lembrete(self):
        t = self.tela
        t.tipo = "semanal"
        t.dados.adicionar_tarefa("Academia", "semanal", "facil", limite={"vezes": 3, "por": "semana"})
        t.dados.adicionar_tarefa("Varrer", "semanal", "facil")
        ids = {x["nome"]: x["id"] for x in t.dados.d["tarefas"]}
        t.aba, t.sub = 0, None
        t.registrar(ids["Academia"])
        t.alternar(ids["Varrer"])
        t.resgatar_tarefa(ids["Varrer"])
        t.reativar_tarefa(ids["Varrer"])
        t.render()  # Em aberto: Varrer com "Desfazer reativação" no menu, Academia com "+" e "1 de 3 na semana"
        t.desfazer_reativacao(ids["Varrer"])
        self.assertTrue(t.dados._achar("tarefas", ids["Varrer"])["concluida"])
        t.dialogo_tarefa(ids["Academia"])  # formulário com "Vezes por semana"
        self.assertEqual(t.campos["vezes_semana"].value, "3")
        t.aba = 2  # estatísticas com o quadro das semanais
        t.render()
        t.dados.adicionar_tarefa("Lavar", "semanal", "facil")
        t.dados.alternar_tarefa(t.dados.d["tarefas"][-1]["id"])  # aguardando resgate
        import preferencias
        with mock.patch.object(preferencias, "HORA_LEMBRETE", 0), \
                mock.patch.object(preferencias.lembrete_resgate, "__defaults__", (None, 0)):
            t.lembrar_resgate()
        self.assertTrue(t.prefs.get("lembrete_resgate_dia"))

    def test_busca_ordem_e_desfazer_remocao(self):
        t = self.tela
        t.tipo = "outra"
        for nome, dif in (("Lavar louça", "facil"), ("Lavar carro", "dificil"), ("Passear", "media")):
            t.dados.adicionar_tarefa(nome, "outra", dif)
        t.aba, t.sub = 0, None
        t.render()
        campo = t._campo_busca  # o campo de busca fica sempre à mostra, na linha da ordem
        self.assertIsNotNone(campo.on_change)  # filtra enquanto digita
        # Digitar não pode redesenhar a tela (no aparelho isso fechava o teclado a cada letra): só os cartões mudam.
        lista_na_tela = t.corpo.content.content
        cabecalho, botao, filtros = t.cabecalho_box.content, t.page.floating_action_button, list(lista_na_tela.controls[:3])
        telas_antes = len(t.tempos_de_tela)
        campo.value = "LOUCA"
        campo.on_change(mock.MagicMock(control=campo))
        self.assertEqual(t.busca_tarefas, "LOUCA")
        self.assertIs(t.corpo.content.content, lista_na_tela)
        self.assertIs(t.cabecalho_box.content, cabecalho)
        self.assertIs(t.page.floating_action_button, botao)
        self.assertEqual(len(t.tempos_de_tela), telas_antes)  # render() não foi chamado
        for antes, depois in zip(filtros, lista_na_tela.controls[:3]):
            self.assertIs(antes, depois)  # os filtros (e o campo dentro deles) são os mesmos controles
        self.assertEqual(len(t._lista_tarefas_viva["linhas"]), 1)
        self.assertIs(t._campo_busca, campo)
        lista = t.v_tarefas(reutilizar=False)
        self.assertEqual(len(t._linhas_novas), 1)
        self.assertGreaterEqual(len(t.tempos_de_tela), 2)
        t.sub = None
        t.aba = 2
        t.render()
        self.assertEqual(t.tempos_de_tela[-1][0], "stats")  # a aba Estatísticas é medida com o próprio nome
        t.aba = 0
        t.sub = "dados"
        t.render()  # a tela de dados mostra o quadro de desempenho
        quadro = t._quadro_desempenho()
        self.assertEqual(quadro.key, "desempenho")
        self.assertGreater(len(quadro.controls), 3)
        t.sub = None
        t.limpar_busca()
        self.assertEqual((t.busca_tarefas, campo.value), ("", ""))
        t.prefs["busca_ao_digitar"] = False
        t._campo_busca = None
        t.render()
        self.assertIsNone(t._campo_busca.on_change)
        t.escolher_ordem("pontos")
        t.render()
        self.assertEqual(t.dados.d["config"]["ordenacao_tarefas"], "pontos")
        id_ = t.dados.d["tarefas"][0]["id"]
        t.remover_tarefa(id_)
        self.assertEqual(len(t.dados.d["tarefas"]), 3)  # só pergunta
        janela = t.page.show_dialog.call_args[0][0]
        janela.update = lambda: None
        janela.actions[1].on_click(None)  # "Excluir"
        self.assertEqual(len(t.dados.d["tarefas"]), 2)
        self.assertIsNotNone(lista)

    def test_tema_cyberpunk(self):
        import tela_base
        t = self.tela
        t.dados.adicionar_tarefa("Varrer", "diaria", "dificil")
        t.dados.adicionar_recompensa("Mouse", 100.0)
        t.aba, t.sub = 0, None
        t.render()
        t.trocar_cyberpunk(mock.MagicMock(control=mock.MagicMock(value=True)))
        self.assertEqual(t.tema["estilo"], "cyberpunk")
        self.assertTrue(tela_base.cyberpunk_ativo())
        self.assertEqual(t.page.theme_mode, tela_base.ft.ThemeMode.DARK)
        self.assertEqual(t.page.bgcolor, tela_base.CYBER_FUNDO)
        self.assertEqual(t.page.dark_theme.color_scheme.primary, tela_base.CYBER_AMARELO)
        moeda = tela_base.moeda(14)
        self.assertEqual((type(moeda).__name__, moeda.value), ("Text", "€$"))  # pontos em eurodólares
        self.assertFalse(tela_base.halloween_ativo())  # o tema escolhido vale por cima do sazonal
        import flet as ft
        self.assertIsInstance(t.page.dark_theme.filled_button_theme.style.shape, ft.BeveledRectangleBorder)
        t.render()
        cartao = t.linha_tarefa(t.dados.d["tarefas"][0])
        if isinstance(cartao, ft.Dismissible):  # deslizar para marcar/remover envolve o cartão
            cartao = cartao.content
        self.assertIsInstance(cartao, ft.Card)  # cantos cortados nos cartões
        self.assertIsInstance(cartao.shape, ft.BeveledRectangleBorder)
        for aba in (0, 1, 2):  # tarefas, recompensas e estatísticas montam com o tema
            t.aba = aba
            t.render()
        t.sub = "historico"
        t.render()
        t.sub = "config"
        t.render()
        t.sub = None
        cor, modo = t.tema["cor"], t.tema["modo"]
        t.trocar_cyberpunk(mock.MagicMock(control=mock.MagicMock(value=False)))
        self.assertFalse(tela_base.cyberpunk_ativo())
        self.assertEqual((t.tema["cor"], t.tema["modo"]), (cor, modo))  # a aparência de antes volta
        self.assertEqual(type(tela_base.moeda(14)).__name__, "Image")

    def test_tela_de_atualizacao_e_aviso_de_versao_nova(self):
        import tela_base
        t = self.tela
        t.versao_baixando = "9.9.9"
        t.sub = "atualizando"
        t.render()  # a tela que fica nos recentes enquanto o APK é baixado e instalado
        corpo = t.corpo.content
        self.assertEqual(corpo.key, "tela_atualizando")
        textos = [getattr(c, "value", "") for c in corpo.content.controls]
        self.assertIn("Atualizando para a versão 9.9.9", textos)
        t.prefs["versao_vista"] = "0.0.1"  # abriu pela primeira vez depois de atualizar
        t.page.show_dialog.reset_mock()
        t._avisar_se_atualizou()
        aviso = t.page.show_dialog.call_args[0][0].content.value
        self.assertEqual(aviso, f"Atualizado: versão 0.0.1 → {tela_base.VERSAO_APP}.")
        self.assertEqual(t.prefs["versao_vista"], tela_base.VERSAO_APP)
        t.page.show_dialog.reset_mock()
        t._avisar_se_atualizou()  # só na primeira abertura
        t.page.show_dialog.assert_not_called()

    def test_subtarefas_no_cartao_e_no_formulario(self):
        t = self.tela
        t.tipo = "outra"
        t.dados.adicionar_tarefa("Limpar o quarto", "outra", "facil", subtarefas=["Cama", "Chão"])
        tarefa = t.dados.d["tarefas"][0]
        t.aba, t.sub = 0, None
        t.render()
        t.alternar_subtarefa(tarefa["id"], tarefa["subtarefas"][0]["id"])
        t.alternar_subtarefa(tarefa["id"], tarefa["subtarefas"][1]["id"])  # a última marca a tarefa
        self.assertTrue(t.dados._achar("tarefas", tarefa["id"]).get("resgate_pendente"))
        t.dialogo_tarefa(tarefa["id"])
        self.assertEqual(t.campos["subtarefas"].value, "Cama\nChão")

    def test_configuracoes_com_lembrete_diario(self):
        t = self.tela
        t.aba, t.sub = 3, "config"
        t.render()  # sem o plugin: a opção aparece desligada
        t.notificador = mock.MagicMock(disponivel=True)
        t._guardar_pref(notificacoes=True, hora_notificacao=21)
        t.render()  # com o plugin: o interruptor e a hora
        t.trocar_hora_notificacao(mock.MagicMock(control=mock.MagicMock(value="7")))
        self.assertEqual(t.prefs["hora_notificacao"], 7)
        t.trocar_notificacoes(mock.MagicMock(control=mock.MagicMock(value=False)))
        self.assertFalse(t.prefs["notificacoes"])

    def test_icone_do_app_nas_configuracoes_e_ao_sair(self):
        t = self.tela
        t.aba, t.sub = 3, "config"
        t.render()  # sem pyjnius: só o aviso
        t.icone = mock.MagicMock(disponivel=True)
        t.icone.atual.return_value = "padrao"
        t.render()
        t.escolher_icone("cyberpunk")
        self.assertEqual(t.prefs["icone"], "cyberpunk")
        t._ao_mudar_ciclo(mock.MagicMock(state="AppLifecycleState.RESUME"))
        t.icone.aplicar.assert_not_called()  # com o app aberto, nunca troca
        t._ao_mudar_ciclo(mock.MagicMock(state="AppLifecycleState.PAUSE"))
        t.icone.aplicar.assert_called_once_with("cyberpunk")

    def test_marcar_tem_desfazer(self):
        t = self.tela
        t.tipo = "outra"
        t.dados.adicionar_tarefa("Ler", "outra", "facil")
        tarefa = t.dados.d["tarefas"][-1]
        avisos = []
        t._aviso_desfazer = lambda texto, acao: avisos.append((texto, acao))
        t.alternar(tarefa["id"])
        self.assertEqual(len(avisos), 1)
        avisos[0][1](None)  # tocou em Desfazer
        atual = t.dados._achar("tarefas", tarefa["id"])
        self.assertFalse(atual["concluida"] or atual.get("resgate_pendente"))
        t.alternar(tarefa["id"])
        t.alternar(tarefa["id"])  # desmarcar não oferece desfazer
        self.assertEqual(len(avisos), 2)

    def test_deslizar_marca_e_remove(self):
        import asyncio
        import flet as ft
        t = self.tela
        t.tipo = "outra"
        t.dados.adicionar_tarefa("Varrer", "outra", "facil")
        tarefa = t.dados.d["tarefas"][-1]
        controle = t.linha_tarefa(tarefa)
        self.assertIsInstance(controle, ft.Dismissible)
        controle.confirm_dismiss = mock.AsyncMock()
        evento = mock.MagicMock(control=controle, direction=ft.DismissDirection.START_TO_END)
        asyncio.run(controle.on_confirm_dismiss(evento))
        controle.confirm_dismiss.assert_awaited_with(False)  # o cartão volta; a lista é que muda
        atual = t.dados._achar("tarefas", tarefa["id"])
        self.assertTrue(atual["concluida"] or atual.get("resgate_pendente"))
        evento.direction = ft.DismissDirection.END_TO_START
        asyncio.run(controle.on_confirm_dismiss(evento))
        janela = t.page.show_dialog.call_args[0][0]  # pergunta antes de excluir
        janela.update = lambda: None
        janela.actions[1].on_click(None)
        self.assertIsNone(t.dados._achar("tarefas", tarefa["id"]))
        t._guardar_pref(deslizar_cartoes=False)
        t.dados.adicionar_tarefa("Lavar", "outra", "facil")
        self.assertNotIsInstance(t.linha_tarefa(t.dados.d["tarefas"][-1]), ft.Dismissible)

    def test_minha_ordem_arrastando(self):
        import flet as ft
        t = self.tela
        t.tipo, t.aba, t.sub = "outra", 0, None
        for nome in ("Alfa", "Beta", "Gama"):
            t.dados.adicionar_tarefa(nome, "outra", "facil")
        t.escolher_ordem("manual")
        lista = t.v_tarefas()
        self.assertIsInstance(lista, ft.ReorderableListView)
        nomes = lambda: [x["nome"] for x in t.dados.tarefas_em_ordem(t.dados.d["tarefas"])]
        self.assertEqual(nomes(), ["Alfa", "Beta", "Gama"])
        t.ao_reordenar(mock.MagicMock(old_index=2, new_index=0))  # Gama para o topo
        self.assertEqual(nomes(), ["Gama", "Alfa", "Beta"])
        t.ao_reordenar(mock.MagicMock(old_index=0, new_index=2))  # Gama para o fim
        self.assertEqual(nomes(), ["Alfa", "Beta", "Gama"])
        t.escolher_ordem("nome")
        self.assertIsInstance(t.v_tarefas(), ft.ListView)

    def test_botao_resgatar_tudo_da_notificacao(self):
        t = self.tela
        t.dados.adicionar_tarefa("Ler", "outra", "facil")
        t.dados.alternar_tarefa(t.dados.d["tarefas"][-1]["id"])
        if not t.dados.quantas_aguardando_resgate():
            self.skipTest("este núcleo credita na hora")
        antes = t.dados.pontos
        t.ao_tocar_notificacao("")  # tocou na notificação em si: só abre
        self.assertEqual(t.dados.pontos, antes)
        t.ao_tocar_notificacao("resgatar")
        self.assertGreater(t.dados.pontos, antes)
        self.assertEqual(t.dados.quantas_aguardando_resgate(), 0)

    def test_atalhos_do_icone(self):
        t = self.tela
        t.dialogo_tarefa = mock.MagicMock()
        t.executar_atalho("nova")
        t.dialogo_tarefa.assert_called_once_with()
        self.assertEqual(t.aba, 0)
        t.dados.adicionar_tarefa("Ler", "outra", "facil")
        t.dados.alternar_tarefa(t.dados.d["tarefas"][-1]["id"])
        t.executar_atalho("resgatar")
        self.assertEqual(t.dados.quantas_aguardando_resgate(), 0)
        t._ao_mudar_rota(mock.MagicMock(route="/sincronizar"))  # sem PC configurado: só avisa
        t._ao_mudar_rota(mock.MagicMock(route="/qualquer"))

    def test_novidades_6_a_11_no_celular(self):
        import asyncio
        from datetime import datetime, timedelta
        t = self.tela
        d = t.dados
        salvos = []

        def guardar(titulo, conteudo, ao_salvar, texto_ok="Salvar"):
            salvos.append(ao_salvar)

        t.dialogo = guardar
        # hábito a evitar: o formulário cria; marcar tira pontos; desfazer devolve
        t.aba, t.sub, t.tipo = 0, None, "outra"
        t.render()
        t.dialogo_tarefa()
        t.campos["nome"].value = "Comer besteira"
        t.campos["evitar"].value = True
        t.campos["lembrete"].value = "25:00"
        self.assertIs(salvos[-1](), False)  # hora inválida
        t.campos["lembrete"].value = "21h"
        salvos[-1]()
        habito = next(x for x in d.d["tarefas"] if x["nome"] == "Comer besteira")
        self.assertTrue(habito["evitar"])
        self.assertEqual(habito["lembrete"], "21:00")
        t.render()
        t.alternar(habito["id"])
        self.assertLess(d.pontos, 0)
        t.desfazer_deslize(habito["id"])
        self.assertEqual(d.pontos, 0)
        t.render()
        # foco: começa, aparece a faixa e, quando o tempo acaba, marca a tarefa
        d.adicionar_tarefa("Estudar", "outra", "facil")
        estudar = next(x for x in d.d["tarefas"] if x["nome"] == "Estudar")
        t.dialogo_foco(estudar["id"])
        salvos[-1]()  # "Começar" com 25 min
        self.assertEqual(t.prefs["foco"]["id"], estudar["id"])
        self.assertIsNotNone(t._faixa_foco())
        t.parar_foco()
        self.assertIsNone(t.prefs.get("foco"))
        t._guardar_pref(foco={"id": estudar["id"], "nome": "Estudar", "minutos": 1,
                              "fim": (datetime.now() - timedelta(seconds=1)).isoformat()})
        asyncio.run(t._laco_foco(getattr(t, "_foco_geracao", 0)))
        self.assertIsNone(t.prefs.get("foco"))
        estudar = d._achar("tarefas", estudar["id"])
        self.assertTrue(estudar["concluida"] or estudar.get("resgate_pendente"))
        # recompensa com limite (formulário)
        t.aba, t.sub = 1, None
        t.render()
        t.dialogo_recompensa()
        t.campos["nome"].value = "Cinema"
        t.campos["pontos"].value = "10"
        t.campos["tipo"].value = "repetivel"
        t.campos["limite_vezes"].value = "1"
        t.campos["limite_por"].value = "semana"
        salvos[-1]()
        cinema = next(r for r in d.d["recompensas"] if r["nome"] == "Cinema")
        self.assertEqual(cinema["limite"], {"vezes": 1, "por": "semana"})
        t.render()
        # constância e histórico (com o botão de exportar)
        t.aba, t.sub, t.modo_grafico = 2, None, "Constância"
        t.render()
        t.aba, t.sub = 3, "historico"
        t.render()

    def test_novidades_3_a_10_no_celular(self):
        t = self.tela
        d = t.dados
        salvos = []
        t.dialogo = lambda titulo, conteudo, ao_salvar, texto_ok="Salvar": salvos.append((titulo, conteudo, ao_salvar))
        for nome in ("Beber água", "Alongar"):
            d.adicionar_tarefa(nome, "outra", "facil")
        agua, alongar = d.d["tarefas"][0], d.d["tarefas"][1]
        # marcar: "feita às" no cartão; histórico da tarefa
        t.aba, t.sub, t.tipo = 0, None, "outra"
        t.alternar(agua["id"])
        self.assertTrue(d._achar("tarefas", agua["id"]).get("marcada_as"))
        t.resgatar_tarefa(agua["id"])
        self.assertTrue(d._achar("tarefas", agua["id"]).get("feita_as"))
        t.estado_tarefas = "concluidas"
        t.render()
        t.page.show_dialog.reset_mock()
        t.ver_historico_tarefa(agua["id"])
        dlg = t.page.show_dialog.call_args[0][0]
        resumo = next(c for c in dlg.content.controls if getattr(c, "key", None) == "resumo_historico")
        self.assertIn("1x no total", resumo.value)
        t.estado_tarefas = "abertas"
        # estatísticas com o horário mais produtivo
        t.aba, t.sub = 2, None
        t.render()
        t.sub = None
        t.aba = 3
        t.render()
        # som (fora do APK não toca, sem erro) e tamanho do texto
        t.trocar_som(mock.MagicMock(control=mock.MagicMock(value=True)))
        self.assertTrue(t.prefs["som"])
        t.trocar_tamanho_texto(mock.MagicMock(control=mock.MagicMock(value="grande")))
        import tela_base
        self.assertEqual(tela_base.escala_texto(), 1.15)
        self.assertEqual(tela_base.txt("x", 20).size, 23.0)
        self.assertIsNotNone(t.page.theme.text_theme)
        t.sub = "config"
        t.render()
        t.trocar_tamanho_texto(mock.MagicMock(control=mock.MagicMock(value="normal")))
        self.assertEqual(tela_base.escala_texto(), 1.0)
        # QR code do PC: guarda o código e o IP e vai para Dados e sincronização
        t.pedir_sincronizacao = mock.MagicMock()
        t._ao_mudar_rota(mock.MagicMock(route="/conectar?codigo=123456&ip=192.168.0.10&porta=8765"))
        self.assertEqual(t.wifi_config, {"ip": "192.168.0.10", "token": "123456", "ativa": True})
        self.assertEqual(t.sub, "dados")
        t.pedir_sincronizacao.assert_called_once_with()
        t._ao_mudar_rota(mock.MagicMock(route="/conectar"))  # sem código: só avisa
        self.assertEqual(t.wifi_config["token"], "123456")

    def test_gerais_fixar_pausar_resumo_e_varias(self):
        from datetime import date, timedelta
        t = self.tela
        d = t.dados
        salvos = []
        t.dialogo = lambda titulo, conteudo, ao_salvar, texto_ok="Salvar": salvos.append((titulo, conteudo, ao_salvar))
        t.aba, t.sub, t.tipo = 0, None, "diaria"
        t.render()
        # criar várias colando uma lista no nome
        t.dialogo_tarefa()
        t.campos["nome"].value = "Beber água\nAlongar\n\nLer"
        t.campos["tipo"].value = "diaria"
        salvos[-1][2]()
        self.assertEqual(sorted(x["nome"] for x in d.d["tarefas"]), ["Alongar", "Beber água", "Ler"])
        ler = next(x for x in d.d["tarefas"] if x["nome"] == "Ler")
        agua = next(x for x in d.d["tarefas"] if x["nome"] == "Beber água")
        # fixar: vai para o topo
        t.fixar_tarefa(ler["id"])
        self.assertEqual(d.tarefas_em_ordem(d.d["tarefas"])[0]["nome"], "Ler")
        t.render()
        # pausar pelo diálogo (1 semana): sai de "Em aberto" e aparece em "Futuras"
        t.dialogo_pausa(agua["id"])
        t.campos["pausa_escolha"]["dias"] = 7
        salvos[-1][2]()
        self.assertEqual(d._achar("tarefas", agua["id"])["pausada_ate"], (date.today() + timedelta(days=7)).isoformat())
        self.assertFalse(t._tarefa_no_estado(agua, "abertas"))
        self.assertTrue(t._tarefa_no_estado(agua, "futuras"))
        t.estado_tarefas = "futuras"
        t.render()
        t.pausar_tarefa(agua["id"], None)
        self.assertTrue(t._tarefa_no_estado(d._achar("tarefas", agua["id"]), "abertas"))
        t.estado_tarefas = "abertas"
        t.render()
        # data digitada inválida
        t.dialogo_pausa(agua["id"])
        t.campos["pausa_data"].value = "31/31/2020"
        self.assertIs(salvos[-1][2](), False)
        # resumo da semana: pela tela de estatísticas e uma vez por semana sozinho
        t.aba, t.sub = 2, None
        t.render()
        t.page.show_dialog.reset_mock()
        linhas = t.ver_resumo_semana()
        self.assertTrue(linhas[0].startswith("Semana de"))
        t.alternar(ler["id"])
        t.resgatar_tarefa(ler["id"])
        inicio = d._inicio_semana_de(date.today())
        with mock.patch.object(type(d), "semana_do_resumo", return_value=inicio):
            self.assertTrue(t.conferir_resumo_semana())
            self.assertFalse(t.conferir_resumo_semana())
        # o bônus por tarefa aparece nas configurações e é salvo
        t.aba, t.sub = 3, "config"
        t.render()

    def test_quantidade_meses_e_desfazer_no_celular(self):
        t = self.tela
        d = t.dados
        salvos = []
        t.dialogo = lambda titulo, conteudo, ao_salvar, texto_ok="Salvar": salvos.append((titulo, conteudo, ao_salvar))
        t.aba, t.sub, t.tipo = 0, None, "diaria"
        t.render()
        # formulário com meta e unidade
        t.dialogo_tarefa()
        t.campos["nome"].value = "Beber água"
        t.campos["tipo"].value = "diaria"
        t.campos["meta"].value = "abc"
        self.assertIs(salvos[-1][2](), False)
        t.campos["meta"].value = "2000"
        t.campos["unidade_qtd"].value = "ml"
        salvos[-1][2]()
        agua = next(x for x in d.d["tarefas"] if x["nome"] == "Beber água")
        self.assertEqual(agua["quantidade"], {"meta": 2000.0, "unidade": "ml"})
        t.render()
        # "+" com quantidade
        t.dialogo_quantidade(agua["id"])
        t.campos["quantidade"].value = "500"
        salvos[-1][2]()
        self.assertEqual(d._achar("tarefas", agua["id"])["progresso"], 500)
        t.render()
        t.desfazer_progresso(agua["id"])
        self.assertEqual(d._achar("tarefas", agua["id"])["progresso"], 0)
        t.dialogo_quantidade(agua["id"])
        t.campos["quantidade"].value = "2000"
        salvos[-1][2]()
        self.assertTrue(d._achar("tarefas", agua["id"])["resgate_pendente"])
        t.render()
        # desfazer a última ação pelo botão do cabeçalho
        self.assertTrue(d.pode_desfazer())
        t.desfazer_acao()
        self.assertFalse(d._achar("tarefas", agua["id"]).get("resgate_pendente"))
        # gráfico por mês
        t.aba, t.sub, t.modo_grafico = 2, None, "Meses"
        t.render()
        t.modo_grafico = "Semanas"

    def test_anotacoes_no_celular(self):
        t = self.tela
        d = t.dados
        salvos = []
        t.dialogo = lambda titulo, conteudo, ao_salvar, texto_ok="Salvar": salvos.append((titulo, conteudo, ao_salvar))
        t.aba, t.sub, t.tipo = 0, None, "outra"
        t.render()
        t.dialogo_tarefa()
        t.campos["nome"].value = "Dentista"
        t.campos["notas"].value = "Rua X, 10\nAgenda: www.clinica.exemplo.com"
        salvos[-1][2]()
        tarefa = next(x for x in d.d["tarefas"] if x["nome"] == "Dentista")
        self.assertEqual(tarefa["notas"], "Rua X, 10\nAgenda: www.clinica.exemplo.com")
        t.render()
        t.ver_notas(tarefa["id"])
        titulo, conteudo, editar = salvos[-1]
        self.assertEqual(titulo, "Anotações: Dentista")
        botoes = [c for c in conteudo.controls if isinstance(c, t_ft.TextButton)]
        self.assertEqual(len(botoes), 1)
        t.abrir_endereco = mock.AsyncMock()
        botoes[0].on_click(None)
        editar()  # "Editar" abre o formulário com as anotações
        self.assertEqual(t.campos["notas"].value, tarefa["notas"])

    def test_temas_e_fundos(self):
        t = self.tela
        for chave in ("onix", "ameixa", "padrao"):
            t.trocar_fundo(chave)
            t.render()


if __name__ == "__main__":
    unittest.main()
