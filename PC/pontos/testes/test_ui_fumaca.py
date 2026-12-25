"""Teste de fumaça da interface: abre a janela de verdade (sem rede, com dados temporários) e confere as
otimizações de abertura e de redesenho. Pula sozinho quando não há tela (ex.: servidor sem display)."""
import json
import logging
import gc
import os
import time
import sys
import tempfile
import unittest
from unittest import mock

import ui_avisos

try:
    import tkinter
    _raiz = tkinter.Tk()
    _raiz.destroy()
    TEM_TELA = True
except Exception:  # sem tkinter ou sem display
    TEM_TELA = False


@unittest.skipUnless(TEM_TELA, "sem tela disponível para abrir a janela")
class InterfaceFumacaTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self._ambiente = {k: os.environ.get(k) for k in ("LISTA_TAREFAS_DATA_DIR", "LISTA_TAREFAS_SEM_REDE")}
        os.environ["LISTA_TAREFAS_DATA_DIR"] = self.tmp.name
        os.environ["LISTA_TAREFAS_SEM_REDE"] = "1"  # sem portas abertas e sem acordar o celular
        self._argv = list(sys.argv)
        self.app = None
        # nenhum aviso abre janela nos testes (uma janela esperando clique travava a suíte); ficam anotados aqui
        self.avisos = ui_avisos.silenciar()
        mock.patch("ui_tarefas.TarefasMixin._linhas_em_lotes", False).start()  # lista inteira na hora
        self.addCleanup(mock.patch.stopall)
        self.addCleanup(ui_avisos.restaurar)

    def tearDown(self):
        sys.argv[:] = self._argv
        if self.app is not None:
            try:
                self.app._sair()
            except Exception:
                pass
            self.app = None
        # O lixo do Tk (fontes, imagens, widgets desta janela) é coletado aqui, na linha principal. Se a coleta
        # automática caísse numa linha secundária (servidor, gravador do disco) com o Tk desta janela já destruído,
        # o Windows derrubava o processo (segfault intermitente no CI).
        gc.collect()
        if sys.platform.startswith("win"):  # diagnóstico: objetos GDI/USER do processo (o Windows limita a ~10.000)
            try:
                import ctypes
                from ctypes import wintypes
                k32, u32 = ctypes.windll.kernel32, ctypes.windll.user32
                k32.GetCurrentProcess.restype = wintypes.HANDLE
                u32.GetGuiResources.argtypes = (wintypes.HANDLE, wintypes.DWORD)
                processo = k32.GetCurrentProcess()
                gdi = u32.GetGuiResources(processo, 0)
                user = u32.GetGuiResources(processo, 1)
                print(f"[recursos] GDI={gdi} USER={user} {self.id()}", file=sys.__stderr__, flush=True)
            except Exception:
                pass
        # o log.txt do teste fica aberto pelo logging: solta antes de apagar a pasta (necessário no Windows)
        for h in list(logging.getLogger().handlers):
            if isinstance(h, logging.FileHandler) and os.path.abspath(h.baseFilename).startswith(os.path.abspath(self.tmp.name)):
                logging.getLogger().removeHandler(h)
                h.close()
        for k, v in self._ambiente.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v
        self.tmp.cleanup()

    def _abrir(self):
        from app import App
        self.app = App()
        self.app.withdraw()  # não precisa aparecer na tela para o teste
        self.app.update_idletasks()
        return self.app

    def _criar_tarefas(self, n, tipo="outra"):
        import dados
        d = dados.Dados()
        for i in range(n):
            d.adicionar_tarefa(f"Tarefa {i}", tipo, "facil")

    def test_so_a_aba_inicial_e_montada_e_as_outras_abrem_sob_demanda(self):
        app = self._abrir()
        self.assertEqual(app._abas_montadas, {"Tarefas"})
        self.assertIsNone(app.lista_rec)
        for aba in ("Recompensas", "Estatísticas", "Histórico", "Configurações", "Tarefas"):
            app._selecionar_aba_navegacao(aba)
            app.update_idletasks()
            self.assertIn(aba, app._abas_montadas)
            self.assertEqual(app.abas.get(), aba)
        self.assertIsNotNone(app.lista_rec)
        self.assertIsNotNone(app.lista_hist)
        self.assertIsNotNone(app.frm_stats)

    def test_marcar_tarefa_so_refaz_a_linha_que_mudou(self):
        self._criar_tarefas(6)
        app = self._abrir()
        app.filtro_tipo_tarefas.set("Outras (6)")
        app._mudar_filtro_tipo("Outras (6)")
        antes = {id_: bloco for id_, (_, bloco) in app._linhas_tarefas.items()}
        self.assertEqual(len(antes), 6)
        escolhida = next(iter(antes))
        app._alternar(escolhida)  # marcar: fica aguardando resgate (continua em "Em aberto", com a linha refeita)
        app.update_idletasks()
        pendente = {id_: bloco for id_, (_, bloco) in app._linhas_tarefas.items()}
        self.assertEqual(len(pendente), 6)
        self.assertIsNot(pendente[escolhida], antes[escolhida])
        self.assertEqual(app.dados.pontos, 0)
        for id_, bloco in pendente.items():
            if id_ != escolhida:
                self.assertIs(bloco, antes[id_])
        app._resgatar_tarefa(escolhida)
        app.update_idletasks()
        depois = {id_: bloco for id_, (_, bloco) in app._linhas_tarefas.items()}
        self.assertNotIn(escolhida, depois)  # foi para "Concluídas"
        self.assertEqual(len(depois), 5)
        for id_, bloco in depois.items():
            self.assertIs(bloco, antes[id_])  # as outras 5 linhas continuam sendo as mesmas, sem recriar
        self.assertEqual(app.dados.pontos, 10)
        self.assertEqual(app.lbl_pontos.cget("text"), "10")

    def test_resgatar_todas_credita_tudo_e_a_faixa_so_aparece_quando_ha_o_que_resgatar(self):
        self._criar_tarefas(4)
        app = self._abrir()
        app.filtro_tipo_tarefas.set("Outras (4)")
        app._mudar_filtro_tipo("Outras (4)")
        self.assertEqual(app.faixa_resgate.winfo_manager(), "")  # nada aguardando: faixa escondida
        for id_ in list(app._linhas_tarefas)[:3]:
            app._alternar(id_)
        app.update_idletasks()
        self.assertEqual(app.faixa_resgate.winfo_manager(), "grid")
        self.assertIn("3 aguardando resgate", app.lbl_resgate_info.cget("text"))
        self.assertIn("+30", app.lbl_resgate_info.cget("text"))
        app._resgatar_todas()
        app.update_idletasks()
        self.assertEqual(app.dados.pontos, 30)
        self.assertEqual(app.lbl_pontos.cget("text"), "30")
        self.assertEqual(app.faixa_resgate.winfo_manager(), "")
        self.assertEqual(len(app._linhas_tarefas), 1)  # só sobrou a que não foi marcada

    def test_sequencia_mostra_progresso_do_dia_na_barra(self):
        self._criar_tarefas(2, tipo="diaria")
        app = self._abrir()
        app.update_idletasks()
        self.assertIn("0 de 2 recorrentes", app.lbl_seq_info.cget("text"))
        self.assertEqual(app.barra_seq.winfo_manager(), "pack")
        self.assertAlmostEqual(app.barra_seq.get(), 0.0)

    def test_gerar_novo_codigo_troca_o_codigo_na_tela_e_no_arquivo(self):
        app = self._abrir()
        app._selecionar_aba_navegacao("Configurações")
        app.update_idletasks()
        antigo = str(app._wifi_cfg["token"])
        ui_avisos.silenciar(confirmar=False)
        app._gerar_novo_codigo()
        self.assertEqual(str(app._wifi_cfg["token"]), antigo)  # recusar não muda nada
        ui_avisos.silenciar(confirmar=True)
        app._gerar_novo_codigo()
        novo = str(app._wifi_cfg["token"])
        self.assertNotEqual(novo, antigo)
        self.assertEqual(app.lbl_codigo_pareamento.cget("text").replace(" ", ""), novo)
        with open(app._wifi_cfg_caminho, encoding="utf-8") as f:
            self.assertEqual(json.load(f)["token"], novo)

    def test_linhas_ficam_na_ordem_certa_depois_de_reaproveitar(self):
        self._criar_tarefas(5)
        app = self._abrir()
        app.filtro_tipo_tarefas.set("Outras (5)")
        app._mudar_filtro_tipo("Outras (5)")
        nomes = {t["id"]: t["nome"] for t in app.dados.d["tarefas"]}
        escolhida = next(iter(app._linhas_tarefas))
        app._alternar(escolhida)
        app._resgatar_tarefa(escolhida)
        app.update_idletasks()
        linhas = {id(b): i for i, (_, b) in app._linhas_tarefas.items()}
        # só as linhas das tarefas (a dica de lista curta e os títulos de bloco ficam de fora), em ordem alfabética
        empacotados = [w for w in app.lista_tarefas.pack_slaves() if id(w) in linhas]
        self.assertEqual(len(empacotados), 4)
        ordem = [linhas[id(w)] for w in empacotados]
        self.assertEqual([nomes[i] for i in ordem], sorted(nomes[i] for i in ordem))

    def test_concluidas_e_desfazer_voltam_a_linha(self):
        self._criar_tarefas(3)
        app = self._abrir()
        app.filtro_tipo_tarefas.set("Outras (3)")
        app._mudar_filtro_tipo("Outras (3)")
        escolhida = next(iter(app._linhas_tarefas))
        app._alternar(escolhida)
        app._resgatar_tarefa(escolhida)
        app._mudar_filtro_estado("Concluídas (1)")
        self.assertEqual(list(app._linhas_tarefas), [escolhida])
        app._alternar(escolhida)  # desmarcar
        self.assertEqual(app.dados.pontos, 0)
        app._mudar_filtro_estado("Em aberto (3)")
        self.assertEqual(len(app._linhas_tarefas), 3)

    def test_semanal_concluida_tem_botao_reativar_e_volta_para_em_aberto(self):
        self._criar_tarefas(1, "semanal")
        app = self._abrir()
        app.filtro_tipo_tarefas.set("Semanais (1)")
        app._mudar_filtro_tipo("Semanais (1)")
        id_ = next(iter(app._linhas_tarefas))
        self.assertNotIn("↻ Reativar", self._rotulos_da_linha(app._linhas_tarefas[id_][1]))  # em aberto: sem botão
        app._alternar(id_)
        app._resgatar_tarefa(id_)
        app._mudar_filtro_estado("Concluídas (1)")
        self.assertIn("↻ Reativar", self._rotulos_da_linha(app._linhas_tarefas[id_][1]))
        app._reativar_tarefa(id_)
        app._mudar_filtro_estado("Em aberto (1)")
        rotulos = self._rotulos_da_linha(app._linhas_tarefas[id_][1])
        self.assertIn("2ª vez nesta semana", rotulos)
        self.assertNotIn("↻ Reativar", rotulos)
        app._alternar(id_)
        app._resgatar_tarefa(id_)
        self.assertEqual(app.dados.pontos, 2 * app.dados.pontos_da_tarefa(app.dados.d["tarefas"][0]))

    def test_desfazer_reativacao_pelo_botao(self):
        self._criar_tarefas(1, "semanal")
        app = self._abrir()
        app._mudar_filtro_tipo("Semanais")
        id_ = next(iter(app._linhas_tarefas))
        app._alternar(id_)
        app._resgatar_tarefa(id_)
        app._reativar_tarefa(id_)
        app._mudar_filtro_estado("Em aberto")
        self.assertIn("↶", self._rotulos_da_linha(app._linhas_tarefas[id_][1]))
        app._desfazer_reativacao(id_)
        self.assertTrue(app.dados.d["tarefas"][0]["concluida"])
        app._mudar_filtro_estado("Concluídas")
        self.assertNotIn("↶", self._rotulos_da_linha(app._linhas_tarefas[id_][1]))

    def test_semanal_com_limite_tem_mais_um_e_etiqueta(self):
        import dados
        dados.Dados().adicionar_tarefa("Academia", "semanal", "facil", limite={"vezes": 3, "por": "semana"})
        app = self._abrir()
        app._mudar_filtro_tipo("Semanais")
        id_ = next(iter(app._linhas_tarefas))
        rotulos = self._rotulos_da_linha(app._linhas_tarefas[id_][1])
        self.assertIn("+1", rotulos)
        self.assertIn("0/3", rotulos)
        self.assertIn("Até 3x por semana", rotulos)
        app._registrar(id_)
        self.assertIn("1/3", self._rotulos_da_linha(app._linhas_tarefas[id_][1]))

    def test_contador_de_tipo_mostra_x_de_y(self):
        self._criar_tarefas(2, "semanal")
        app = self._abrir()
        botoes = app.filtro_tipo_tarefas._buttons_dict
        self.assertEqual(botoes["Semanais"].cget("text"), "Semanais (2)")
        app._mudar_filtro_tipo("Semanais")
        id_ = next(iter(app._linhas_tarefas))
        app._alternar(id_)
        app._resgatar_tarefa(id_)
        self.assertEqual(botoes["Semanais"].cget("text"), "Semanais (1 de 2)")
        app._mudar_filtro_estado("Concluídas")
        self.assertEqual(botoes["Semanais"].cget("text"), "Semanais (1 de 2)")
        self.assertEqual(botoes["Outras"].cget("text"), "Outras (0)")

    def test_estatisticas_modo_semanais_lista_as_semanais(self):
        self._criar_tarefas(2, "semanal")
        app = self._abrir()
        app._selecionar_aba_navegacao("Estatísticas")
        app._mudar_grafico("Semanais")
        textos = self._rotulos_da_linha(app.frm_semanais)
        self.assertIn("Tarefa 0", textos)
        self.assertIn("0x", textos)
        self.assertFalse(app.canvas.winfo_manager())
        app._mudar_grafico("Dias")
        self.assertEqual(app.canvas.winfo_manager(), "grid")

    def test_atalhos_de_teclado_trocam_os_filtros(self):
        app = self._abrir()
        app._atalho_filtro("tipo", 1)
        self.assertEqual(app._filtro_tipo_tarefas, "Semanais")
        app._atalho_filtro("estado", 1)
        self.assertEqual(app._filtro_estado, "Concluídas")
        app._selecionar_aba_navegacao("Histórico")
        app._atalho_filtro("tipo", 2)
        self.assertEqual(app.abas.get(), "Tarefas")
        self.assertEqual(app._nav_abas.get(), "Tarefas")  # o menu lateral acompanha
        self.assertEqual(app._filtro_tipo_tarefas, "Outras")
        self.assertEqual(app._atalho_nova_tarefa(), "break")

    def test_remover_sem_pergunta_e_desfazer_traz_de_volta(self):
        self._criar_tarefas(2)
        app = self._abrir()
        app._mudar_filtro_tipo("Outras")
        id_ = next(iter(app._linhas_tarefas))
        nome = app.dados._achar("tarefas", id_)["nome"]
        app._remover_tarefa(id_)
        self.assertEqual(self.avisos, [])  # nenhuma pergunta
        self.assertNotIn(id_, app._linhas_tarefas)
        self.assertEqual(app.faixa_desfazer.winfo_manager(), "pack")
        self.assertIn(nome, app.lbl_desfazer.cget("text"))
        app._desfazer_remocao()
        self.assertIn(id_, app._linhas_tarefas)
        self.assertEqual(app.faixa_desfazer.winfo_manager(), "")
        self.assertNotIn(id_, app.dados.d["removidos"]["tarefas"])

    def test_busca_filtra_e_ordem_por_pontos(self):
        import dados
        d = dados.Dados()
        for nome, dif in (("Lavar louça", "facil"), ("Lavar carro", "dificil"), ("Passear", "media")):
            d.adicionar_tarefa(nome, "outra", dif)
        app = self._abrir()
        app._mudar_filtro_tipo("Outras")
        nomes = lambda: [app.dados._achar("tarefas", i)["nome"] for i in app._linhas_tarefas
                         if app._linhas_tarefas[i][1].winfo_manager()]
        ordem_na_tela = lambda: [app.dados._achar("tarefas", i)["nome"] for i, (_, b) in sorted(
            app._linhas_tarefas.items(), key=lambda kv: kv[1][1].master.pack_slaves().index(kv[1][1]))]
        app.ent_busca.insert(0, "LOUCA")  # sem acento e em maiúsculas
        app._busca_mudou()
        self.assertEqual(nomes(), ["Lavar louça"])
        app._limpar_busca()
        self.assertEqual(len(nomes()), 3)
        app._ordem_tarefas_mudou("Pontos (maior primeiro)")
        self.assertEqual(ordem_na_tela(), ["Lavar carro", "Passear", "Lavar louça"])
        self.assertEqual(app.dados.d["config"]["ordenacao_tarefas"], "pontos")

    def test_lista_grande_aparece_em_lotes_e_as_outras_categorias_ficam_prontas(self):
        import ui_tarefas
        self._criar_tarefas(30, "outra")
        self._criar_tarefas(5, "semanal")
        with mock.patch.object(ui_tarefas.TarefasMixin, "_linhas_em_lotes", True):
            app = self._abrir()
            app._mudar_filtro_tipo("Outras")
            self.assertEqual(len(app._linhas_tarefas), app.LOTE_LINHAS)  # o primeiro lote já está na tela
            self.assertIsNotNone(app._job_lotes)
            app._concluir_lotes_de_linhas()
            self.assertEqual(len(app._linhas_tarefas), 30)
            ordem = [w for w in app.lista_tarefas.pack_slaves()]
            self.assertEqual(ordem, [app._linhas_tarefas[t["id"]][1] for t in app.dados.tarefas_em_ordem(
                x for x in app.dados.d["tarefas"] if x["tipo"] == "outra")])
            while app._job_aquecer is not None:  # com o programa parado, prepara as linhas das semanais
                app.after_cancel(app._job_aquecer)
                app._aquecer_linhas()
            self.assertEqual(len(app._linhas_guardadas), 35)
            criadas = []
            original = app._criar_linha_tarefa
            app._criar_linha_tarefa = lambda *a, **k: criadas.append(1) or original(*a, **k)
            app._mudar_filtro_tipo("Semanais")
            self.assertEqual((len(app._linhas_tarefas), criadas), (5, []))  # trocar de categoria não criou nada

    def test_marcar_uma_tarefa_nao_reposiciona_as_outras(self):
        self._criar_tarefas(6, "outra")
        app = self._abrir()
        app._mudar_filtro_tipo("Outras")
        ids = list(app._linhas_tarefas)
        mexidas = []
        for i in ids:
            bloco = app._linhas_tarefas[i][1]
            original = bloco.pack
            bloco.pack = lambda *a, _o=original, _i=i, **k: mexidas.append(_i) or _o(*a, **k)
        app._alternar(ids[2])
        app._resgatar_tarefa(ids[2])
        self.assertEqual(mexidas, [])
        self.assertEqual(list(app._linhas_tarefas), ids[:2] + ids[3:])
        app._mudar_filtro_estado("Concluídas")
        self.assertEqual(list(app._linhas_tarefas), [ids[2]])
        app._remover_tarefa(ids[0])  # removida enquanto está escondida: a linha guardada também some
        self.assertNotIn(ids[0], app._linhas_guardadas)

    def test_linha_escondida_com_o_mouse_em_cima_volta_apagada(self):
        import ui_tarefas
        self._criar_tarefas(2, "outra")
        app = self._abrir()
        app._mudar_filtro_tipo("Outras")
        bloco = app._linhas_tarefas[next(iter(app._linhas_tarefas))][1]
        app.update()
        bloco._canvas.event_generate("<Enter>", when="now")  # o CTkFrame liga os eventos no canvas interno
        self.assertEqual(bloco.cget("fg_color"), ui_tarefas.CARTAO_HOVER)
        app._mudar_filtro_tipo("Semanais")
        self.assertEqual(bloco.cget("fg_color"), ui_tarefas.CARTAO)

    def test_subtarefas_aparecem_como_andamento(self):
        import dados
        d = dados.Dados()
        d.adicionar_tarefa("Limpar o quarto", "outra", "facil", subtarefas=["Cama", "Chão", "Mesa"])
        t = d.d["tarefas"][0]
        d.alternar_subtarefa(t["id"], t["subtarefas"][0]["id"])
        app = self._abrir()
        app._mudar_filtro_tipo("Outras")
        rotulos = self._rotulos_da_linha(app._linhas_tarefas[t["id"]][1])
        self.assertIn("Subtarefas 1/3", rotulos)

    def test_subtarefas_marcadas_e_editadas_no_pc(self):
        import dados
        from ui_dialogos import DialogoTarefa
        d = dados.Dados()
        d.adicionar_tarefa("Limpar o quarto", "outra", "facil", subtarefas=["Cama", "Chão"])
        t = d.d["tarefas"][0]
        app = self._abrir()
        menu = app._menu_subtarefas(t["id"])
        self.assertEqual(menu.index("end"), 1)  # duas caixas
        menu.destroy()
        app._alternar_subtarefa(t["id"], t["subtarefas"][0]["id"])
        app._alternar_subtarefa(t["id"], t["subtarefas"][1]["id"])  # a última marca a tarefa
        tarefa = app.dados._achar("tarefas", t["id"])
        self.assertTrue(tarefa["concluida"] or tarefa.get("resgate_pendente"))
        dialogo = DialogoTarefa(app, tarefa)
        self.assertEqual(dialogo.txt_subtarefas.get("1.0", "end").strip(), "Cama\nChão")
        dialogo.txt_subtarefas.delete("1.0", "end")
        dialogo.txt_subtarefas.insert("1.0", "Cama\nChão\nMesa")
        dialogo._ok()
        app.dados.editar_tarefa(t["id"], **dialogo.resultado)
        self.assertEqual([s["nome"] for s in app.dados._achar("tarefas", t["id"])["subtarefas"]], ["Cama", "Chão", "Mesa"])

    def test_atalhos_novos(self):
        app = self._abrir()
        app._selecionar_aba_navegacao("Tarefas")
        app._atalho_trocar_aba(1)
        self.assertNotEqual(app.abas.get(), "Tarefas")
        app._atalho_trocar_aba(-1)
        self.assertEqual(app.abas.get(), "Tarefas")
        app._atalho_ajuda()
        self.assertTrue(app._janela_atalhos.winfo_exists())
        app._janela_atalhos.destroy()
        import dados
        app.dados.adicionar_tarefa("Apagar", "outra", "facil")
        app.atualizar_tarefas()
        app._remover_tarefa(app.dados.d["tarefas"][-1]["id"])
        self.assertEqual(app._atalho_desfazer(), "break")
        self.assertEqual([t["nome"] for t in app.dados.d["tarefas"]][-1:], ["Apagar"])
        self.assertEqual(app._atalho_desfazer(), "break")  # o Ctrl+Z seguinte desfaz a criação
        self.assertNotIn("Apagar", [t["nome"] for t in app.dados.d["tarefas"]])
        self.assertIsNone(app._atalho_desfazer())  # sem nada para desfazer: deixa o Ctrl+Z seguir
        servidor = mock.MagicMock()
        app._wifi_server = servidor
        app._atalho_sincronizar()
        for _ in range(50):
            if servidor.acordar_celulares.called:
                break
            time.sleep(0.02)
        servidor.acordar_celulares.assert_called_once()
        del dados

    def test_lembrete_diario_pela_bandeja_ou_na_janela(self):
        import lembrete_pc
        from datetime import datetime
        app = self._abrir()
        app.dados.adicionar_tarefa("Varrer", "diaria", "facil")
        app._wifi_cfg.update({"lembrete": True, "hora_lembrete": 6})
        self.assertTrue(lembrete_pc.esta_na_hora(app._wifi_cfg, datetime.now().replace(hour=7)))
        app._bandeja = mock.MagicMock()
        app._bandeja.notificar.return_value = True
        self.assertEqual(app._mostrar_lembrete(), "bandeja")
        titulo, texto = app._bandeja.notificar.call_args.args
        self.assertIn("Falta 1 tarefa recorrente hoje", texto)
        self.assertFalse(lembrete_pc.esta_na_hora(app._wifi_cfg, datetime.now().replace(hour=23)))  # já avisou hoje
        app._bandeja.notificar.return_value = False  # sem bandeja: aviso na janela
        app.update()
        self.assertIn(app._mostrar_lembrete(), ("janela", None))
        app._bandeja = None
        app.var_lembrete = mock.MagicMock(get=mock.MagicMock(return_value=False))
        app._alternar_lembrete()
        self.assertFalse(app._wifi_cfg["lembrete"])

    def test_semanal_pausada_fica_so_em_futuras(self):
        app = self._abrir()
        app.dados.adicionar_tarefa("Semanal pausada", "semanal", "facil")
        t = app.dados.d["tarefas"][-1]
        t["pausada_ate"] = "2999-01-01"
        app._selecionar_aba_navegacao("Tarefas")
        for estado, esperado in (("Em aberto", False), ("Futuras", True)):
            app._filtro_estado = estado
            app._render_tarefas(app.lista_tarefas, "Semanais")
            app._concluir_lotes_de_linhas()
            self.assertEqual(t["id"] in app._linhas_tarefas, esperado, estado)

    def test_atualizacao_do_programa_nas_configuracoes(self):
        import atualizador_pc
        app = self._abrir()
        app._selecionar_aba_navegacao("Configurações")
        app.update()
        self.assertFalse(hasattr(app, "ent_atu_token"))
        info = {"versao": "9.9.9", "pagina": "", "asset_id": 1, "nome": "x.zip", "tamanho": 1, "sha256": None}
        with mock.patch.object(atualizador_pc, "procurar_atualizacao", return_value=(info, "Há uma versão nova: 9.9.9")):
            app._buscar_atualizacao()
            for _ in range(100):
                app.update()
                if app._info_atualizacao:
                    break
                time.sleep(0.02)
        self.assertEqual(app._info_atualizacao["versao"], "9.9.9")
        self.assertEqual(app.btn_instalar_atualizacao.cget("text"), "Baixar e instalar 9.9.9")
        app._instalar_atualizacao()  # fora do .exe: só avisa (e abriria a página)
        self.assertIn("só funciona no .exe", app.var_atualizacao.get())
        app._resultado_busca(None, "em dia", automatico=True)  # conferência diária sem novidade: fica quieta
        self.assertIn("só funciona no .exe", app.var_atualizacao.get())

    @staticmethod
    def _esperar_reconstrucao(app):
        for _ in range(30):  # a reconstrução da janela é adiada alguns ms
            app.update()
            time.sleep(0.02)

    def test_tema_cyberpunk_liga_e_desliga(self):
        import customtkinter as ctk
        import ui_base
        app = self._abrir()
        raio_normal = ctk.ThemeManager.theme["CTkButton"]["corner_radius"]
        app._selecionar_aba_navegacao("Configurações")
        app.update()
        app.var_cyberpunk.set(True)
        app._alternar_cyberpunk()
        self._esperar_reconstrucao(app)
        self.assertEqual(app.dados.d["config"]["tema"]["estilo"], "cyberpunk")
        self.assertEqual(ctk.ThemeManager.theme["CTkButton"]["corner_radius"], 2)
        self.assertEqual(ctk.ThemeManager.theme["CTkButton"]["fg_color"][1], ui_base.CYBER_AMARELO)
        self.assertEqual(ui_base.cor_destaque(app.dados.d["config"]["tema"]), ui_base.CYBER_AMARELO)
        self.assertEqual(ctk.get_appearance_mode(), "Dark")
        self.assertTrue(ui_base.cor_no_fundo("gray14", "cyberpunk").startswith("#"))
        app.var_cyberpunk.set(False)
        app._alternar_cyberpunk()
        self._esperar_reconstrucao(app)
        self.assertEqual(ctk.ThemeManager.theme["CTkButton"]["corner_radius"], raio_normal)
        self.assertEqual(ctk.ThemeManager.theme["CTkButton"]["fg_color"][1], app.dados.d["config"]["tema"]["cor"])

    def test_novidades_6_a_12_no_pc(self):
        import dados
        from ui_dialogos import DialogoRecompensa, DialogoTarefa
        d = dados.Dados()
        for nome in ("Alfa", "Beta", "Gama"):
            d.adicionar_tarefa(nome, "outra", "facil")
        d.adicionar_tarefa("Roer unha", "outra", "media", evitar=True)
        app = self._abrir()
        app.deiconify()
        app._mudar_filtro_tipo("Outras")
        app.update()
        evitar = next(t for t in app.dados.d["tarefas"] if t["evitar"])
        rotulos = self._rotulos_da_linha(app._linhas_tarefas[evitar["id"]][1])
        self.assertIn("Hábito a evitar", rotulos)
        app._alternar(evitar["id"])  # "Aconteceu"
        self.assertLess(app.dados.pontos, 0)
        self.assertIn("1x hoje", self._rotulos_da_linha(app._linhas_tarefas[evitar["id"]][1]))
        app._desfazer_deslize(evitar["id"])
        self.assertEqual(app.dados.pontos, 0)
        # criação rápida como "A evitar"
        app.ent_tarefa.insert(0, "Dormir tarde")
        app.menu_tipo.set("A evitar")
        app._add_tarefa()
        self.assertTrue(next(t for t in app.dados.d["tarefas"] if t["nome"] == "Dormir tarde")["evitar"])
        # lembrete e hábito no diálogo de edição
        alfa = next(t for t in app.dados.d["tarefas"] if t["nome"] == "Alfa")
        dialogo = DialogoTarefa(app, alfa)
        dialogo.ent_lembrete.insert(0, "25:00")
        dialogo._ok()
        self.assertFalse(dialogo.confirmado)  # hora inválida
        dialogo.ent_lembrete.delete(0, "end")
        dialogo.ent_lembrete.insert(0, "7h30")
        dialogo._ok()
        app.dados.editar_tarefa(alfa["id"], **dialogo.resultado)
        self.assertEqual(app.dados._achar("tarefas", alfa["id"])["lembrete"], "07:30")
        # limite na recompensa
        app.dados.adicionar_recompensa("Cinema", 10, repetivel=True)
        rec = app.dados.d["recompensas"][0]
        dr = DialogoRecompensa(app, rec, app.dados.taxa, app.moeda(22))
        dr.ent_limite.insert(0, "1")
        dr.menu_por.set("por semana")
        dr._ok()
        self.assertEqual(dr.resultado["limite"], {"vezes": 1, "por": "semana"})
        # arrastar: Gama vai para o topo
        app.dados.definir_ordenacao_tarefas("manual")
        app.atualizar_tarefas()
        app.update()
        ids = list(app._ordem_tarefas_visiveis)
        gama = next(t["id"] for t in app.dados.d["tarefas"] if t["nome"] == "Gama")
        app._arrasto_inicio(gama)
        primeiro = app._linhas_tarefas[ids[0]][1]
        app._arrasto_mover(mock.MagicMock(y_root=primeiro.winfo_rooty() + 1))
        ordem = app._arrasto_fim()
        self.assertEqual(ordem[0], gama)
        app.update()
        self.assertEqual(app._ordem_tarefas_visiveis[0], gama)
        # calendário de constância e CSV
        app._selecionar_aba_navegacao("Estatísticas")
        app.update()
        app._mudar_grafico("Constância")
        app.update()
        self.assertTrue(app._celulas_constancia)
        app._selecionar_aba_navegacao("Histórico")
        app.update()
        destino = os.path.join(self.tmp.name, "historico.csv")
        self.assertEqual(app._exportar_csv(destino), destino)
        with open(destino, encoding="utf-8-sig") as f:
            self.assertTrue(f.readline().startswith("Data;Hora;Tipo"))

    def test_anotacoes_no_pc(self):
        import dados
        from ui_dialogos import DialogoTarefa
        d = dados.Dados()
        d.adicionar_tarefa("Dentista", "outra", "media")
        app = self._abrir()
        app._mudar_filtro_tipo("Outras")
        app.update()
        t = app.dados.d["tarefas"][0]
        self.assertNotIn("Anotações", self._rotulos_da_linha(app._linhas_tarefas[t["id"]][1]))
        dialogo = DialogoTarefa(app, t)
        dialogo.txt_notas.insert("1.0", "Rua X, 10 — confirmar em https://clinica.exemplo.com/agenda.")
        dialogo._ok()
        app.dados.editar_tarefa(t["id"], **dialogo.resultado)
        app.atualizar_tarefas()
        app.update()
        self.assertIn("Anotações", self._rotulos_da_linha(app._linhas_tarefas[t["id"]][1]))
        janela = app._ver_notas(t["id"])
        botoes = [w.cget("text") for w in janela.winfo_children()[1].winfo_children() if hasattr(w, "cget")
                  and isinstance(w, __import__("customtkinter").CTkButton)]
        self.assertEqual(botoes, ["Abrir https://clinica.exemplo.com/agenda"])
        janela.destroy()

    def _criar_recorrentes_com_atrasada(self):
        """'Zebra' (por intervalo, atrasada há 4 dias), 'Alfa' e 'Mamão' (todos os dias, em dia)."""
        import dados
        from datetime import date, timedelta
        d = dados.Dados()
        inicio = (date.today() - timedelta(days=4)).isoformat()
        d.adicionar_tarefa("Zebra", "diaria", "facil", intervalo={"cada": 1, "unidade": "dias", "inicio": inicio})
        d.adicionar_tarefa("Mamão", "diaria", "media")
        d.adicionar_tarefa("Alfa", "diaria", "dificil")

    def _textos_e_linhas(self, app):
        linhas = {id(b): i for i, (_, b) in app._linhas_tarefas.items()}
        nomes = {t["id"]: t["nome"] for t in app.dados.d["tarefas"]}
        saida = []
        for w in app.lista_tarefas.pack_slaves():
            if id(w) in linhas:
                saida.append(("linha", nomes[linhas[id(w)]]))
            else:
                try:
                    saida.append(("titulo", w.cget("text")))
                except Exception:
                    pass
        return saida

    def test_atrasadas_ficam_num_bloco_proprio_no_topo(self):
        self._criar_recorrentes_com_atrasada()
        app = self._abrir()
        app.update_idletasks()
        itens = [x for x in self._textos_e_linhas(app) if not x[1].startswith("Dica")]
        self.assertEqual(
            itens, [("titulo", "Atrasadas (1)"), ("linha", "Zebra"), ("titulo", "Em dia (2)"),
                    ("linha", "Alfa"), ("linha", "Mamão")],
        )
        # a linha atrasada tem contorno; as outras não
        # (o contorno são 4 faixas de 1 px do CartaoSuave, não a borda do CustomTkinter, que ficava desalinhada)
        nomes = {t["id"]: t["nome"] for t in app.dados.d["tarefas"]}
        retas = {nomes[i]: len(b._retas) for i, (_, b) in app._linhas_tarefas.items()}
        self.assertEqual(retas, {"Zebra": 4, "Alfa": 0, "Mamão": 0})

    def test_sem_atrasadas_nao_aparece_titulo_de_bloco(self):
        self._criar_tarefas(2, "diaria")
        app = self._abrir()
        app.update_idletasks()
        titulos = [x for x in self._textos_e_linhas(app) if x[0] == "titulo" and ("Atrasadas" in x[1] or "Em dia" in x[1])]
        self.assertEqual(titulos, [])

    def test_atrasada_marcada_sai_do_bloco_e_o_bloco_some(self):
        self._criar_recorrentes_com_atrasada()
        app = self._abrir()
        zebra = next(t["id"] for t in app.dados.d["tarefas"] if t["nome"] == "Zebra")
        app._alternar(zebra)  # marcada (aguardando resgate): já não está atrasada
        app.update_idletasks()
        titulos = [x for x in self._textos_e_linhas(app) if x[0] == "titulo" and "Atrasadas" in x[1]]
        self.assertEqual(titulos, [])

    def test_filtro_de_estado_fica_numa_linha_propria_a_esquerda(self):
        app = self._abrir()
        app.update_idletasks()
        tipo = app.filtro_tipo_tarefas.grid_info()
        estado = app.filtro_estado.grid_info()
        self.assertEqual(tipo["row"], 0)
        self.assertEqual(estado["row"], 1)
        self.assertEqual(estado["column"], 0)
        self.assertEqual(estado["sticky"], "w")
        self.assertGreater(app.filtro_tipo_tarefas.winfo_reqheight(), app.filtro_estado.winfo_reqheight())

    def test_bolinha_de_dificuldade_tem_dica_com_o_nome(self):
        self._criar_tarefas(1, "outra")
        app = self._abrir()
        app._mudar_filtro_tipo("Outras (1)")
        app.update_idletasks()
        bolinha = None

        def procurar(w):
            nonlocal bolinha
            for f in w.winfo_children():
                if getattr(f, "ponto_dificuldade", None):
                    bolinha = f
                procurar(f)
        procurar(next(iter(app._linhas_tarefas.values()))[1])
        self.assertIsNotNone(bolinha)
        from ui_tarefas import Dica
        dicas = []
        original = Dica.__init__

        def espiar(self_, widget, texto):
            dicas.append(texto)
            original(self_, widget, texto)
        # a dica é criada ao desenhar a linha: força um redesenho para capturá-la
        with mock.patch.object(Dica, "__init__", espiar):
            app._invalidar_linha_tarefa(next(iter(app._linhas_tarefas)))
            app.atualizar_tarefas()
        self.assertEqual(dicas, ["Dificuldade: Fácil"])

    def _rotulos_da_linha(self, bloco):
        achados = []

        def coletar(w):
            for f in w.winfo_children():
                try:
                    achados.append(f.cget("text"))
                except Exception:
                    pass
                if getattr(f, "texto_etiqueta", None):  # etiquetas desenhadas como imagem guardam o texto aqui
                    achados.append(f.texto_etiqueta)
                coletar(f)
        coletar(bloco)
        return achados

    def test_contador_do_estado_conta_so_o_tipo_selecionado(self):
        import dados
        d = dados.Dados()
        for i in range(3):
            d.adicionar_tarefa(f"Rec {i}", "diaria", "facil")
        for i in range(2):
            d.adicionar_tarefa(f"Sem {i}", "semanal", "media")
        for i in range(4):
            d.adicionar_tarefa(f"Out {i}", "outra", "dificil")
        app = self._abrir()
        app.update_idletasks()
        botoes = app.filtro_estado._buttons_dict
        self.assertEqual(botoes["Em aberto"].cget("text"), "Em aberto (3)")  # Recorrentes
        app.filtro_tipo_tarefas.set("Semanais (2)")
        app._mudar_filtro_tipo("Semanais (2)")
        self.assertEqual(botoes["Em aberto"].cget("text"), "Em aberto (2)")
        app.filtro_tipo_tarefas.set("Outras (4)")
        app._mudar_filtro_tipo("Outras (4)")
        self.assertEqual(botoes["Em aberto"].cget("text"), "Em aberto (4)")
        self.assertEqual(botoes["Concluídas"].cget("text"), "Concluídas (0)")
        self.assertEqual(botoes["Futuras"].cget("text"), "Futuras (0)")

    def test_contador_do_estado_acompanha_marcar_e_futuras(self):
        import dados
        d = dados.Dados()
        d.adicionar_tarefa("Sempre", "diaria", "facil")
        d.adicionar_tarefa("Outra pessoa", "outra", "facil")
        from datetime import date
        hoje = date.today().weekday()
        d.adicionar_tarefa("Outro dia", "diaria", "facil", dias=[(hoje + 3) % 7])
        app = self._abrir()
        app.update_idletasks()
        botoes = app.filtro_estado._buttons_dict
        self.assertEqual(botoes["Em aberto"].cget("text"), "Em aberto (1)")
        self.assertEqual(botoes["Futuras"].cget("text"), "Futuras (1)")  # só a recorrente de outro dia
        app._mudar_filtro_tipo("Outras (1)")
        self.assertEqual(botoes["Futuras"].cget("text"), "Futuras (0)")

    def test_botao_de_dias_some_em_outra_e_vira_vezes_por_semana_na_semanal(self):
        app = self._abrir()
        app.update_idletasks()
        self.assertTrue(app.btn_dias.winfo_ismapped() or app.btn_dias.winfo_manager() == "pack")
        app.menu_tipo.set("Semanal")
        app._tipo_nova_mudou("Semanal")
        self.assertEqual(app.btn_dias.winfo_manager(), "pack")
        self.assertEqual(app.btn_dias.cget("text"), "1x por semana")
        app._limite_nova = {"vezes": 3, "por": "semana"}
        app.ent_tarefa.insert(0, "Academia")
        app._add_tarefa()
        t = next(x for x in app.dados.d["tarefas"] if x["nome"] == "Academia")
        self.assertEqual(t["limite"], {"vezes": 3, "por": "semana"})
        self.assertEqual(app.btn_dias.cget("text"), "1x por semana")
        app.menu_tipo.set("Outra")
        app._tipo_nova_mudou("Outra")
        app.update_idletasks()
        self.assertEqual(app.btn_dias.winfo_manager(), "")
        app.menu_tipo.set("Recorrente")
        app._tipo_nova_mudou("Recorrente")
        app.update_idletasks()
        self.assertEqual(app.btn_dias.winfo_manager(), "pack")
        # volta antes do Adicionar, não depois
        irmaos = app.btn_dias.master.pack_slaves()
        self.assertLess(irmaos.index(app.btn_dias), irmaos.index(app.btn_adicionar))

    def test_pontos_em_etiqueta_de_largura_fixa_e_contador_do_limite(self):
        import dados
        d = dados.Dados()
        d.adicionar_tarefa("Facil", "diaria", "facil")
        d.adicionar_tarefa("Dificil", "diaria", "dificil")
        d.adicionar_tarefa("Uniforme", "diaria", "facil", limite={"vezes": 2, "por": "semana"})
        app = self._abrir()
        app.update_idletasks()
        larguras = set()
        for _, bloco in app._linhas_tarefas.values():
            etiquetas = [w for w in self._todos(bloco) if str(getattr(w, "texto_etiqueta", "")).startswith("+")]
            self.assertEqual(len(etiquetas), 1)
            larguras.add(etiquetas[0].winfo_reqwidth())
        self.assertEqual(larguras, {72})
        uniforme = next(i for i in app._linhas_tarefas if app.dados.d["tarefas"] and
                        next(t for t in app.dados.d["tarefas"] if t["id"] == i)["nome"] == "Uniforme")
        self.assertIn("0/2", self._rotulos_da_linha(app._linhas_tarefas[uniforme][1]))
        app._registrar(uniforme)
        app.update_idletasks()
        self.assertIn("1/2", self._rotulos_da_linha(app._linhas_tarefas[uniforme][1]))
        app._registrar(uniforme)  # atinge o limite (2/2): a tarefa passa para Concluídas
        app.update_idletasks()
        self.assertNotIn(uniforme, app._linhas_tarefas)

    def _todos(self, w):
        for f in w.winfo_children():
            yield f
            yield from self._todos(f)

    def test_texto_de_falta_da_meta_e_estimativa(self):
        app = self._abrir()
        with mock.patch.object(app, "_ritmo_por_dia", return_value=0.0):
            self.assertEqual(app._texto_falta_meta(612), "faltam 612")  # sem ritmo: só o que falta
        with mock.patch.object(app, "_ritmo_por_dia", return_value=10.0):
            self.assertEqual(app._texto_falta_meta(10), "faltam 10 · ~1 dia no ritmo atual")
            self.assertEqual(app._texto_falta_meta(100), "faltam 100 · ~10 dias no ritmo atual")
            self.assertEqual(app._texto_falta_meta(300), "faltam 300 · ~4 semanas no ritmo atual")
            self.assertEqual(app._texto_falta_meta(900), "faltam 900 · ~3 meses no ritmo atual")
            self.assertEqual(app._texto_falta_meta(0), "")

    def test_meta_mostra_quanto_falta(self):
        import dados
        d = dados.Dados()
        d.adicionar_recompensa("Mouse", 732)
        app = self._abrir()
        meta = app.dados.d["recompensas"][0]
        app.dados.d["config"]["meta_recompensa"] = meta["id"]
        app._render_meta()
        app.update_idletasks()
        self.assertTrue(app._meta_falta_visivel)
        self.assertIn("faltam", app.lbl_meta_falta.cget("text"))

    def test_sequencia_ganha_chama_quando_ha_dias_seguidos(self):
        app = self._abrir()
        base = {"ativa": True, "dias": 0, "hoje_ok": False, "tem_diarias": True, "ha_diarias": True,
                "faltam": 1, "total": 2, "proximo_bonus": 5}
        with mock.patch.object(app.dados, "info_sequencia", return_value=dict(base, dias=3)):
            app._render_sequencia()
            self.assertIn("Sequência: 3 dias", app.lbl_seq.cget("text"))
            self.assertIsNotNone(app.lbl_seq.cget("image"))
        with mock.patch.object(app.dados, "info_sequencia", return_value=dict(base, dias=0)):
            app._render_sequencia()
            self.assertEqual(app.lbl_seq.cget("text"), "Sequência: 0 dias")
            self.assertFalse(app.lbl_seq.cget("image"))

    def test_atalho_para_futuras_e_um_botao_visivel(self):
        import dados
        from datetime import date
        d = dados.Dados()
        d.adicionar_tarefa("Hoje", "diaria", "facil")
        d.adicionar_tarefa("Outro dia", "diaria", "facil", dias=[(date.today().weekday() + 3) % 7])
        app = self._abrir()
        app.update_idletasks()
        botoes = [w for w in app._cabecalhos_guardados.values() if isinstance(w, __import__("customtkinter").CTkButton)]
        self.assertEqual(len(botoes), 1)
        self.assertIn("1 tarefa em outros dias", botoes[0].cget("text"))
        botoes[0].invoke()
        self.assertEqual(app._filtro_estado, "Futuras")

    def test_estados_vazios_amigaveis(self):
        app = self._abrir()
        app.update_idletasks()

        def textos():
            achados = []
            for w in app._cabecalhos_guardados.values():
                achados += self._rotulos_da_linha(w)
            return achados
        self.assertIn("Nenhuma tarefa aqui ainda", " ".join(str(x) for x in textos()))
        self._criar_tarefas(1, "diaria")
        app.atualizar_tarefas()
        app._mudar_filtro_estado("Concluídas (0)")
        self.assertIn("Nada concluído ainda", " ".join(str(x) for x in textos()))

    def test_modo_compacto_deixa_as_linhas_mais_baixas_e_guarda_a_preferencia(self):
        self._criar_tarefas(2, "diaria")
        app = self._abrir()
        app.update_idletasks()
        id_ = next(iter(app._linhas_tarefas))
        normal = app._linhas_tarefas[id_][1].winfo_reqheight()
        app.var_compacto = __import__("tkinter").BooleanVar(value=True)
        app._alternar_compacto()
        app.update_idletasks()
        compacto = app._linhas_tarefas[id_][1].winfo_reqheight()
        self.assertLess(compacto, normal)
        with open(app._wifi_cfg_caminho, encoding="utf-8") as f:
            self.assertTrue(json.load(f)["compacto"])
        app.var_compacto.set(False)
        app._alternar_compacto()
        app.update_idletasks()
        self.assertEqual(app._linhas_tarefas[id_][1].winfo_reqheight(), normal)

    def test_moeda_voa_ate_o_contador_e_some(self):
        import time
        app = self._abrir()
        app.deiconify()
        app.update()
        origem = (app.winfo_rootx() + 300, app.winfo_rooty() + 300)
        app._voar_moeda(origem, duracao=0.2)
        self.assertEqual(app._moedas_voando, 1)
        fim = time.monotonic() + 1.0
        while time.monotonic() < fim and app._moedas_voando:
            app.update()
            time.sleep(0.01)
        self.assertEqual(app._moedas_voando, 0)
        app.update()

    def test_moeda_nao_anima_com_a_janela_escondida(self):
        app = self._abrir()  # a janela dos testes fica escondida
        app._voar_moeda((10, 10))
        self.assertEqual(getattr(app, "_moedas_voando", 0), 0)

    def test_progresso_do_limite_so_no_contador_e_na_etiqueta_depois_de_concluida(self):
        import dados
        d = dados.Dados()
        d.adicionar_tarefa("Uniforme", "diaria", "facil", limite={"vezes": 2, "por": "semana"})
        app = self._abrir()
        app.update_idletasks()
        uniforme = next(iter(app._linhas_tarefas))
        rotulos = self._rotulos_da_linha(app._linhas_tarefas[uniforme][1])
        self.assertIn("0/2", rotulos)
        self.assertFalse([r for r in rotulos if "na semana" in str(r)])  # sem a etiqueta "0 de 2 na semana"
        app._registrar(uniforme)
        app._registrar(uniforme)  # atinge o limite: vai para Concluídas, onde não há contador e a etiqueta volta
        app._mudar_filtro_estado("Concluídas (1)")
        app.update_idletasks()
        rotulos = self._rotulos_da_linha(app._linhas_tarefas[uniforme][1])
        self.assertTrue([r for r in rotulos if "Limite atingido" in str(r)])

    def test_icones_suaves_no_lugar_dos_simbolos_de_texto(self):
        app = self._abrir()
        for glifo in ("★", "☆", "✕", "◀", "▶", "✎", "↶"):
            self.assertIsNotNone(app.icone_glifo(glifo), glifo)
        self.assertIsNone(app.icone_glifo("Adicionar"))
        self.assertIs(app.icone_glifo("✕"), app.icone_glifo("✕"))  # com cache
        self.assertIsNot(app.icone_glifo("◀", apagado=True), app.icone_glifo("◀"))
        self.assertIsNot(app.icone_glifo("★", destaque=True), app.icone_glifo("★"))

    def test_desenho_dos_icones_tem_bordas_suaves(self):
        from ui_base import desenhar_icone_simples
        for nome in ("estrela", "estrela_vazia", "x", "seta_esq", "seta_dir"):
            img = desenhar_icone_simples(nome, (255, 255, 255), 48)
            self.assertEqual(img.size, (48, 48))
            alfas = {a for _, _, _, a in img.getdata()}
            self.assertGreater(len(alfas), 8, nome)  # tons intermediários = bordas suavizadas, não serrilhadas

    def test_suavizacao_de_fontes_so_e_consultada_no_windows(self):
        from ui_base import suavizacao_de_fontes_ativa
        with mock.patch("ui_base.sys.platform", "linux"):
            self.assertIsNone(suavizacao_de_fontes_ativa())

    def test_cantos_do_cartao_sao_suaves_e_o_miolo_fica_transparente(self):
        from ui_base import desenhar_canto
        img = desenhar_canto("se", 8, (43, 43, 43), (224, 160, 48))
        self.assertEqual(img.size, (24, 24))
        alfas = {a for _, _, _, a in img.getdata()}
        self.assertIn(0, alfas)      # dentro do cartão: transparente
        self.assertIn(255, alfas)    # fora do arco: cor do fundo
        self.assertGreater(len(alfas), 6)  # e muitos tons no arco (suavizado)
        self.assertEqual(img.getpixel((0, 0))[:3], (43, 43, 43))  # ponta de fora = fundo
        self.assertEqual(img.getpixel((23, 23))[3], 0)  # centro do cartão
        # os outros cantos são o espelho do primeiro
        sd = desenhar_canto("sd", 8, (43, 43, 43))
        self.assertEqual(sd.getpixel((23, 0))[:3], (43, 43, 43))

    def test_etiqueta_desenhada_tem_largura_do_texto_e_largura_fixa_quando_pedida(self):
        from ui_base import desenhar_etiqueta
        _, curta, alt = desenhar_etiqueta("a", 11, (200, 200, 200), (120, 120, 120), 22)
        _, longa, _ = desenhar_etiqueta("Atrasada há 4 dias", 11, (200, 200, 200), (120, 120, 120), 22)
        self.assertGreater(longa, curta)
        self.assertEqual(alt, 22)
        img, fixa, _ = desenhar_etiqueta("+5", 14, (200, 200, 200), (120, 120, 120), 26, moeda=True, negrito=True,
                                         largura=72)
        self.assertEqual((fixa, img.size), (72, (216, 78)))

    def test_caixa_de_marcacao_alterna_e_chama_o_comando(self):
        app = self._abrir()
        chamadas = []
        caixa = app._caixa_marcacao(app.lista_tarefas, lambda: chamadas.append(caixa.get()))
        self.assertEqual(caixa.get(), 0)
        caixa._clicou()
        caixa._clicou()
        self.assertEqual(chamadas, [1, 0])
        caixa.select()
        self.assertEqual(caixa.get(), 1)

    def test_marcar_mostra_o_botao_resgatar_e_desmarcar_tira_a_pendencia(self):
        self._criar_tarefas(2)
        app = self._abrir()
        app.filtro_tipo_tarefas.set("Outras (2)")
        app._mudar_filtro_tipo("Outras (2)")
        escolhida = next(iter(app._linhas_tarefas))
        app._alternar(escolhida)
        app.update_idletasks()
        bloco = app._linhas_tarefas[escolhida][1]

        textos = []

        def coletar(w):
            for filho in w.winfo_children():
                try:
                    textos.append(filho.cget("text"))
                except Exception:
                    pass
                coletar(filho)
        coletar(bloco)
        self.assertIn("Resgatar", textos)
        app._alternar(escolhida)  # desmarcar a pendente
        app.update_idletasks()
        textos.clear()
        coletar(app._linhas_tarefas[escolhida][1])
        self.assertNotIn("Resgatar", textos)
        self.assertEqual(app.dados.pontos, 0)

    # ---------- painel de abas (substituiu o CTkTabview com seletor escondido) ----------
    def test_painel_de_abas_se_comporta_como_o_tabview(self):
        from ui_base import PainelAbas
        app = self._abrir()
        painel = PainelAbas(app)
        primeira = painel.add("Primeira")
        segunda = painel.add("Segunda")
        self.assertEqual(painel.get(), "Primeira")  # a primeira aba já nasce selecionada
        self.assertIs(painel.tab("Segunda"), segunda)
        painel.set("Segunda")
        self.assertEqual(painel.get(), "Segunda")
        self.assertIsNone(primeira.winfo_manager() or None)  # a anterior sai do layout
        self.assertEqual(segunda.winfo_manager(), "pack")
        with self.assertRaises(ValueError):
            painel.set("Não existe")
        self.assertEqual(painel.get(), "Segunda")
        painel.destroy()

    def test_so_existe_uma_barra_de_navegacao(self):
        app = self._abrir()
        import customtkinter as ctk
        from ui_base import BarraLateral

        def barras(widget):
            achadas = [widget] if isinstance(widget, (ctk.CTkSegmentedButton, BarraLateral)) else []
            for filho in widget.winfo_children():
                achadas += barras(filho)
            return achadas
        # além da barra de abas (_nav_abas) só existem os dois filtros da aba Tarefas; nada de seletor escondido
        nomes_das_abas = set(app._abas_visiveis)
        barras_de_abas = [b for b in barras(app) if nomes_das_abas <= set(b._buttons_dict)]
        self.assertEqual(barras_de_abas, [app._nav_abas])

    def test_menu_principal_fica_a_esquerda_por_padrao_e_troca_a_aba(self):
        from ui_base import BarraLateral
        app = self._abrir()
        app.update()  # os widgets são desenhados quando o Tk fica ocioso (ui_base: desenho adiado)
        self.assertIsInstance(app._nav_abas, BarraLateral)
        self.assertTrue(app._menu_na_lateral())
        nav, painel = app._nav_abas, app.abas
        # O menu está à esquerda do conteúdo. Espera o Tk calcular as posições (num runner lento, o desenho adiado
        # ainda não tinha acontecido e as duas ficavam em 0) e compara na tela, não relativo ao pai.
        fim = time.monotonic() + 3.0
        while time.monotonic() < fim and not nav.winfo_rootx() < painel.winfo_rootx():
            app.update()
            time.sleep(0.01)
        self.assertLess(nav.winfo_rootx(), painel.winfo_rootx())
        self.assertEqual(nav.get(), "Tarefas")
        nav._buttons_dict["Recompensas"].invoke()
        self.assertEqual(app.abas.get(), "Recompensas")
        self.assertEqual(nav.get(), "Recompensas")
        self.assertEqual(nav._buttons_dict["Recompensas"].cget("fg_color") != "transparent", True)
        self.assertEqual(nav._buttons_dict["Tarefas"].cget("fg_color"), "transparent")

    def test_menu_pode_voltar_para_cima_e_a_preferencia_fica_guardada(self):
        import customtkinter as ctk
        app = self._abrir()
        import time
        app._mudar_posicao_menu("Em cima")
        fim = time.monotonic() + 1.0  # a reconstrução é adiada (after) para não destruir o widget que a pediu
        while time.monotonic() < fim and not isinstance(app._nav_abas, ctk.CTkSegmentedButton):
            app.update()
            time.sleep(0.01)
        self.assertIsInstance(app._nav_abas, ctk.CTkSegmentedButton)
        self.assertEqual(app.abas.get(), "Configurações")  # reconstruiu na mesma aba
        with open(app._wifi_cfg_caminho, encoding="utf-8") as f:
            self.assertEqual(json.load(f)["menu"], "topo")
        app._mudar_posicao_menu("À esquerda")
        self.assertTrue(app._menu_na_lateral())  # a preferência vale já; a janela se refaz logo em seguida

    # ---------- Recompensas montadas em lotes ----------
    def _criar_recompensas(self, n):
        import dados
        d = dados.Dados()
        for i in range(n):
            d.adicionar_recompensa(f"Recompensa {i:02d}", 50 + i)

    def _aguardar_recompensas(self, app, limite=15.0):
        import time
        fim = time.monotonic() + limite
        while app._rec_gerador is not None and time.monotonic() < fim:
            app.update()
        self.assertIsNone(app._rec_gerador, "a montagem das recompensas não terminou")

    def test_recompensas_montam_em_lotes_sem_duplicar(self):
        self._criar_recompensas(30)
        app = self._abrir()
        app.REC_ORCAMENTO_INICIAL = 0  # nada na primeira fatia: deixa a montagem em lotes visível
        app.REC_ORCAMENTO_LOTE = 0.004
        app._selecionar_aba_navegacao("Recompensas")
        self.assertIsNotNone(app._rec_gerador)
        self.assertEqual(len(app._linhas_rec), 0)
        gerador = app._rec_gerador
        app._render_recompensas()  # pedido repetido com os mesmos dados no meio da montagem: não reinicia
        self.assertIs(app._rec_gerador, gerador)
        self._aguardar_recompensas(app)
        self.assertEqual(len(app._linhas_rec), 30)
        self.assertEqual(len(app._rec_widgets), 30)
        self.assertTrue(all(linha.winfo_exists() for _, linha in app._linhas_rec))
        self.assertEqual(len({id_ for id_, _ in app._linhas_rec}), 30)  # nenhuma linha repetida

    def test_mudanca_no_meio_da_montagem_recomeca_sem_sobras(self):
        self._criar_recompensas(20)
        app = self._abrir()
        app.REC_ORCAMENTO_INICIAL = 0.02
        app.REC_ORCAMENTO_LOTE = 0.004
        app._selecionar_aba_navegacao("Recompensas")
        antigo = app._rec_gerador
        app.dados.adicionar_recompensa("Recompensa nova", 10)
        app._render_recompensas()  # os dados mudaram: a montagem em andamento é descartada e refeita
        if antigo is not None:
            self.assertIsNot(app._rec_gerador, antigo)
        self._aguardar_recompensas(app)
        self.assertEqual(len(app._linhas_rec), 21)
        self.assertEqual(len(app._rec_widgets), 21)

    def test_recompensas_em_cartoes_tambem_montam_em_lotes(self):
        self._criar_recompensas(12)
        app = self._abrir()
        app.dados.definir_visao("cartoes")
        app.REC_ORCAMENTO_INICIAL = 0
        app.REC_ORCAMENTO_LOTE = 0.004
        app._selecionar_aba_navegacao("Recompensas")
        self.assertIsNotNone(app._rec_gerador)
        self._aguardar_recompensas(app)
        self.assertEqual(len(app._rec_widgets), 12)

    def test_saldo_muda_depois_de_montada_sem_refazer_a_lista(self):
        self._criar_recompensas(5)
        import dados
        d = dados.Dados()
        d.adicionar_tarefa("Uma", "outra", "facil")
        app = self._abrir()
        app._selecionar_aba_navegacao("Recompensas")
        self._aguardar_recompensas(app)
        widgets_antes = dict(app._rec_widgets)
        app._selecionar_aba_navegacao("Tarefas")
        app.filtro_tipo_tarefas.set("Outras (1)")
        app._mudar_filtro_tipo("Outras (1)")
        escolhida = next(iter(app._linhas_tarefas))
        app._alternar(escolhida)
        app._resgatar_tarefa(escolhida)  # só aqui o saldo muda
        app._selecionar_aba_navegacao("Recompensas")
        self.assertIsNone(app._rec_gerador)  # só o saldo mudou: nada é recriado
        self.assertEqual(app._rec_widgets.keys(), widgets_antes.keys())
        for id_, w in app._rec_widgets.items():
            self.assertIs(w["barra"], widgets_antes[id_]["barra"])

    def test_reconstruir_a_interface_abandona_a_montagem_em_andamento(self):
        self._criar_recompensas(15)
        app = self._abrir()
        app.REC_ORCAMENTO_INICIAL = 0
        app._selecionar_aba_navegacao("Recompensas")
        self.assertIsNotNone(app._rec_gerador)
        app._construir("Tarefas")  # ex.: troca de tema: tudo é destruído e criado de novo
        self.assertIsNone(app._rec_gerador)
        for _ in range(5):
            app.update()  # lotes agendados antes não podem falhar nem desenhar em widgets destruídos
        app._selecionar_aba_navegacao("Recompensas")
        app.REC_ORCAMENTO_INICIAL = 0.06
        self._aguardar_recompensas(app)
        self.assertEqual(len(app._rec_widgets), 15)


    def test_codigo_e_ip_aparecem_em_destaque_na_fonte_de_largura_fixa(self):
        import fontes_app
        import wifi_sync
        import customtkinter as ctk
        app = self._abrir()
        app._selecionar_aba_navegacao("Configurações")
        app.update_idletasks()
        token = str(app._wifi_cfg["token"])
        esperado_codigo = f"{token[:3]} {token[3:]}"
        esperado_ip = f"{app._wifi_ip}:{wifi_sync.PORTA}"

        def rotulos(widget):
            achados = [widget] if isinstance(widget, ctk.CTkLabel) else []
            for filho in widget.winfo_children():
                achados += rotulos(filho)
            return achados
        por_texto = {r.cget("text"): r for r in rotulos(app.abas.tab("Configurações"))}
        self.assertIn(esperado_codigo, por_texto)
        self.assertIn(esperado_ip, por_texto)
        for texto in (esperado_codigo, esperado_ip):
            fonte = por_texto[texto].cget("font")
            self.assertEqual(fonte.cget("family"), fontes_app.familia_mono())
            self.assertEqual(fonte.cget("weight"), "bold")
        # o código não aparece mais embutido no parágrafo de texto corrido
        self.assertFalse(any(f"digite no celular): {token}" in t for t in por_texto))

    def test_reconstruir_a_interface_em_outra_aba(self):
        app = self._abrir()
        app._construir("Configurações")
        app.update_idletasks()
        self.assertEqual(app.abas.get(), "Configurações")
        self.assertIn("Configurações", app._abas_montadas)
        self.assertNotIn("Recompensas", app._abas_montadas)

    def test_inicio_na_bandeja_nao_monta_a_janela_ate_abrir(self):
        import bandeja

        class BandejaFalsa:
            def __init__(self, *a, **k):
                self.ativa = False

            def iniciar(self):
                self.ativa = True

            def parar(self):
                self.ativa = False

        with open(os.path.join(self.tmp.name, "wifi_sync.json"), "w", encoding="utf-8") as f:
            json.dump({"token": "123456", "bandeja": True}, f)
        self._criar_tarefas(2, "diaria")  # o filtro inicial da aba é "Recorrentes"
        sys.argv[:] = [sys.argv[0], "--minimizado"]
        with mock.patch.object(bandeja, "disponivel", return_value=True), \
                mock.patch.object(bandeja, "Bandeja", BandejaFalsa):
            app = self._abrir()
            self.assertFalse(app._ui_construida)
            self.assertFalse(hasattr(app, "lbl_pontos"))
            app.atualizar()  # a sincronização com o celular pode chamar isto: não pode falhar sem janela
            app.atualizar_tarefas()
            app._iniciar_bandeja()
            self.assertIsNotNone(app._bandeja)
            self.assertFalse(app._ui_construida)  # continua escondida e sem montar
            app._mostrar()  # primeira abertura (pela bandeja): monta tudo
            self.assertTrue(app._ui_construida)
            self.assertTrue(hasattr(app, "lbl_pontos"))
            self.assertEqual(app._abas_montadas, {"Tarefas"})
            self.assertGreaterEqual(len(app._linhas_tarefas), 1)

    def test_bandeja_que_falha_nao_deixa_o_programa_invisivel(self):
        import bandeja

        class BandejaQuebrada:
            def __init__(self, *a, **k):
                raise RuntimeError("sem suporte a bandeja")

        with open(os.path.join(self.tmp.name, "wifi_sync.json"), "w", encoding="utf-8") as f:
            json.dump({"token": "123456", "bandeja": True}, f)
        sys.argv[:] = [sys.argv[0], "--minimizado"]
        with mock.patch.object(bandeja, "disponivel", return_value=True), \
                mock.patch.object(bandeja, "Bandeja", BandejaQuebrada):
            app = self._abrir()
            self.assertFalse(app._ui_construida)
            app._iniciar_bandeja()
            self.assertIsNone(app._bandeja)
            self.assertTrue(app._ui_construida)  # como a bandeja não subiu, a janela é montada e mostrada


if __name__ == "__main__":
    unittest.main()
