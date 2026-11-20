"""Lista de tarefas para celular - Estatísticas, menu Mais e Histórico."""
from datetime import datetime

import flet as ft

from dados import fmt_reais
from tela_base import CYBER_CIANO, CYBER_VERMELHO, VERSAO_APP, bloco, cyberpunk_ativo, moeda, txt


class MaisTela:
    # ------------------------------------------------------------- estatísticas
    def v_stats(self):
        d = self.dados
        e = d.info_estatisticas()
        cinza = ft.Colors.ON_SURFACE_VARIANT

        def cartao(titulo, valor, com_moeda=False, sub=None):
            linha = [txt(valor, 20, True)] + ([moeda(18)] if com_moeda else [])
            return bloco(
                expand=True, padding=12, border_radius=12, bgcolor=ft.Colors.SURFACE_CONTAINER_HIGH,
                content=ft.Column([txt(titulo, 11, cor=cinza), ft.Row(linha, spacing=4), txt(sub or " ", 10, cor=cinza)], spacing=2))

        def dias(n):
            return f"{n} dia{'s' if n != 1 else ''}"

        grade = ft.Column([
            ft.Row([cartao("Saldo atual", e["saldo"], True, f"≈ {fmt_reais(e['equivalente_reais'])}"), cartao("Pontos ganhos", e["total_ganho"], True)], spacing=8),
            ft.Row([cartao("Pontos gastos", e["total_gasto"], True), cartao("Tarefas concluídas", e["tarefas"])], spacing=8),
            ft.Row([cartao("Sequência atual", dias(e["sequencia_atual"]), False, f"Melhor: {dias(e['melhor_sequencia'])}"), cartao("Recompensas resgatadas", e["resgates"])], spacing=8),
        ], spacing=8)
        produtivo = d.horario_produtivo()
        if produtivo:
            h = produtivo["hora"]
            grade.controls.append(ft.Row([cartao(
                "Horário mais produtivo", f"{h:02d}h–{(h + 1) % 24:02d}h", False,
                f"{produtivo['parte']}% das tarefas dos últimos 60 dias")], spacing=8))
        grade.controls.append(ft.OutlinedButton("Resumo da semana", icon=ft.Icons.SUMMARIZE_OUTLINED,
                                                on_click=lambda ev: self.ver_resumo_semana(), key="resumo_semana"))

        serie = (d.serie_meses(12) if self.modo_grafico == "Meses" else
                 d.serie_semanas(8) if self.modo_grafico == "Semanas" else d.serie_dias(14))
        maximo = max([v for _, v in serie] + [1])
        barras = []
        meses = self.modo_grafico == "Meses"

        def curto(v):  # 1240 -> "1,2k": cabe na barra estreita dos meses
            if not meses or v < 1000:
                return v
            return f"{v / 1000:.1f}k".replace(".", ",") if v < 10000 else f"{v / 1000:.0f}k"
        for rotulo, valor in serie:
            altura = max(2, int(130 * max(0, valor) / maximo)) if valor > 0 else 2
            if meses:
                rotulo = rotulo[:3]  # só "nov": "nov/26" não cabe em 12 barras
            barras.append(ft.Column(
                [txt(curto(valor) if valor else "", 9 if not meses else 8, cor=cinza), ft.Container(height=altura, bgcolor=ft.Colors.PRIMARY if valor else ft.Colors.OUTLINE_VARIANT,
                                                                       border_radius=ft.BorderRadius.only(top_left=4, top_right=4), width=None, expand=False),
                 txt(rotulo, 8 if self.modo_grafico in ("Dias", "Meses") else 10, cor=cinza)],
                spacing=2, expand=True, horizontal_alignment=ft.CrossAxisAlignment.CENTER, alignment=ft.MainAxisAlignment.END))
        seg = ft.SegmentedButton(selected=[self.modo_grafico], show_selected_icon=False, key="grafico",
                                 segments=[ft.Segment(value="Meses", label=ft.Text("Meses")),
                                           ft.Segment(value="Semanas", label=ft.Text("Semanas")),
                                           ft.Segment(value="Dias", label=ft.Text("Dias")),
                                           ft.Segment(value="Constância", label=ft.Text("Constância"))],
                                 on_change=self.trocar_grafico)
        if self.modo_grafico == "Constância":
            titulo = "Constância: recorrentes feitas por dia"
            corpo = self._quadro_constancia()
        else:
            titulo = {"Meses": "Pontos ganhos por mês (12 últimos)", "Semanas": "Pontos ganhos por semana (8 últimas)"}.get(
                self.modo_grafico, "Pontos ganhos por dia (14 últimos)")
            corpo = ft.Container(ft.Row(barras, spacing=3, vertical_alignment=ft.CrossAxisAlignment.END), height=175)
        grafico = bloco(
            padding=12, border_radius=12, bgcolor=ft.Colors.SURFACE_CONTAINER_HIGH,
            content=ft.Column([txt(titulo, 13, True), ft.Row([seg], alignment=ft.MainAxisAlignment.END),
                               ft.Container(height=6), corpo], spacing=4))
        controles = [ft.Container(grade, padding=ft.Padding.only(left=12, right=12, top=12)),
                     ft.Container(grafico, padding=12)]
        freq = d.frequencia_semanais()
        if freq:  # semanais: quantas vezes cada uma foi feita nesta semana
            linhas = [txt("Semanais: vezes nesta semana", 13, True)]
            for f in freq:
                linhas.append(ft.Row([
                    txt(f["nome"], 13, expand=True, max_lines=1, overflow=ft.TextOverflow.ELLIPSIS),
                    txt(f"{f['esta_semana']}x · média {str(round(f['media'], 1)).replace('.', ',')}x", 12, cor=cinza),
                ], spacing=8))
            linhas.append(txt("Média das 4 semanas anteriores.", 10, cor=cinza))
            controles.append(ft.Container(
                bloco(ft.Column(linhas, spacing=6), padding=12, border_radius=12,
                             bgcolor=ft.Colors.SURFACE_CONTAINER_HIGH),
                padding=ft.Padding.only(left=12, right=12, bottom=12)))
        return ft.ListView(controls=controles, expand=True)

    SEMANAS_CONSTANCIA = 15

    def _quadro_constancia(self):
        """Um quadradinho por dia (colunas = semanas): mais forte nos dias em que fez mais recorrentes. Tocar num dia
        mostra quantas foram feitas."""
        cinza = ft.Colors.ON_SURFACE_VARIANT
        colunas = self.dados.calendario_constancia(self.SEMANAS_CONSTANCIA)
        opacidade = {1: 0.35, 2: 0.6, 3: 0.82, 4: 1.0}

        def cor(nivel):
            if nivel is None:
                return ft.Colors.SURFACE_CONTAINER_HIGHEST
            if nivel == 0:
                return ft.Colors.OUTLINE_VARIANT
            return ft.Colors.with_opacity(opacidade[nivel], ft.Colors.PRIMARY)

        lado = 14
        grade = []
        for coluna in colunas:
            celulas = []
            for dia in coluna:
                if dia is None:
                    celulas.append(ft.Container(width=lado, height=lado))
                else:
                    celulas.append(ft.Container(width=lado, height=lado, border_radius=3, bgcolor=cor(dia["nivel"]),
                                                tooltip=dia["texto"], key=f"dia_{dia['dia']}"))
            grade.append(ft.Column(celulas, spacing=3, tight=True))
        legenda = ft.Row([txt("menos", 10, cor=cinza)]
                         + [ft.Container(width=10, height=10, border_radius=2, bgcolor=cor(n)) for n in (0, 1, 2, 3, 4)]
                         + [txt("mais", 10, cor=cinza)], spacing=3, alignment=ft.MainAxisAlignment.END)
        return ft.Column([ft.Row(grade, spacing=3, alignment=ft.MainAxisAlignment.CENTER, key="quadro_constancia"),
                          legenda, txt("Toque e segure num dia para ver quantas recorrentes foram feitas.", 10, cor=cinza)],
                         spacing=6, tight=True)

    def trocar_grafico(self, e):
        sel = e.control.selected
        self.modo_grafico = sel[0] if isinstance(sel, (list, tuple, set)) else sel
        self.render()

    # --------------------------------------------------------------------- mais
    def v_mais(self):
        def item(icone, titulo, sub, destino, chave):
            return ft.ListTile(leading=ft.Icon(icone), title=ft.Text(titulo), subtitle=ft.Text(sub), key=chave, on_click=lambda e: self.ir(destino))

        return ft.ListView(controls=[
            item(ft.Icons.HISTORY, "Histórico", "Tudo o que você concluiu e resgatou", "historico", "ir_historico"),
            item(ft.Icons.PLAYLIST_ADD_CHECK, "Modelos de rotina", "Crie várias tarefas de uma vez (ex.: rotina da manhã)",
                 "modelos", "ir_modelos"),
            item(ft.Icons.DELETE_OUTLINE, "Lixeira", self._resumo_lixeira(), "lixeira", "ir_lixeira"),
            item(ft.Icons.SETTINGS, "Configurações", "Pontos, bônus, valor do ponto e aparência", "config", "ir_config"),
            item(ft.Icons.SYNC, "Dados e sincronização", self.resumo_sinc(), "dados", "ir_dados"),
            ft.Container(txt(f"Tarefas · celular · versão {VERSAO_APP}", 11, cor=ft.Colors.ON_SURFACE_VARIANT), padding=16),
        ], expand=True)

    def ver_resumo_semana(self, inicio=None):
        """Resumo da semana (pontos e tarefas comparados com a anterior, melhor dia, mais esquecida, sequência)."""
        from datetime import timedelta
        d = self.dados
        r = d.resumo_da_semana(inicio)
        linhas = d.texto_resumo_da_semana(r)
        corpo = [txt(linhas[1], 18, True, key="resumo_total")] + [txt(x, 13) for x in linhas[2:]]

        def ir(dias):
            dlg.open = False
            dlg.update()
            self.ver_resumo_semana(r["inicio"] + timedelta(days=dias))

        def fechar(e):
            dlg.open = False
            dlg.update()

        acoes = [ft.TextButton("‹ Anterior", on_click=lambda e: ir(-7), key="resumo_anterior")]
        if r["inicio"] < d.semana_do_resumo():
            acoes.append(ft.TextButton("Próxima ›", on_click=lambda e: ir(7), key="resumo_proxima"))
        acoes.append(ft.TextButton("Fechar", on_click=fechar, key="fechar_resumo"))
        dlg = ft.AlertDialog(title=ft.Text(linhas[0]), content=ft.Column(corpo, tight=True, spacing=6, width=320),
                             actions=acoes, scrollable=True)
        self.page.show_dialog(dlg)
        return linhas

    def conferir_resumo_semana(self):
        """Uma vez por semana (a partir das 18h do último dia dela), ao abrir ou voltar ao app: mostra o resumo, se
        houve alguma atividade."""
        try:
            inicio = self.dados.semana_do_resumo()
            if self.prefs.get("resumo_semana_visto") == inicio.isoformat():
                return False
            r = self.dados.resumo_da_semana(inicio)
            if not (r["pontos"] or r["tarefas"] or r["pontos_anterior"]):
                return False
            self._guardar_pref(resumo_semana_visto=inicio.isoformat())
            self.ver_resumo_semana(inicio)
            return True
        except Exception:
            import logging
            logging.exception("Falha ao mostrar o resumo da semana")
            return False

    def _resumo_lixeira(self):
        n = len(self.dados.lixeira())
        if not n:
            return f"Vazia · o que você remover fica aqui por {self.dados.DIAS_LIXEIRA} dias"
        return f"{n} ite{'ns' if n != 1 else 'm'} removido{'s' if n != 1 else ''} nos últimos {self.dados.DIAS_LIXEIRA} dias"

    # ----------------------------------------------------------- modelos de rotina
    def v_modelos(self):
        cinza = ft.Colors.ON_SURFACE_VARIANT
        linhas = [ft.Container(txt("Um modelo guarda um conjunto de tarefas para criar todas de uma vez. Tarefas com o "
                                   "mesmo nome que já existem são puladas.", 12, cor=cinza),
                               padding=ft.Padding.symmetric(horizontal=16, vertical=4))]
        modelos = self.dados.modelos()
        if not modelos:
            linhas.append(ft.Container(txt("Nenhum modelo ainda. Toque em “Novo modelo”.", 13, cor=cinza), padding=16))
        for m in modelos:
            n = len(m["tarefas"])
            nomes = ", ".join(x["nome"] for x in m["tarefas"][:4]) + ("…" if n > 4 else "")
            linhas.append(ft.ListTile(
                title=ft.Text(m["nome"]), subtitle=ft.Text(f"{n} tarefa{'s' if n != 1 else ''}: {nomes}"),
                key=f"modelo_{m['nome']}",
                trailing=ft.Row([
                    ft.IconButton(icon=ft.Icons.PLAYLIST_ADD, tooltip="Criar as tarefas",
                                  on_click=lambda e, i=m["id"]: self.aplicar_modelo(i), key=f"aplicar_{m['nome']}"),
                    ft.IconButton(icon=ft.Icons.DELETE_OUTLINE, tooltip="Apagar o modelo",
                                  on_click=lambda e, i=m["id"]: self.apagar_modelo(i), key=f"apagar_{m['nome']}"),
                ], tight=True, spacing=0)))
        barra = ft.Row([ft.Container(self.barra_sub("Modelos de rotina"), expand=True),
                        ft.TextButton("Novo modelo", icon=ft.Icons.ADD, on_click=lambda e: self.dialogo_modelo(),
                                      key="novo_modelo")],
                       vertical_alignment=ft.CrossAxisAlignment.CENTER)
        return ft.Column([barra, ft.ListView(controls=linhas, expand=True)], expand=True, spacing=0)

    def aplicar_modelo(self, id_):
        ok, msg = self.dados.aplicar_modelo(id_)
        if ok:
            self._esquecer_linha()
            self.sub, self.aba = None, 0
            self.render()
        self.aviso(msg)

    def apagar_modelo(self, id_):
        m = next((x for x in self.dados.modelos() if x["id"] == id_), None)
        if m:
            self.dialogo("Apagar modelo", ft.Text(f"Apagar o modelo “{m['nome']}”? As tarefas já criadas continuam."),
                         lambda: self.dados.remover_modelo(id_), "Apagar")

    def dialogo_modelo(self):
        """Novo modelo: um nome e as tarefas que entram nele."""
        nome = ft.TextField(label="Nome do modelo (ex.: Rotina da manhã)", key="nome_modelo", autofocus=True)
        marcadas = {}
        caixas = []
        for t in sorted(self.dados.d["tarefas"], key=lambda x: x["nome"].casefold()):
            if t.get("arquivada"):
                continue
            c = ft.Checkbox(label=t["nome"], value=False, key=f"modelo_tarefa_{t['nome']}")
            marcadas[t["id"]] = c
            caixas.append(c)
        msg = ft.Text("", size=12, color=ft.Colors.ERROR)
        self.campos = {"nome_modelo": nome, "marcadas": marcadas, "msg": msg}
        conteudo = ft.Column([nome, txt("Tarefas do modelo", 13, True), *caixas, msg], tight=True, spacing=4, width=340)

        def salvar():
            ok, texto = self.dados.salvar_modelo(nome.value or "", [i for i, c in marcadas.items() if c.value])
            if not ok:
                msg.value = texto
                msg.update()
                return False
            self.aviso(texto)
            return True

        self.dialogo("Novo modelo", conteudo, salvar)

    # ---------------------------------------------------------------- lixeira
    def v_lixeira(self):
        cinza = ft.Colors.ON_SURFACE_VARIANT
        linhas = [ft.Container(txt(f"Removidas nos últimos {self.dados.DIAS_LIXEIRA} dias. Ao restaurar, voltam também "
                                   "no PC na próxima sincronização.", 12, cor=cinza),
                               padding=ft.Padding.symmetric(horizontal=16, vertical=4))]
        itens = self.dados.lixeira()
        if not itens:
            linhas.append(ft.Container(txt("A lixeira está vazia.", 13, cor=cinza), padding=16))
        for e in itens:
            tipo = "Tarefa" if e["lista"] == "tarefas" else "Recompensa"
            quando = str(e.get("removida_em", ""))
            data = f"{quando[8:10]}/{quando[5:7]}" if len(quando) >= 10 else ""
            nome = e["item"].get("nome", "")
            linhas.append(ft.ListTile(
                leading=ft.Icon(ft.Icons.CHECK_BOX_OUTLINED if e["lista"] == "tarefas" else ft.Icons.CARD_GIFTCARD),
                title=ft.Text(nome), subtitle=ft.Text(f"{tipo} · removida em {data}"), key=f"lixo_{nome}",
                trailing=ft.TextButton("Restaurar", key=f"restaurar_{nome}",
                                       on_click=lambda ev, x=e: self.restaurar_da_lixeira(x["lista"], x["item"]["id"]))))
        acoes = [ft.Container(self.barra_sub("Lixeira"), expand=True)]
        if itens:
            acoes.append(ft.TextButton("Esvaziar", icon=ft.Icons.DELETE_FOREVER, key="esvaziar_lixeira",
                                       on_click=lambda e: self.dialogo(
                                           "Esvaziar lixeira", ft.Text("Apagar de vez tudo o que está na lixeira?"),
                                           lambda: self.dados.esvaziar_lixeira(), "Esvaziar")))
        return ft.Column([ft.Row(acoes, vertical_alignment=ft.CrossAxisAlignment.CENTER),
                          ft.ListView(controls=linhas, expand=True)], expand=True, spacing=0)

    def restaurar_da_lixeira(self, lista, id_):
        ok, msg = self.dados.restaurar_da_lixeira(lista, id_)
        self._esquecer_linha()
        self.render()
        self.aviso(msg)

    def barra_sub(self, titulo):
        return ft.Container(
            ft.Row([ft.IconButton(icon=ft.Icons.ARROW_BACK, tooltip="Voltar", on_click=lambda e: self.ir(None), key="voltar"), txt(titulo, 18, True)], spacing=4),
            padding=ft.Padding.only(left=4, top=4, bottom=2))

    def v_historico(self):
        linhas = []
        itens = self.dados.historico_exibicao()[:200]
        if not itens:
            linhas.append(ft.Container(txt("Sem histórico ainda.", 13, cor=ft.Colors.ON_SURFACE_VARIANT), padding=16))
        for h in itens:
            try:
                quando = datetime.fromisoformat(h["data"]).astimezone().strftime("%d/%m %H:%M")
            except ValueError:
                quando = h["data"][:16]
            if cyberpunk_ativo():
                cor = CYBER_CIANO if h["pontos"] > 0 else CYBER_VERMELHO
            else:
                cor = ft.Colors.GREEN_400 if h["pontos"] > 0 else ft.Colors.RED_300
            sinal = "+" if h["pontos"] > 0 else ""
            linhas.append(ft.Container(
                padding=ft.Padding.symmetric(horizontal=16, vertical=5),
                content=ft.Row([ft.Column([txt(h["descricao"], 14), txt(quando, 11, cor=ft.Colors.ON_SURFACE_VARIANT)], spacing=1, expand=True),
                                txt(f"{sinal}{h['pontos']}", 14, True, cor=cor), moeda(14)], spacing=4)))
        async def exportar(e):
            nome = f"historico-tarefas-{datetime.now():%Y-%m-%d}.csv"
            try:
                destino = await self.seletor.save_file(
                    dialog_title="Salvar histórico (planilha)", file_name=nome, file_type=ft.FilePickerFileType.CUSTOM,
                    allowed_extensions=["csv"], src_bytes=self.dados.exportar_csv().encode("utf-8"))
            except Exception as erro:
                self.aviso(f"Não consegui salvar a planilha: {erro}")
                return
            if destino:
                self.aviso("Planilha salva. Abre no Excel, no Google Planilhas ou no app de planilhas do celular.")

        barra = ft.Row([ft.Container(self.barra_sub("Histórico"), expand=True),
                        ft.TextButton("Exportar CSV", icon=ft.Icons.DOWNLOAD, on_click=exportar, key="exportar_csv")],
                       vertical_alignment=ft.CrossAxisAlignment.CENTER)
        return ft.Column([barra, ft.ListView(controls=linhas, expand=True)], expand=True, spacing=0)
