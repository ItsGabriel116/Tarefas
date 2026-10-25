"""Lista de tarefas para celular - cabeçalho e aba Tarefas."""
from datetime import date

import flet as ft

from dados import (
    DIAS_CURTOS, DIFICULDADES, TIPOS, UNIDADES, chave_nome, fmt_data_br, intervalo_valido, limite_valido,
    parse_data_br, resumo_recorrencia, texto_proxima, texto_progresso,
)
from tela_base import etiqueta, halloween_ativo, moeda, txt


class TarefasTela:
    # --------------------------------------------------------------- cabeçalho
    def v_cabecalho(self):
        d = self.dados
        info = d.info_sequencia()
        linhas = [ft.Row([txt("Seus pontos", 13, cor=ft.Colors.ON_SURFACE_VARIANT), moeda(26), txt(d.pontos, 28, True, key="saldo")],
                         spacing=8, vertical_alignment=ft.CrossAxisAlignment.CENTER)]
        if info["ativa"]:
            if not info["tem_diarias"]:
                sub = "Nenhuma recorrente para hoje" if info["ha_diarias"] else "Cadastre recorrentes para usar a sequência"
                extra = []
            elif info["hoje_ok"]:
                sub, extra = "Hoje: sequência garantida", []
            else:
                f = info["faltam"]
                sub = f"Hoje: faltam {f} recorrente{'s' if f != 1 else ''} · bônus +{info['proximo_bonus']}"
                extra = [moeda(12)]
            n = info["dias"]
            linhas.append(txt(f"Sequência: {n} dia{'s' if n != 1 else ''}", 13, True))
            linhas.append(ft.Row([txt(sub, 11, cor=ft.Colors.ON_SURFACE_VARIANT)] + extra, spacing=3))
        parada = self.aviso_sinc_parada()
        if parada:
            linhas.append(txt(parada, 11, cor=ft.Colors.ERROR, key="aviso_sinc"))
        meta = d.meta()
        if meta:
            frac = max(0.0, min(1.0, d.pontos / meta["custo"]))
            pronto = d.pontos >= meta["custo"]
            linhas.append(ft.Container(height=4))
            linhas.append(txt(f"{'🎃 ' if halloween_ativo() else ''}Meta: {meta['nome']}", 12, True, max_lines=1, overflow=ft.TextOverflow.ELLIPSIS))
            linhas.append(ft.Row([ft.ProgressBar(value=frac, expand=True, bar_height=8, border_radius=4),
                                  txt("Pronta!" if pronto else f"{d.pontos}/{meta['custo']}", 12), moeda(12)], spacing=6))
        return ft.Container(content=ft.Column(linhas, spacing=2), padding=ft.Padding.only(left=16, right=16, top=10, bottom=8),
                            bgcolor=ft.Colors.SURFACE_CONTAINER)

    # ------------------------------------------------------------------ tarefas
    def _tarefa_no_estado(self, tarefa, estado):
        """Classifica cada tarefa na visão principal sem alterar as regras de recorrência."""
        if tarefa.get("arquivada"):
            return False

        pendente_resgate = bool(tarefa.get("resgate_pendente"))
        concluida = bool(tarefa.get("concluida")) and not pendente_resgate
        futura = (
            tarefa.get("tipo") == "diaria"
            and not concluida
            and not self.dados.tarefa_visivel_hoje(tarefa)
        )

        if estado == "concluidas":
            return concluida
        if estado == "futuras":
            return futura
        return not concluida and not futura

    def v_tarefas(self):
        d = self.dados
        todas = d.d["tarefas"]

        # Abas principais: estado da tarefa. Os contadores consideram todas as categorias.
        def segmento_estado(chave, rotulo):
            n = sum(1 for t in todas if self._tarefa_no_estado(t, chave))
            return ft.Segment(value=chave, label=ft.Text(f"{rotulo} ({n})", size=12))

        estados = ft.SegmentedButton(
            selected=[self.estado_tarefas],
            show_selected_icon=False,
            key="filtro_estado_tarefas",
            segments=[
                segmento_estado("abertas", "Em aberto"),
                segmento_estado("concluidas", "Concluídas"),
                segmento_estado("futuras", "Futuras"),
            ],
            on_change=self.trocar_estado_tarefas,
        )

        # Filtros secundários: categoria da tarefa dentro do estado selecionado.
        def segmento_tipo(chave, rotulo):
            n = sum(
                1 for t in todas
                if t.get("tipo") == chave and self._tarefa_no_estado(t, self.estado_tarefas)
            )
            return ft.Segment(value=chave, label=ft.Text(f"{rotulo} ({n})", size=12))

        tipos = ft.SegmentedButton(
            selected=[self.tipo],
            show_selected_icon=False,
            key="filtro_tipo",
            segments=[
                segmento_tipo("diaria", "Recorrentes"),
                segmento_tipo("semanal", "Semanais"),
                segmento_tipo("outra", "Outras"),
            ],
            on_change=self.trocar_tipo,
        )

        filtradas = sorted(
            [
                t for t in todas
                if t.get("tipo") == self.tipo
                and self._tarefa_no_estado(t, self.estado_tarefas)
            ],
            key=lambda t: chave_nome(t["nome"]),
        )

        itens = [
            ft.Container(estados, padding=ft.Padding.symmetric(horizontal=10, vertical=8)),
            ft.Container(tipos, padding=ft.Padding.only(left=10, right=10, top=0, bottom=8)),
        ]

        aguardando = [t for t in todas if t.get("resgate_pendente") and not t.get("arquivada")]
        if aguardando:  # para quem marca várias durante o dia e resgata tudo no fim
            pontos = sum(self.dados.pontos_da_tarefa(t) for t in aguardando)
            n = len(aguardando)
            itens.append(ft.Container(
                padding=ft.Padding.only(left=16, right=10, top=0, bottom=6),
                content=ft.Row([
                    ft.Row([txt(f"{n} aguardando resgate · +{pontos}", 13, cor=ft.Colors.ON_SURFACE_VARIANT), moeda(14)],
                           spacing=4, expand=True),
                    ft.FilledButton("🎃 Resgatar todas" if halloween_ativo() else "Resgatar todas",
                                    on_click=lambda e: self.resgatar_todas(), key="resgatar_todas"),
                ], vertical_alignment=ft.CrossAxisAlignment.CENTER),
            ))

        if filtradas:
            itens.extend(self.linha_tarefa(t, fora=(self.estado_tarefas == "futuras")) for t in filtradas)
        else:
            mensagens = {
                "abertas": "Nada em aberto nesta categoria.",
                "concluidas": "Nenhuma tarefa concluída nesta categoria.",
                "futuras": "Nenhuma tarefa futura nesta categoria.",
            }
            itens.append(
                ft.Container(
                    txt(mensagens.get(self.estado_tarefas, "Nenhuma tarefa para mostrar."), 13,
                        cor=ft.Colors.ON_SURFACE_VARIANT),
                    padding=ft.Padding.only(left=16, right=16, top=12, bottom=12),
                )
            )

        concluidas_categoria = [
            t for t in todas
            if t.get("tipo") == self.tipo and t.get("concluida") and not t.get("arquivada")
        ]
        if self.estado_tarefas == "concluidas" and concluidas_categoria:
            itens.append(
                ft.Row(
                    [
                        ft.TextButton(
                            "Limpar concluídas",
                            icon=ft.Icons.CLEANING_SERVICES,
                            on_click=self.limpar_concluidas,
                            key="limpar",
                        )
                    ],
                    alignment=ft.MainAxisAlignment.END,
                )
            )

        itens.append(ft.Container(height=84))
        return ft.ListView(controls=itens, expand=True, spacing=0)

    def trocar_estado_tarefas(self, e):
        sel = e.control.selected
        self.estado_tarefas = sel[0] if isinstance(sel, (list, tuple, set)) else sel
        self.render()

    def trocar_tipo(self, e):
        sel = e.control.selected
        self.tipo = sel[0] if isinstance(sel, (list, tuple, set)) else sel
        self.render()

    def linha_tarefa(self, t, fora=False):
        pts = self.dados.pontos_da_tarefa(t)
        aguardando_resgate = bool(t.get("resgate_pendente"))
        feita = bool(t["concluida"]) and not aguardando_resgate
        cinza = ft.Colors.ON_SURFACE_VARIANT
        # Indicador visual compacto de dificuldade: verde=fácil, amarelo=médio, vermelho=difícil.
        cores_dificuldade = {"facil": "#43A047", "media": "#FBC02D", "dificil": "#E53935"}
        cor_dificuldade = cores_dificuldade.get(t["dificuldade"], "#FBC02D")
        marcas = [ft.Container(
            width=10, height=10, bgcolor=cor_dificuldade, border_radius=5,
            tooltip=f"Dificuldade: {DIFICULDADES[t['dificuldade']]}",
        )]
        if t["tipo"] == "diaria":
            marcas.append(etiqueta(txt(resumo_recorrencia(t), 11, cor=cinza)))
            situacao = texto_proxima(t)  # tarefas por intervalo: vence hoje / atrasada / próxima data
            if situacao:
                marcas.append(etiqueta(txt(situacao[0], 11, cor=ft.Colors.ORANGE_400 if situacao[1] else cinza)))
            progresso = texto_progresso(t)  # tarefas com limite: quantas vezes já foram feitas no período
            if progresso:
                marcas.append(etiqueta(txt(progresso, 11, cor=cinza)))
        com_limite = t["tipo"] == "diaria" and limite_valido(t.get("limite")) is not None
        menu_itens = []
        if com_limite and t.get("contagem"):
            menu_itens.append(ft.PopupMenuItem(content=ft.Text("Desfazer a última vez"), icon=ft.Icons.UNDO, on_click=lambda e, i=t["id"]: self.desfazer_ultima(i)))
        if not feita and not aguardando_resgate:
            menu_itens.append(ft.PopupMenuItem(
                content=ft.Text("🖋️ Editar" if halloween_ativo() else "Editar"),
                icon=None if halloween_ativo() else ft.Icons.EDIT,
                on_click=lambda e, i=t["id"]: self.dialogo_tarefa(i)))
        menu_itens.append(ft.PopupMenuItem(
            content=ft.Text("🦇 Remover" if halloween_ativo() else "Remover"),
            icon=None if halloween_ativo() else ft.Icons.DELETE_OUTLINE,
            on_click=lambda e, i=t["id"]: self.remover_tarefa(i)))
        if fora:
            marca = ft.Container(width=12)
        elif com_limite and not feita:  # com limite em andamento: "+" registra mais uma vez (pode repetir no mesmo dia)
            marca = ft.IconButton(icon=ft.Icons.ADD_CIRCLE_OUTLINE, tooltip="Registrar mais uma vez",
                                  on_click=lambda e, i=t["id"]: self.registrar(i), key=f"tarefa_{t['nome']}")
        else:
            if halloween_ativo():
                marca = ft.TextButton(
                    content=ft.Text("🎃" if (feita or aguardando_resgate) else "☐", size=24,
                                    color="#FF9F1C" if (feita or aguardando_resgate) else ft.Colors.ON_SURFACE_VARIANT),
                    tooltip="Desmarcar tarefa" if (feita or aguardando_resgate) else "Concluir tarefa",
                    on_click=lambda e, i=t["id"]: self.alternar(i),
                    key=f"tarefa_{t['nome']}",
                )
            else:
                marca = ft.Checkbox(value=feita or aguardando_resgate,
                                    on_change=lambda e, i=t["id"]: self.alternar(i), key=f"tarefa_{t['nome']}")
        conteudo_linha = [
            marca,
            ft.Column([txt(t["nome"], 16, cor=cinza if (feita or fora) else None, max_lines=2, overflow=ft.TextOverflow.ELLIPSIS),
                       ft.Row(marcas, spacing=6, wrap=True)], spacing=3, expand=True),
        ]
        if aguardando_resgate and not fora:
            conteudo_linha.append(ft.FilledButton(
                "🎃 Resgatar" if halloween_ativo() else "Resgatar",
                on_click=lambda e, i=t["id"]: self.resgatar_tarefa(i),
                key=f"resgatar_tarefa_{t['id']}",
            ))
        else:
            conteudo_linha.append(etiqueta(moeda(14), txt(f"+{pts}", 12, cor=cinza if feita else None)))
        conteudo_linha.append(ft.PopupMenuButton(items=menu_itens, icon=ft.Icons.MORE_VERT))
        return ft.Container(
            padding=ft.Padding.only(left=8, right=0, top=2, bottom=2),
            content=ft.Row(conteudo_linha, vertical_alignment=ft.CrossAxisAlignment.CENTER, spacing=8),
        )

    def alternar(self, id_):
        ok, msg = self.dados.alternar_tarefa(id_)
        if ok and self.prefs.get("resgate_automatico"):
            t = self.dados._achar("tarefas", id_)
            if t and t.get("resgate_pendente"):  # opção ligada: os pontos entram na hora, sem o segundo toque
                ok, msg = self.dados.resgatar_tarefa(id_)
        if (not ok) or msg:
            self.aviso(msg)
        self.render()

    def resgatar_tarefa(self, id_):
        ok, msg = self.dados.resgatar_tarefa(id_)
        if (not ok) or msg:
            self.aviso(msg)
        self.render()

    def resgatar_todas(self):
        """Credita de uma vez todas as tarefas que estão aguardando resgate."""
        ok, msg = self.dados.resgatar_todas()
        if (not ok) or msg:
            self.aviso(msg)
        self.render()

    def registrar(self, id_):
        ok, msg = self.dados.registrar_tarefa(id_)
        if (not ok) or msg:
            self.aviso(msg)
        self.render()

    def desfazer_ultima(self, id_):
        ok, msg = self.dados.desfazer_ultima(id_)
        if not ok:
            self.aviso(msg)
        self.render()

    def limpar_concluidas(self, e=None):
        self.dados.limpar_concluidas()
        self.render()

    def remover_tarefa(self, id_):
        t = next((x for x in self.dados.d["tarefas"] if x["id"] == id_), None)
        if not t:
            return
        self.dialogo("Remover tarefa", ft.Text(f"Remover “{t['nome']}”?"), lambda: self.dados.remover_tarefa(id_), "Remover")

    def dialogo_tarefa(self, id_=None):
        t = next((x for x in self.dados.d["tarefas"] if x["id"] == id_), None)
        nome = ft.TextField(label="Nome", value=t["nome"] if t else "", autofocus=True, key="campo_nome")
        tipo = ft.Dropdown(label="Tipo", value=t["tipo"] if t else self.tipo, key="campo_tipo",
                           options=[ft.DropdownOption(key=k, text=v) for k, v in TIPOS.items()])
        dif = ft.Dropdown(label="Dificuldade", value=t["dificuldade"] if t else "media", key="campo_dif",
                          options=[ft.DropdownOption(key=k, text=v) for k, v in DIFICULDADES.items()])
        dias_sel = set(t.get("dias", [])) if t else set()
        chips = []

        def alternar_dia(e, i):
            # o Flet já inverte o "selected" do chip ao tocar; por isso o estado verdadeiro fica em dias_sel
            # (antes, inverter de novo aqui desfazia a marcação e nenhum dia ficava selecionado no Android)
            if i in dias_sel:
                dias_sel.discard(i)
            else:
                dias_sel.add(i)
            e.control.selected = i in dias_sel
            self.page.update()

        for i, rotulo in enumerate(DIAS_CURTOS):
            chips.append(ft.Chip(label=ft.Text(rotulo), selected=i in dias_sel, on_select=lambda e, i=i: alternar_dia(e, i), key=f"dia_{i}"))
        iv0 = intervalo_valido(t.get("intervalo")) if t else None
        lim0 = limite_valido(t.get("limite")) if t else None
        modo = ft.Dropdown(label="Repetição", value="limite" if lim0 else ("intervalo" if iv0 else "semana"), key="campo_modo",
                           options=[ft.DropdownOption(key="semana", text="Dias da semana"),
                                    ft.DropdownOption(key="intervalo", text="A cada N dias/semanas/meses"),
                                    ft.DropdownOption(key="limite", text="Até N vezes (em qualquer dia)")])
        vezes = ft.TextField(label="No máximo", value=str(lim0["vezes"]) if lim0 else "5", keyboard_type=ft.KeyboardType.NUMBER,
                             dense=True, width=120, key="campo_vezes")
        por = ft.Dropdown(label="vezes por", value=lim0["por"] if lim0 else "semana", dense=True, expand=True, key="campo_por",
                          options=[ft.DropdownOption(key="dia", text="dia"), ft.DropdownOption(key="semana", text="semana"),
                                   ft.DropdownOption(key="mes", text="mês")])
        cada = ft.TextField(label="A cada", value=str(iv0["cada"]) if iv0 else "3", keyboard_type=ft.KeyboardType.NUMBER,
                            dense=True, width=100, key="campo_cada")
        unidade = ft.Dropdown(label="Unidade", value=iv0["unidade"] if iv0 else "dias", dense=True, expand=True, key="campo_unidade",
                              options=[ft.DropdownOption(key=u, text=u) for u in UNIDADES])
        inicio = ft.TextField(label="Primeira vez em (dd/mm/aaaa)", key="campo_inicio",
                              value=fmt_data_br(date.fromisoformat(iv0["inicio"]) if iv0 else date.today()))
        bloco_semana = ft.Column([txt("Dias da semana (nenhum marcado = todos os dias)", 12, cor=ft.Colors.ON_SURFACE_VARIANT),
                                  ft.Row(chips, wrap=True, spacing=6, run_spacing=0)], visible=not iv0 and not lim0)
        bloco_intervalo = ft.Column([ft.Row([cada, unidade], spacing=8), inicio,
                                     txt("Aparece a partir dessa data e, depois de feita, só volta passado o intervalo "
                                         "(se atrasar, conta a partir de quando foi feita). Não entra na sequência diária.",
                                         11, cor=ft.Colors.ON_SURFACE_VARIANT)], visible=bool(iv0) and not lim0, spacing=8)
        bloco_limite = ft.Column([ft.Row([vezes, por], spacing=8),
                                  txt("Vale em qualquer dia e dá para fazer mais de uma vez no mesmo dia, até o limite do período. "
                                      "Cada vez vale os pontos da tarefa. Não entra na sequência diária.",
                                      11, cor=ft.Colors.ON_SURFACE_VARIANT)], visible=bool(lim0), spacing=8)
        bloco_dias = ft.Column([modo, bloco_semana, bloco_intervalo, bloco_limite], visible=tipo.value == "diaria", spacing=12)

        def modo_mudou(e):
            bloco_semana.visible = modo.value not in ("intervalo", "limite")
            bloco_intervalo.visible = modo.value == "intervalo"
            bloco_limite.visible = modo.value == "limite"
            self.page.update()

        modo.on_select = modo_mudou

        def tipo_mudou(e):
            bloco_dias.visible = tipo.value == "diaria"
            self.page.update()

        tipo.on_select = tipo_mudou
        erro = ft.Text("", color=ft.Colors.ERROR, size=12)
        self.campos = {"nome": nome, "tipo": tipo, "dif": dif, "dias": dias_sel, "chips": chips, "modo": modo, "cada": cada, "unidade": unidade, "inicio": inicio, "vezes": vezes, "por": por}

        def salvar():
            if not (nome.value or "").strip():
                erro.value = "Digite um nome."
                self.page.update()
                return False
            dias = sorted(dias_sel) if tipo.value == "diaria" else []
            intervalo = None
            limite = None
            if tipo.value == "diaria" and modo.value == "limite":
                try:
                    n = int((vezes.value or "").strip())
                    if not 1 <= n <= 99:
                        raise ValueError
                except ValueError:
                    erro.value = "Em “No máximo”, use um número inteiro de 1 a 99."
                    self.page.update()
                    return False
                limite = {"vezes": n, "por": por.value or "semana"}
                dias = []
            if tipo.value == "diaria" and modo.value == "intervalo":
                try:
                    n = int((cada.value or "").strip())
                    if not 1 <= n <= 999:
                        raise ValueError
                except ValueError:
                    erro.value = "Em “A cada”, use um número inteiro de 1 a 999."
                    self.page.update()
                    return False
                primeira = parse_data_br(inicio.value)
                if primeira is None:
                    erro.value = "Informe a data da primeira vez como dd/mm/aaaa."
                    self.page.update()
                    return False
                intervalo = {"cada": n, "unidade": unidade.value or "dias", "inicio": primeira.isoformat()}
                dias = []
            if t:
                self.dados.editar_tarefa(id_, nome.value, tipo.value, dif.value, dias, intervalo, limite)
            else:
                self.dados.adicionar_tarefa(nome.value.strip(), tipo.value, dif.value, dias, intervalo, limite)
                self.tipo = tipo.value

        self.dialogo("Editar tarefa" if t else "Nova tarefa",
                     ft.Column([nome, tipo, dif, bloco_dias, erro], tight=True, spacing=12, width=340), salvar)
