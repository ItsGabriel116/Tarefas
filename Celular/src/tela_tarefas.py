"""Lista de tarefas para celular - cabeçalho e aba Tarefas."""
import asyncio
import json
import logging
import re
from datetime import date, datetime, timedelta

import flet as ft

from atalhos_app import numero
from dados import (
    DIAS_CURTOS, DIFICULDADES, ORDENS_TAREFAS, TIPOS, UNIDADES, fmt_data_br, hora_valida, links_do_texto, nome_contem,
    intervalo_valido, limite_valido,
    limite_da_tarefa, limite_semanal, mascara_data_br, parse_data_br, pausada_em, quantidade_valida, resumo_recorrencia, texto_quantidade,
    fmt_quantidade, rodada_da_semana, subtarefa_feita,
    subtarefas_feitas, texto_proxima, texto_progresso,
)
from tela_base import (
    CYBER_AMARELO, CYBER_CIANO, CYBER_CONTORNO, CYBER_FUNDO, CYBER_VERMELHO, bloco, cyberpunk_ativo, escala_texto, halloween_ativo, moeda,
    txt, vibrar,
)


def _digitando_data(e):
    """Campo de data no teclado numérico (que não tem a barra): põe as barras enquanto se digita."""
    novo = mascara_data_br(e.control.value)
    if novo != e.control.value:
        e.control.value = novo
        e.control.update()


LARGURA_SELO = 66  # selo de pontos dos cartões de tarefa: cabe "+100" sem sobrar espaço com "+5"
COR_EVITAR = "#E0566A"  # hábitos a evitar (tiram pontos)


class TarefasTela:
    # --------------------------------------------------------------- cabeçalho
    def v_cabecalho(self, so_aviso=False):
        d = self.dados
        info = d.info_sequencia()
        cinza = ft.Colors.ON_SURFACE_VARIANT
        centro = ft.CrossAxisAlignment.CENTER
        # Painel em cartão: pontos à esquerda e, depois de um divisor, a sequência com o selo do dia.
        pontos = ft.Column([
            txt("Seus pontos", 12, cor=cinza),
            ft.Row([moeda(32), txt(d.pontos, 32, True, key="saldo")], spacing=8, vertical_alignment=centro),
        ], spacing=2)
        topo = [ft.Container(pontos, expand=True)]
        if info["ativa"]:
            verde = CYBER_CIANO if cyberpunk_ativo() else "#43A047"
            selo_cor, selo_extra = cinza, []
            if not info["tem_diarias"]:
                sub = "Nenhuma recorrente para hoje" if info["ha_diarias"] else "Cadastre recorrentes para usar a sequência"
            elif info["hoje_ok"]:
                sub, selo_cor = "Sequência garantida", verde
                selo_extra = [ft.Icon(ft.Icons.CHECK_CIRCLE, size=14, color=verde)]
            else:
                f = info["faltam"]
                sub = f"Falta{'m' if f != 1 else ''} {f} recorrente{'s' if f != 1 else ''} · +{info['proximo_bonus']}"
                selo_extra = [moeda(12)]
            n = info["dias"]
            selo = ft.Container(
                ft.Row(selo_extra + [txt(sub, 11, cor=selo_cor, expand=True)], spacing=4, vertical_alignment=centro),
                padding=ft.Padding.symmetric(horizontal=8, vertical=4), border_radius=12,
                bgcolor=ft.Colors.with_opacity(0.16, verde) if selo_cor == verde else ft.Colors.SURFACE_CONTAINER_HIGHEST)
            topo.append(ft.Container(width=1, height=52, bgcolor=ft.Colors.OUTLINE_VARIANT))
            topo.append(ft.Container(ft.Column([
                ft.Row([ft.Icon(ft.Icons.LOCAL_FIRE_DEPARTMENT, size=24, color="#FF7A2F"), txt(f"{n} dia{'s' if n != 1 else ''}", 20, True)], spacing=6,
                       vertical_alignment=centro),
                selo,
            ], spacing=4), expand=True))
        itens = [ft.Row(topo, spacing=14, vertical_alignment=centro)]
        meta = d.meta()
        if meta:
            frac = max(0.0, min(1.0, d.pontos / meta["custo"]))
            pronto = d.pontos >= meta["custo"]
            itens.append(ft.Container(height=2))
            # Nome da meta e contagem na mesma linha, com a barra inteira embaixo (antes a contagem espremia a barra).
            itens.append(ft.Row([
                txt(f"{'🎃 ' if halloween_ativo() else ''}Meta: {meta['nome']}", 12, True, max_lines=1,
                    overflow=ft.TextOverflow.ELLIPSIS, expand=True),
                txt("Pronta!" if pronto else f"faltam {numero(meta['custo'] - d.pontos)} ({d.pontos}/{numero(meta['custo'])})", 12), moeda(12),
            ], spacing=4, vertical_alignment=centro))
            itens.append(ft.Row([ft.ProgressBar(value=frac, expand=True, bar_height=8, border_radius=4)]))
        if cyberpunk_ativo():
            cartao = self._topo_cyber(info, itens[1:])
        else:
            cartao = ft.Container(content=ft.Column(itens, spacing=4), padding=ft.Padding.symmetric(horizontal=16, vertical=14),
                              border_radius=16, bgcolor=ft.Colors.SURFACE_CONTAINER_HIGH)
        blocos = [] if so_aviso else [cartao]
        parada = self.aviso_sinc_parada()
        if parada:  # uma linha só, abaixo do cartão; o toque abre Dados e sincronização
            dias = re.search(r"há (\d+ dias)", parada)
            curto = f"PC sem sincronizar há {dias.group(1)}" if dias else parada
            linha = ([txt(f"! {curto.upper()}  ›", 12, cor=CYBER_VERMELHO, font_family="monospace")] if cyberpunk_ativo()
                     else None)
            blocos.append(ft.Container(
                ft.Row(linha or [ft.Icon(ft.Icons.CLOUD_OUTLINED, size=16, color=cinza), txt(curto, 12, cor=cinza),
                        ft.Icon(ft.Icons.CHEVRON_RIGHT, size=16, color=cinza)], spacing=6, vertical_alignment=centro),
                key="aviso_sinc", tooltip=parada, ink=True, padding=ft.Padding.symmetric(horizontal=4, vertical=2),
                on_click=lambda e: self.ir("dados")))
        return ft.Container(content=ft.Column(blocos, spacing=2, horizontal_alignment=ft.CrossAxisAlignment.STRETCH),
                            padding=ft.Padding.only(left=10, right=10, top=10, bottom=0))

    def _topo_cyber(self, info, meta):
        """O topo do tema Cyberpunk: bloco amarelo com os pontos e um painel escuro com a sequência."""
        def mono(texto, tam, cor, **kw):
            return txt(texto, tam, cor=cor, font_family="monospace", **kw)

        pontos = ft.Column([
            mono("// SEUS PONTOS", 11, CYBER_FUNDO),
            ft.Row([mono("€$", 24, CYBER_FUNDO), mono(self.dados.pontos, 30, CYBER_FUNDO, key="saldo")], spacing=8),
        ], spacing=2, expand=True)
        topo = [pontos]
        if info["ativa"]:
            n = info["dias"]
            if not info["tem_diarias"]:
                estado = "SEM RECORRENTES"
            elif info["hoje_ok"]:
                estado = "✓ GARANTIDA"
            else:
                estado = f"FALTA{'M' if info['faltam'] != 1 else ''} {info['faltam']} · +{info['proximo_bonus']}"
            topo.append(bloco(ft.Column([mono(f"{n} DIA{'S' if n != 1 else ''}", 18, ft.Colors.ON_SURFACE),
                                         mono(estado, 11, CYBER_CIANO)], spacing=2),
                              bgcolor=CYBER_FUNDO, padding=ft.Padding.symmetric(horizontal=12, vertical=8)))
        linhas = [ft.Row(topo, spacing=10, vertical_alignment=ft.CrossAxisAlignment.CENTER)]
        if meta:  # a meta vai num painel escuro, para o texto continuar legível
            linhas.append(bloco(ft.Column(meta, spacing=4), bgcolor=CYBER_FUNDO, padding=8))
        return bloco(ft.Column(linhas, spacing=6), bgcolor=CYBER_AMARELO, border=ft.Border.all(1, CYBER_AMARELO),
                     padding=ft.Padding.symmetric(horizontal=14, vertical=12))

    # ------------------------------------------------------------------ tarefas
    def _tarefa_no_estado(self, tarefa, estado):
        """Classifica cada tarefa na visão principal sem alterar as regras de recorrência."""
        if tarefa.get("arquivada"):
            return False

        pendente_resgate = bool(tarefa.get("resgate_pendente"))
        concluida = bool(tarefa.get("concluida")) and not pendente_resgate
        futura = (
            (tarefa.get("tipo") == "diaria" or pausada_em(tarefa))
            and not concluida
            and not self.dados.tarefa_visivel_hoje(tarefa)
        )

        if estado == "concluidas":
            return concluida
        if estado == "futuras":
            return futura
        return not concluida and not futura

    @staticmethod
    def _esta_atrasada(t):
        """Tarefa por intervalo que passou do dia e continua em aberto (marcada e aguardando resgate não conta)."""
        if t.get("tipo") != "diaria" or t.get("concluida") or t.get("resgate_pendente"):
            return False
        situacao = texto_proxima(t)
        return bool(situacao and situacao[1])

    def _titulo_bloco(self, texto, cor):
        return ft.Container(txt(texto, 12, True, cor=cor), padding=ft.Padding.only(left=16, right=16, top=10, bottom=2))

    def _lista_na_tela(self, lista):
        """A lista de tarefas guardada ainda é a que está na tela (e não uma camada do deslize ou outra tela)?"""
        return (not self.sub and not self._camadas_gesto
                and getattr(self.corpo.content, "content", None) is lista)

    def _assinatura_linha(self, t, fora):
        """Tudo o que muda o desenho de um cartão de tarefa; igual à de antes = o cartão pode ser reaproveitado."""
        return json.dumps([t, fora, self.dados.texto_gatilho(t), self.dados.pontos_da_tarefa(t), halloween_ativo(), cyberpunk_ativo(),
                           self._ordem_manual(), self.prefs.get("deslizar_cartoes", True), escala_texto(),
                           date.today().isoformat()],
                          sort_keys=True, default=str)

    def _linha_reaproveitada(self, t, fora=False):
        """O cartão da tarefa: o mesmo controle de antes, se nada nela mudou (o Flet então não reenvia nada dele)."""
        sig = self._assinatura_linha(t, fora)
        antigo = self._linhas_antigas.get(t["id"])
        controle = antigo[1] if antigo and antigo[0] == sig else self.linha_tarefa(t, fora)
        self._linhas_novas[t["id"]] = (sig, controle)
        return controle

    def _esquecer_linha(self, id_=None):
        """Depois de uma ação sobre uma tarefa (o controle pode ter mudado no aparelho sem os dados mudarem, ex.: caixa
        marcada que a regra recusou): o cartão dela será refeito. Sem id, todos."""
        vivo = self._lista_tarefas_viva
        if vivo:
            if id_ is None:
                vivo["linhas"].clear()
            else:
                vivo["linhas"].pop(id_, None)

    def v_tarefas(self, reutilizar=True):
        """reutilizar=False (camadas do deslize): constrói tudo de novo e não mexe no que está na tela."""
        reutilizar = reutilizar and self.prefs.get("redesenho_parcial", True)
        vivo = self._lista_tarefas_viva if reutilizar else None
        lista = None
        self._linhas_antigas, self._linhas_novas = {}, {}
        if vivo and self._lista_na_tela(vivo["lista"]):
            lista, self._linhas_antigas = vivo["lista"], vivo["linhas"]
        todas = self.dados.d["tarefas"]
        filtros = self._filtros_tarefas(todas)
        itens = self._itens_da_lista(todas, filtros)
        if reutilizar:
            self._filtros_vivos = filtros
        manual = self._ordem_manual()
        if lista is not None and self._e_reordenavel(lista) != manual:
            lista = None  # trocou entre "Minha ordem" e as outras: outro tipo de lista
        topo, meio, fim = itens
        if manual:  # cartões arrastáveis; filtros, busca e rodapé fixos no cabeçalho/rodapé da lista
            if lista is None:
                lista = ft.ReorderableListView(expand=True, spacing=0, show_default_drag_handles=False,
                                               on_reorder=self.ao_reordenar, key="lista_reordenavel")
            lista.header, lista.controls, lista.footer = ft.Column(topo, spacing=0), meio, ft.Column(fim, spacing=0)
        elif lista is None:
            lista = ft.ListView(controls=topo + meio + fim, expand=True, spacing=0)
        else:
            lista.controls = topo + meio + fim  # a mesma lista da tela, só com a relação nova: os cartões iguais nem são reenviados
        if reutilizar:
            self._lista_tarefas_viva = {"lista": lista, "linhas": self._linhas_novas}
        return lista

    def _itens_da_lista(self, todas, filtros):
        """Os controles da lista em três partes: (topo: filtros e faixa de resgate, meio: os cartões, fim: rodapé).
        Também guarda em _ids_reordenaveis o id de cada controle do meio (None nos títulos de bloco)."""
        filtradas = self.dados.tarefas_em_ordem(
            t for t in todas if t.get("tipo") == self.tipo and self._tarefa_no_estado(t, self.estado_tarefas)
            and nome_contem(t["nome"], self.busca_tarefas))
        topo = list(filtros)
        faixa_foco = self._faixa_foco()
        if faixa_foco:
            topo.append(faixa_foco)
        faixa = self._faixa_resgate(todas)
        if faixa:
            topo.append(faixa)
        meio = self._blocos_tarefas(filtradas)
        fim = list(self._rodape_tarefas(todas))
        fim.append(ft.Container(height=88))  # folga para o botão "+" não cobrir a última linha
        return topo, meio, fim

    def _filtrar_sem_redesenhar_a_tela(self):
        """Busca enquanto se digita: troca só os cartões da lista e manda só a lista ao aparelho. O cabeçalho, o
        botão "+" e os próprios filtros (o campo de busca entre eles) não são tocados. O redesenho completo
        (render) recriava o que está em volta da lista e, com isso, o Android fechava o teclado a cada letra.
        Retorna False se não der (a lista da tela não é a guardada): quem chama faz o redesenho completo."""
        vivo = self._lista_tarefas_viva
        filtros = getattr(self, "_filtros_vivos", None)
        if not (vivo and filtros and self._lista_na_tela(vivo["lista"])):
            return False
        lista = vivo["lista"]
        self._linhas_antigas, self._linhas_novas = vivo["linhas"], {}
        topo, meio, fim = self._itens_da_lista(self.dados.d["tarefas"], filtros)
        if self._e_reordenavel(lista):
            lista.controls = meio  # o cabeçalho (com o campo de busca) não é reenviado: o teclado continua aberto
        else:
            lista.controls = topo + meio + fim
        vivo["linhas"] = self._linhas_novas
        try:
            lista.update()
        except Exception:  # lista ainda fora da página (não acontece no aparelho): manda a página inteira
            self.page.update()
        return True

    def _filtros_tarefas(self, todas):
        """Os dois filtros do topo, como no PC: a categoria (principal) e o estado (fichas pequenas)."""
        def segmento_tipo(chave, rotulo):  # quantas há no estado escolhido
            do_tipo = [t for t in todas if t.get("tipo") == chave and not t.get("arquivada")]
            n = sum(1 for t in do_tipo if self._tarefa_no_estado(t, self.estado_tarefas))
            nome = {"concluidas": "concluída", "futuras": "futura"}.get(self.estado_tarefas, "aberta")
            contagem = f"{n} {nome}{'s' if n != 1 else ''}"
            # Nome em cima e contagem embaixo, centralizados: os três botões ficam iguais em qualquer largura de
            # tela ou tamanho de letra (numa linha só, "Recorrentes (3 abertas)" quebrava e ficava torto).
            return ft.Segment(value=chave, label=ft.Column([
                ft.Text(rotulo.upper() if cyberpunk_ativo() else rotulo, size=12, weight=ft.FontWeight.W_500, max_lines=1, no_wrap=True,
                        overflow=ft.TextOverflow.ELLIPSIS, text_align=ft.TextAlign.CENTER),
                ft.Text(contagem, size=11, max_lines=1, no_wrap=True, text_align=ft.TextAlign.CENTER,
                        # no Cyberpunk a categoria escolhida é amarela: o contador fica escuro para ser lido
                        color=CYBER_FUNDO if cyberpunk_ativo() and self.tipo == chave else ft.Colors.ON_SURFACE_VARIANT),
            ], spacing=0, tight=True, horizontal_alignment=ft.CrossAxisAlignment.CENTER))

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

        def ficha_estado(chave, rotulo):  # o estado, dentro da categoria escolhida
            n = sum(1 for t in todas if t.get("tipo") == self.tipo and self._tarefa_no_estado(t, chave))
            return ft.Chip(
                label=ft.Text(rotulo if chave == "abertas" else f"{rotulo} ({n})", size=12, no_wrap=True,
                              color=CYBER_CIANO if cyberpunk_ativo() and self.estado_tarefas == chave else None),
                selected=self.estado_tarefas == chave,
                show_checkmark=False,
                visual_density=ft.VisualDensity.COMPACT,
                label_padding=ft.Padding.symmetric(horizontal=0, vertical=0),
                padding=ft.Padding.symmetric(horizontal=4, vertical=6),  # justo: os três cabem ao lado da lupa
                selected_color="#08252A" if cyberpunk_ativo() else None,
                border_side=(ft.BorderSide(1, CYBER_CIANO if self.estado_tarefas == chave else CYBER_CONTORNO)
                             if cyberpunk_ativo() else None),
                on_select=lambda e, k=chave: self.escolher_estado(k),
                key=f"estado_{chave}",
            )

        # Os três estados numa linha só (se a letra do aparelho for grande demais, a linha rola em vez de quebrar).
        estados = ft.Row(
            [ficha_estado("abertas", "Em aberto"), ficha_estado("concluidas", "Concluídas"), ficha_estado("futuras", "Futuras")],
            spacing=4, scroll=ft.ScrollMode.HIDDEN, expand=True,
        )
        aberta = self.busca_aberta or bool(self.busca_tarefas)
        lupa = ft.IconButton(icon=ft.Icons.SEARCH, icon_size=22, width=32, height=32, padding=0, tooltip="Buscar tarefa", key="abrir_busca",
                             selected=aberta, on_click=self.alternar_busca,
                             bgcolor=ft.Colors.SECONDARY_CONTAINER if aberta else None,
                             icon_color=(CYBER_FUNDO if aberta else CYBER_CIANO) if cyberpunk_ativo() else None)
        ordem_atual = self.dados.d["config"].get("ordenacao_tarefas", "nome")
        ordem = ft.PopupMenuButton(
            icon=ft.Icons.SORT, icon_size=22, tooltip="Ordem da lista", key="ordem", padding=0,
            items=[ft.PopupMenuItem(content=ft.Text(("✓ " if chave == ordem_atual else "    ") + rotulo),
                                    on_click=lambda e, k=chave: self.escolher_ordem(k))
                   for chave, rotulo in ORDENS_TAREFAS.items()])
        # A busca fica recolhida numa lupa ao lado dos estados; o campo aparece embaixo quando aberta.
        # O campo é o MESMO controle a cada redesenho: o Flet não o reenvia, então o teclado e o cursor ficam onde
        # estão e a lista pode filtrar a cada letra.
        if self._campo_busca is None:
            ao_digitar = self.prefs.get("busca_ao_digitar") is not False
            campo = ft.TextField(
                value=self.busca_tarefas, hint_text="Buscar tarefa", dense=True, height=40, text_size=13, expand=True,
                border_radius=2 if cyberpunk_ativo() else 20, border_color=ft.Colors.OUTLINE_VARIANT,
                content_padding=ft.Padding.symmetric(horizontal=12, vertical=0),
                prefix_icon=ft.Icons.SEARCH, key="campo_busca", on_submit=self.aplicar_busca,
                on_change=self.aplicar_busca if ao_digitar else None,
                suffix_icon=ft.IconButton(icon=ft.Icons.CLOSE, icon_size=16, tooltip="Limpar a busca",
                                          on_click=self.limpar_busca),
                autofocus=self.busca_aberta)
            self._campo_busca = campo
        return [
            ft.Container(tipos, padding=ft.Padding.only(left=10, right=10, top=6, bottom=6)),
            ft.Container(ft.Row([estados, lupa, ordem], spacing=0, vertical_alignment=ft.CrossAxisAlignment.CENTER),
                         padding=ft.Padding.only(left=10, right=2, top=0, bottom=4)),
            ft.Container(ft.Row([self._campo_busca]), visible=aberta,
                         padding=ft.Padding.only(left=10, right=10, top=0, bottom=6)),
        ]

    def _faixa_resgate(self, todas):
        """Faixa "N aguardando resgate" com o botão "Resgatar todas" (para quem marca várias e resgata no fim)."""
        aguardando = [t for t in todas if t.get("resgate_pendente") and not t.get("arquivada")]
        if not aguardando:
            return None
        pontos = sum(self.dados.pontos_da_tarefa(t) for t in aguardando)
        return bloco(
            margin=ft.Margin.symmetric(horizontal=10, vertical=4),
            padding=ft.Padding.only(left=14, right=8, top=4, bottom=4),
            bgcolor=ft.Colors.PRIMARY_CONTAINER, border_radius=12,
            content=ft.Row([
                ft.Row([txt(f"{len(aguardando)} aguardando resgate · +{pontos}", 13, cor=ft.Colors.ON_PRIMARY_CONTAINER), moeda(14)],
                       spacing=4, expand=True),
                ft.FilledButton("🎃 Resgatar todas" if halloween_ativo() else "Resgatar todas",
                                on_click=lambda e: self.resgatar_todas(), key="resgatar_todas"),
            ], vertical_alignment=ft.CrossAxisAlignment.CENTER),
        )

    # ---- temporizador de foco ----
    MINUTOS_FOCO = (5, 15, 25, 30, 45, 60)

    def dialogo_foco(self, id_):
        """Escolhe quantos minutos de foco para a tarefa. No fim, a tarefa é marcada sozinha (e o celular avisa)."""
        t = self.dados._achar("tarefas", id_)
        if not t:
            return
        escolha = ft.RadioGroup(
            value=str(self.prefs.get("minutos_foco", 25)), key="foco_minutos",
            content=ft.Row([ft.Radio(value=str(m), label=f"{m} min") for m in self.MINUTOS_FOCO], wrap=True, spacing=4))

        def comecar():
            minutos = int(escolha.value or 25)
            fim = datetime.now() + timedelta(minutes=minutos)
            self._guardar_pref(minutos_foco=minutos, foco={"id": id_, "nome": t["nome"], "fim": fim.isoformat(),
                                                             "minutos": minutos})
            self.retomar_foco()
            self.page.run_task(self.atualizar_lembretes)  # o aviso do fim, mesmo com o app fechado

        aviso = ("No fim, a tarefa é marcada sozinha e o celular vibra. "
                 + ("Se o app estiver fechado, chega uma notificação." if self.prefs.get("notificacoes")
                    else "Com as notificações ligadas (Configurações), avisa mesmo com o app fechado."))
        self.dialogo(f"Foco: {t['nome']}", ft.Column([escolha, txt(aviso, 12, cor=ft.Colors.ON_SURFACE_VARIANT)],
                                                      tight=True, spacing=10, width=320), comecar, texto_ok="Começar")

    def _restante_foco(self):
        foco = self.prefs.get("foco")
        if not foco:
            return None
        try:
            return (datetime.fromisoformat(foco["fim"]) - datetime.now()).total_seconds()
        except (KeyError, TypeError, ValueError):
            return None

    @staticmethod
    def _relogio(segundos):
        segundos = max(0, int(segundos + 0.999))
        return f"{segundos // 60:02d}:{segundos % 60:02d}"

    def _faixa_foco(self):
        restante = self._restante_foco()
        if restante is None:
            return None
        foco = self.prefs["foco"]
        total = max(1, foco.get("minutos", 25) * 60)
        self._txt_foco = txt(self._relogio(restante), 22, True, key="foco_relogio")
        self._barra_foco = ft.ProgressBar(value=max(0.0, min(1.0, 1 - restante / total)), expand=True)
        return bloco(
            margin=ft.Margin.symmetric(horizontal=10, vertical=4),
            padding=ft.Padding.only(left=14, right=8, top=6, bottom=8),
            bgcolor=ft.Colors.TERTIARY_CONTAINER, border_radius=12,
            content=ft.Column([
                ft.Row([ft.Icon(ft.Icons.TIMER_OUTLINED, color=ft.Colors.ON_TERTIARY_CONTAINER),
                        txt(f"Foco: {foco.get('nome', '')}", 13, cor=ft.Colors.ON_TERTIARY_CONTAINER, expand=True,
                            max_lines=1, overflow=ft.TextOverflow.ELLIPSIS),
                        self._txt_foco,
                        ft.TextButton("Parar", on_click=lambda e: self.parar_foco(), key="foco_parar")],
                       vertical_alignment=ft.CrossAxisAlignment.CENTER, spacing=8),
                ft.Row([self._barra_foco]),
            ], spacing=4, tight=True),
        )

    def retomar_foco(self):
        """Começa (ou retoma) a contagem do foco que estiver guardado; se já acabou, conclui na hora."""
        if self._restante_foco() is None:
            return
        self._foco_geracao = getattr(self, "_foco_geracao", 0) + 1
        try:
            self.page.run_task(self._laco_foco, self._foco_geracao)
        except Exception:
            logging.exception("Não consegui iniciar o temporizador de foco")
        self.render()

    async def _laco_foco(self, geracao):
        while geracao == getattr(self, "_foco_geracao", 0):
            restante = self._restante_foco()
            if restante is None:
                return
            if restante <= 0:
                self.concluir_foco()
                return
            relogio = getattr(self, "_txt_foco", None)
            if relogio is not None:
                try:
                    relogio.value = self._relogio(restante)
                    total = max(1, self.prefs["foco"].get("minutos", 25) * 60)
                    self._barra_foco.value = max(0.0, min(1.0, 1 - restante / total))
                    relogio.update()
                    self._barra_foco.update()
                except Exception:  # a faixa saiu da tela (outra aba): continua contando
                    logging.debug("Relógio do foco fora da tela", exc_info=True)
            await asyncio.sleep(1)

    def concluir_foco(self):
        foco = self.prefs.get("foco") or {}
        self._guardar_pref(foco=None)
        self._foco_geracao = getattr(self, "_foco_geracao", 0) + 1
        vibrar(self.page)
        t = self.dados._achar("tarefas", foco.get("id"))
        if t and not (t.get("concluida") or t.get("resgate_pendente")):
            self.alternar(t["id"])  # marca (o aviso dela já tem "Desfazer", como ao tocar na caixa)
        else:
            self.aviso("Foco concluído!")
            self.render()

    def parar_foco(self):
        self._guardar_pref(foco=None)
        self._foco_geracao = getattr(self, "_foco_geracao", 0) + 1
        try:
            self.page.run_task(self.atualizar_lembretes)  # tira o aviso do fim
        except Exception:
            logging.debug("Não consegui tirar o aviso do foco", exc_info=True)
        self.render()

    def _blocos_tarefas(self, filtradas):
        """As linhas da lista: atrasadas num bloco próprio no topo e as demais em "Em dia" (alfabética em cada bloco);
        sem nenhuma tarefa, a mensagem de lista vazia."""
        cinza = ft.Colors.ON_SURFACE_VARIANT
        if not filtradas:
            mensagens = {
                "abertas": "Nada em aberto nesta categoria.",
                "concluidas": "Nenhuma tarefa concluída nesta categoria.",
                "futuras": "Nenhuma tarefa futura nesta categoria.",
            }
            if self.busca_tarefas:
                mensagens = {self.estado_tarefas: f"Nenhuma tarefa com “{self.busca_tarefas}” aqui."}
            self._ids_reordenaveis = [None]
            return [ft.Container(
                txt(mensagens.get(self.estado_tarefas, "Nenhuma tarefa para mostrar."), 14, cor=cinza,
                    text_align=ft.TextAlign.CENTER),
                alignment=ft.Alignment.CENTER,
                padding=ft.Padding.only(left=16, right=16, top=28, bottom=20),
            )]
        atrasadas = [t for t in filtradas if self.estado_tarefas == "abertas" and self._esta_atrasada(t)]
        ids_atrasadas = {t["id"] for t in atrasadas}
        em_dia = [t for t in filtradas if t["id"] not in ids_atrasadas]
        itens, ids = [], []
        if atrasadas:
            itens.append(self._titulo_bloco(f"Atrasadas ({len(atrasadas)})", ft.Colors.ORANGE_400))
            ids.append(None)
            for t in atrasadas:
                itens.append(self._linha_reaproveitada(t))
                ids.append(t["id"])
            if em_dia:
                itens.append(self._titulo_bloco(f"Em dia ({len(em_dia)})", cinza))
                ids.append(None)
        for t in em_dia:
            itens.append(self._linha_reaproveitada(t, self.estado_tarefas == "futuras"))
            ids.append(t["id"])
        self._ids_reordenaveis = ids
        return itens

    def _rodape_tarefas(self, todas):
        """Depois da lista: o "Limpar concluídas"."""
        itens = []
        if self.estado_tarefas == "concluidas":
            if any(t.get("tipo") == self.tipo and t.get("concluida") and not t.get("arquivada") for t in todas):
                itens.append(ft.Row(
                    [ft.TextButton("Limpar concluídas", icon=ft.Icons.CLEANING_SERVICES,
                                   on_click=self.limpar_concluidas, key="limpar")],
                    alignment=ft.MainAxisAlignment.END,
                ))
        return itens

    def limpar_busca(self, e=None):
        if self._campo_busca is not None:
            self._campo_busca.value = ""
        self.busca_aberta = False
        if self.busca_tarefas:
            self.busca_tarefas = ""
        self.render()

    def alternar_busca(self, e=None):
        """A lupa abre o campo de busca; tocar de novo (ou no "X") limpa e fecha."""
        if self.busca_aberta or self.busca_tarefas:
            self.limpar_busca()
            return
        self.busca_aberta = True
        self._campo_busca = None  # campo novo, para já abrir com o teclado (autofocus)
        self.render()

    def aplicar_busca(self, e=None, campo=None):
        controle = campo if campo is not None else getattr(e, "control", None)
        nova = (getattr(controle, "value", "") or "").strip()
        if nova == self.busca_tarefas:
            return  # nada mudou (ex.: só espaços a mais): não redesenha
        self.busca_tarefas = nova
        if not self._filtrar_sem_redesenhar_a_tela():
            self.render()

    def escolher_ordem(self, chave):
        self.dados.definir_ordenacao_tarefas(chave)
        self._esquecer_linha()
        self.render()
        if chave == "manual":
            self.aviso("Arraste as tarefas pela alça ⠿ à esquerda do cartão.")

    def escolher_estado(self, chave):
        self.estado_tarefas = chave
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
        centro = ft.CrossAxisAlignment.CENTER
        atrasada = self._esta_atrasada(t)
        # Indicador visual compacto de dificuldade: verde=fácil, amarelo=médio, vermelho=difícil.
        cores_dificuldade = ({"facil": CYBER_CIANO, "media": CYBER_AMARELO, "dificil": CYBER_VERMELHO} if cyberpunk_ativo()
                             else {"facil": "#43A047", "media": "#FBC02D", "dificil": "#E53935"})
        cor_dificuldade = cores_dificuldade.get(t["dificuldade"], "#FBC02D")
        ponto = ft.Container(width=5, height=36, bgcolor=cor_dificuldade, border_radius=3)

        # Detalhes numa linha só, em texto simples separado por "·" (antes eram etiquetas com borda que quebravam em
        # várias linhas e deixavam cada tarefa com uma altura diferente).
        detalhes = []
        pausada = pausada_em(t)
        if pausada:
            detalhes.append((f"pausada até {t['pausada_ate'][8:10]}/{t['pausada_ate'][5:7]}", ft.Colors.ORANGE_400))
        if t["tipo"] == "diaria":
            progresso = texto_progresso(t)  # tarefas com limite: quantas vezes já foram feitas no período
            resumo = self.dados.texto_gatilho(t) or resumo_recorrencia(t)
            if not (progresso and resumo.startswith("Até ")):  # o progresso já diz o limite: não repete
                liberada = re.fullmatch(r"Após (\d+)× (.*) \((\d+)/\1\)", resumo)  # complementar já liberada
                if liberada:
                    n, origem = liberada.group(1), liberada.group(2)
                    resumo = f"Liberada após {n}× {origem}" if n != "1" else f"Liberada após {origem}"
                detalhes.append((resumo, cinza))
            situacao = texto_proxima(t)  # tarefas por intervalo: vence hoje / atrasada / próxima data
            if situacao:
                detalhes.append((situacao[0], ft.Colors.ORANGE_400 if situacao[1] else cinza))
            if progresso:
                detalhes.append((progresso.replace(" no dia", " hoje"), cinza))
        if t["tipo"] == "semanal" and limite_da_tarefa(t):  # semanal "até N vezes por semana"
            detalhes.append((texto_progresso(t), cinza))
        rodada = rodada_da_semana(self.dados.d, t)
        if rodada > 1:  # semanal reativada: mais uma vez na mesma semana
            detalhes.append((f"{rodada}ª vez nesta semana", cinza))
        evitar = bool(t.get("evitar"))
        if evitar:
            vezes_hoje = t.get("deslizes_hoje", 0)
            detalhes.append(("Hábito a evitar", COR_EVITAR))
            detalhes.append((f"{vezes_hoje}x hoje" if vezes_hoje else "nenhuma vez hoje", cinza))
        hora_feita = t.get("feita_as") if feita else (t.get("marcada_as") if aguardando_resgate else None)
        if hora_feita and not evitar:
            detalhes.append((f"feita às {hora_feita}", cinza))
        qtd = quantidade_valida(t.get("quantidade"))
        if qtd:
            detalhes.append((texto_quantidade(t) if not (feita or aguardando_resgate) else
                             f"meta {fmt_quantidade(qtd['meta'])}{' ' + qtd['unidade'] if qtd['unidade'] else ''}", cinza))
        if t.get("lembrete"):
            detalhes.append((f"lembrete {t['lembrete']}", cinza))
        if t.get("notas"):
            detalhes.append(("anotações", cinza))
        com_limite = limite_da_tarefa(t) is not None
        reativavel = t["tipo"] == "semanal" and feita and not fora and not com_limite
        trechos = []
        for i, (texto, cor) in enumerate(detalhes):
            if i:
                trechos.append(ft.TextSpan("  ·  ", style=ft.TextStyle(color=cinza)))
            trechos.append(ft.TextSpan(texto, style=ft.TextStyle(color=cor)))

        menu_itens = [ft.PopupMenuItem(content=ft.Text("Histórico"), icon=ft.Icons.QUERY_STATS,
                                       on_click=lambda e, i=t["id"]: self.ver_historico_tarefa(i)),
                      ft.PopupMenuItem(content=ft.Text("Soltar do topo" if t.get("fixada") else "Fixar no topo"),
                                       icon=ft.Icons.PUSH_PIN if t.get("fixada") else ft.Icons.PUSH_PIN_OUTLINED,
                                       on_click=lambda e, i=t["id"]: self.fixar_tarefa(i))]
        if qtd and t.get("evento_progresso") and not feita:
            menu_itens.append(ft.PopupMenuItem(content=ft.Text("Tirar o último registro"), icon=ft.Icons.REMOVE,
                                               on_click=lambda e, i=t["id"]: self.desfazer_progresso(i)))
        if pausada:
            menu_itens.append(ft.PopupMenuItem(content=ft.Text("Retomar"), icon=ft.Icons.PLAY_ARROW,
                                               on_click=lambda e, i=t["id"]: self.pausar_tarefa(i, None)))
        elif not t.get("evitar"):
            menu_itens.append(ft.PopupMenuItem(content=ft.Text("Pausar…"), icon=ft.Icons.PAUSE,
                                               on_click=lambda e, i=t["id"]: self.dialogo_pausa(i)))
        if t.get("notas"):
            menu_itens.append(ft.PopupMenuItem(content=ft.Text("Ver anotações"), icon=ft.Icons.NOTES,
                                               on_click=lambda e, i=t["id"]: self.ver_notas(i)))
        if evitar and t.get("deslizes_hoje"):
            menu_itens.append(ft.PopupMenuItem(content=ft.Text("Desfazer a última vez de hoje"), icon=ft.Icons.UNDO,
                                               on_click=lambda e, i=t["id"]: self.desfazer_deslize(i)))
        if not fora and not (evitar or feita or aguardando_resgate):
            menu_itens.append(ft.PopupMenuItem(content=ft.Text("Foco (temporizador)"), icon=ft.Icons.TIMER_OUTLINED,
                                               on_click=lambda e, i=t["id"]: self.dialogo_foco(i)))
        if com_limite and t.get("contagem"):
            menu_itens.append(ft.PopupMenuItem(content=ft.Text("Desfazer a última vez"), icon=ft.Icons.UNDO, on_click=lambda e, i=t["id"]: self.desfazer_ultima(i)))
        if not fora and self.dados.pode_desfazer_reativacao(t["id"]):
            menu_itens.append(ft.PopupMenuItem(content=ft.Text("Desfazer reativação"), icon=ft.Icons.UNDO,
                                               on_click=lambda e, i=t["id"]: self.desfazer_reativacao(i)))
        if reativavel:
            menu_itens.append(ft.PopupMenuItem(content=ft.Text("Reativar (fazer de novo)"), icon=ft.Icons.REPLAY,
                                               on_click=lambda e, i=t["id"]: self.reativar_tarefa(i)))
        if not feita and not aguardando_resgate:
            menu_itens.append(ft.PopupMenuItem(
                content=ft.Text("🖋️ Editar" if halloween_ativo() else "Editar"),
                icon=None if halloween_ativo() else ft.Icons.EDIT,
                on_click=lambda e, i=t["id"]: self.dialogo_tarefa(i)))
        menu_itens.append(ft.PopupMenuItem(
            content=ft.Text("🦇 Remover" if halloween_ativo() else "Remover"),
            icon=None if halloween_ativo() else ft.Icons.DELETE_OUTLINE,
            on_click=lambda e, i=t["id"]: self.remover_tarefa(i)))

        # Espaço fixo para a marcação: com larguras diferentes (caixa, "+" e botão da abóbora) os nomes não alinhavam.
        if fora:
            inicio = ft.Container(width=8)
        else:
            if evitar:  # hábito a evitar: o botão registra mais uma vez (tira os pontos)
                marca = ft.IconButton(icon=ft.Icons.REMOVE_CIRCLE_OUTLINE, icon_color=COR_EVITAR,
                                      tooltip=f"Aconteceu (−{pts} pontos)",
                                      on_click=lambda e, i=t["id"]: self.alternar(i), key=f"tarefa_{t['nome']}")
            elif qtd and not feita and not aguardando_resgate:  # com quantidade: "+" pergunta quanto fez
                marca = ft.IconButton(icon=ft.Icons.ADD_CIRCLE_OUTLINE, tooltip="Registrar quanto fez",
                                      on_click=lambda e, i=t["id"]: self.dialogo_quantidade(i), key=f"tarefa_{t['nome']}")
            elif com_limite and not feita:  # com limite em andamento: "+" registra mais uma vez (pode repetir no mesmo dia)
                marca = ft.IconButton(icon=ft.Icons.ADD_CIRCLE_OUTLINE, tooltip="Registrar mais uma vez",
                                      on_click=lambda e, i=t["id"]: self.registrar(i), key=f"tarefa_{t['nome']}")
            elif halloween_ativo():
                marcada = feita or aguardando_resgate
                marca = ft.Container(
                    content=ft.Text("🎃" if marcada else "☐", size=24,
                                    color="#FF9F1C" if marcada else ft.Colors.ON_SURFACE_VARIANT),
                    width=44, height=44, alignment=ft.Alignment.CENTER, border_radius=22, ink=True,
                    tooltip="Desmarcar tarefa" if marcada else "Concluir tarefa",
                    on_click=lambda e, i=t["id"]: self.alternar(i), key=f"tarefa_{t['nome']}",
                )
            else:
                marca = ft.Checkbox(value=feita or aguardando_resgate,
                                    on_change=lambda e, i=t["id"]: self.alternar(i), key=f"tarefa_{t['nome']}")
            inicio = ft.Container(content=marca, width=48, height=48, alignment=ft.Alignment.CENTER)

        titulo = ft.Row([
            *([ft.Icon(ft.Icons.PUSH_PIN, size=14, color=ft.Colors.PRIMARY)] if t.get("fixada") else []),
            txt(t["nome"], 16, cor=cinza if (feita or fora) else None, max_lines=2, overflow=ft.TextOverflow.ELLIPSIS, expand=True),
        ], spacing=8, vertical_alignment=centro)
        coluna = [titulo]
        if trechos:
            coluna.append(ft.Text(spans=trechos, size=12, font_family="monospace" if cyberpunk_ativo() else None))
        else:
            ponto.height = 20  # só o nome: a barra acompanha uma linha
        if qtd:  # barra fina com o quanto já foi feito
            frac = 1.0 if (feita or aguardando_resgate) else min(1.0, (t.get("progresso") or 0) / qtd["meta"])
            coluna.append(ft.Container(ft.ProgressBar(value=frac, bar_height=4, border_radius=2),
                                       padding=ft.Padding.only(top=2, right=8)))
        if t.get("subtarefas"):
            coluna.append(self._lista_subtarefas(t, fora or feita or aguardando_resgate))

        if aguardando_resgate and not fora:
            fim = ft.FilledButton(
                "🎃 Resgatar" if halloween_ativo() else "Resgatar",
                on_click=lambda e, i=t["id"]: self.resgatar_tarefa(i),
                style=ft.ButtonStyle(padding=ft.Padding.symmetric(horizontal=12, vertical=0)), height=34,
                key=f"resgatar_tarefa_{t['id']}",
            )
        elif reativavel:  # semanal concluída: dá para abrir de novo nesta semana sem esperar a semana virar
            fim = ft.OutlinedButton(
                "Reativar", icon=ft.Icons.REPLAY,
                on_click=lambda e, i=t["id"]: self.reativar_tarefa(i),
                style=ft.ButtonStyle(padding=ft.Padding.symmetric(horizontal=10, vertical=0)), height=34,
                tooltip="Fazer de novo nesta semana (os pontos já ganhos continuam)",
                key=f"reativar_tarefa_{t['id']}",
            )
        else:
            # Largura fixa (até 3 algarismos): os selos ficam do mesmo tamanho e as moedas, numa coluna só.
            fim = ft.Container(
                content=ft.Row([moeda(14), txt(f"−{pts}" if evitar else f"+{pts}", 13, True,
                                              cor=COR_EVITAR if evitar else (cinza if feita else None))],
                               spacing=4, tight=True, vertical_alignment=centro,
                               alignment=ft.MainAxisAlignment.CENTER),
                bgcolor=ft.Colors.SURFACE_CONTAINER_HIGHEST, border_radius=2 if cyberpunk_ativo() else 12,
                padding=ft.Padding.symmetric(horizontal=8, vertical=3),
                width=LARGURA_SELO if pts < 1000 else None, alignment=ft.Alignment.CENTER,
            )
        menu = ft.PopupMenuButton(items=menu_itens, icon=ft.Icons.MORE_VERT, icon_size=20, tooltip="Mais opções")
        meio = ft.Row([ponto, ft.Column(coluna, spacing=2, expand=True)], spacing=10, expand=True,
                      vertical_alignment=centro)
        partes = [inicio, meio, fim, menu]
        if self._ordem_manual() and not fora:  # "Minha ordem": alça para arrastar o cartão
            partes.insert(0, ft.ReorderableDragHandle(
                content=ft.Container(ft.Icon(ft.Icons.DRAG_INDICATOR, size=20, color=cinza), padding=ft.Padding.only(left=2)),
                key=f"alca_{t['id']}"))
        cartao = bloco(
            margin=ft.Margin.symmetric(horizontal=10, vertical=3),
            padding=ft.Padding.only(left=4, right=2, top=6, bottom=6),
            bgcolor=ft.Colors.SURFACE_CONTAINER, border_radius=12,
            border=ft.Border.all(1, ft.Colors.ORANGE_400) if atrasada else None,  # como no PC: contorno nas atrasadas
            opacity=0.7 if (feita or fora) else 1.0,
            content=ft.Row(partes, vertical_alignment=centro, spacing=6 if len(partes) == 4 else 4),
        )
        if fora or not self.prefs.get("deslizar_cartoes", True):
            return cartao
        return self._deslizavel(t, cartao, pode_marcar=not aguardando_resgate)

    def _lista_subtarefas(self, t, travada):
        """As subtarefas embaixo do nome: cada uma marcável com um toque (travadas com a tarefa já marcada)."""
        feitas, total = subtarefas_feitas(self.dados.d, t)
        cinza = ft.Colors.ON_SURFACE_VARIANT
        linhas = [txt(f"Subtarefas {feitas}/{total}", 11, cor=cinza)]
        for s in t["subtarefas"]:
            marcada = subtarefa_feita(self.dados.d, t, s)
            linhas.append(ft.Container(
                ft.Row([ft.Icon(ft.Icons.CHECK_BOX if marcada else ft.Icons.CHECK_BOX_OUTLINE_BLANK, size=18,
                                color=ft.Colors.PRIMARY if marcada else cinza),
                        txt(s["nome"], 13, cor=cinza if marcada else None, expand=True,
                            style=ft.TextStyle(decoration=ft.TextDecoration.LINE_THROUGH) if marcada else None)],
                       spacing=8, vertical_alignment=ft.CrossAxisAlignment.CENTER),
                padding=ft.Padding.symmetric(vertical=3), ink=not travada, border_radius=6,
                on_click=None if travada else (lambda e, i=t["id"], si=s["id"]: self.alternar_subtarefa(i, si)),
                key=f"sub_{t['id']}_{s['id']}"))
        return ft.Container(ft.Column(linhas, spacing=0), padding=ft.Padding.only(left=18, top=2))

    def alternar_subtarefa(self, id_, sub_id):
        self._esquecer_linha(id_)
        with self.dados.lote():  # marcar e já resgatar: uma gravação só
            ok, msg = self.dados.alternar_subtarefa(id_, sub_id)
            if ok:
                t = self.dados._achar("tarefas", id_)
                if t and t.get("resgate_pendente") and self.prefs.get("resgate_automatico"):
                    ok, msg = self.dados.resgatar_tarefa(id_)
        if ok:
            vibrar(self.page)
        if msg:
            self.aviso(msg)
        self.render()

    def alternar(self, id_):
        self._esquecer_linha(id_)
        antes = self.dados._achar("tarefas", id_)
        if antes and antes.get("evitar"):
            ok, msg = self.dados.alternar_tarefa(id_)
            if ok:
                vibrar(self.page)
                self._aviso_desfazer(f"“{antes['nome']}”: {msg}", lambda e: self.desfazer_deslize(id_))
            else:
                self.aviso(msg)
            self.render()
            return
        marcava = bool(antes) and not (antes.get("concluida") or antes.get("resgate_pendente"))
        with self.dados.lote():  # marcar e já resgatar: uma gravação só
            ok, msg = self.dados.alternar_tarefa(id_)
            if ok and self.prefs.get("resgate_automatico"):
                t = self.dados._achar("tarefas", id_)
                if t and t.get("resgate_pendente"):  # opção ligada: os pontos entram na hora, sem o segundo toque
                    ok, msg = self.dados.resgatar_tarefa(id_)
        if ok and marcava:
            depois = self.dados._achar("tarefas", id_) or {}
            self.som.tocar("marcar" if depois.get("resgate_pendente") else "resgatar")
        if not ok:
            self.aviso(msg)
        elif marcava:  # marcou: "Desfazer" por alguns segundos (dedo que escorregou)
            self._aviso_desfazer(msg or f"“{antes['nome']}” marcada.", lambda e: self._desfazer_marcacao(id_))
        elif msg:
            self.aviso(msg)
        self.render()

    def desfazer_acao(self):
        ok, msg = self.dados.desfazer_acao()
        self._esquecer_linha()
        self.render()
        self.aviso(msg)
        return ok

    def dialogo_quantidade(self, id_):
        """Tarefa com quantidade: quanto você fez agora (ou um dos atalhos: ¼ e ½ da meta, o que falta)."""
        t = self.dados._achar("tarefas", id_)
        q = quantidade_valida((t or {}).get("quantidade"))
        if not t or not q:
            return
        unidade = f" {q['unidade']}" if q["unidade"] else ""
        campo = ft.TextField(label=f"Fiz mais ({q['unidade'] or 'quantidade'})", keyboard_type=ft.KeyboardType.NUMBER,
                             autofocus=True, dense=True, key="campo_quantidade")
        erro = ft.Text("", color=ft.Colors.ERROR, size=12)
        falta = max(0.0, q["meta"] - (t.get("progresso") or 0))
        atalhos = []
        for v in (q["meta"] / 4, q["meta"] / 2, falta):
            v = round(v, 2) if v < 10 else round(v)
            if v > 0 and v not in atalhos:
                atalhos.append(v)

        def usar(v):
            campo.value = fmt_quantidade(v)
            self.page.update()

        chips = [ft.OutlinedButton(f"+{fmt_quantidade(v)}{unidade}", on_click=lambda e, x=v: usar(x),
                                   key=f"qtd_{fmt_quantidade(v)}") for v in atalhos]
        self.campos = {"quantidade": campo}

        def salvar():
            with self.dados.lote():
                ok, msg = self.dados.registrar_progresso(id_, campo.value)
                if ok and self.prefs.get("resgate_automatico"):
                    depois = self.dados._achar("tarefas", id_) or {}
                    if depois.get("resgate_pendente"):
                        ok, msg = self.dados.resgatar_tarefa(id_)
            if not ok:
                erro.value = msg
                self.page.update()
                return False
            depois = self.dados._achar("tarefas", id_) or {}
            if depois.get("resgate_pendente") or depois.get("concluida"):
                vibrar(self.page)
                self.som.tocar("marcar" if depois.get("resgate_pendente") else "resgatar")
            self._esquecer_linha(id_)
            self.aviso(msg)
            return None

        self.dialogo(f"{t['nome']}: {texto_quantidade(t)}",
                     ft.Column([campo, ft.Row(chips, wrap=True, spacing=6, run_spacing=6), erro], tight=True,
                               spacing=10, width=320), salvar, "Somar")

    def desfazer_progresso(self, id_):
        ok, msg = self.dados.desfazer_progresso(id_)
        self._esquecer_linha(id_)
        self.render()
        if msg:
            self.aviso(msg)

    def fixar_tarefa(self, id_):
        fixada = self.dados.fixar_tarefa(id_)
        if fixada is None:
            return
        self._esquecer_linha()
        self.render()
        self.aviso("Fixada no topo." if fixada else "Solta do topo.")

    def pausar_tarefa(self, id_, ate):
        ok, msg = self.dados.pausar_tarefa(id_, ate)
        self._esquecer_linha()
        self.render()
        if msg:
            self.aviso(msg)
        return ok

    def dialogo_pausa(self, id_):
        """Pausar até: amanhã, 1 ou 2 semanas, 1 mês ou uma data."""
        t = self.dados._achar("tarefas", id_)
        if not t:
            return
        hoje = date.today()
        data = ft.TextField(label="Ou até a data (dd/mm/aaaa)", dense=True, key="pausa_data",
                            keyboard_type=ft.KeyboardType.DATETIME, on_change=_digitando_data)
        erro = ft.Text("", color=ft.Colors.ERROR, size=12)
        escolha = {"dias": None}

        def opcao(rotulo, dias):
            def tocar(e):
                escolha["dias"] = dias
                for b in botoes:
                    b.style = None
                e.control.style = ft.ButtonStyle(bgcolor=ft.Colors.PRIMARY_CONTAINER)
                data.value = ""
                self.page.update()
            return ft.OutlinedButton(rotulo, on_click=tocar, key=f"pausa_{dias}")

        botoes = [opcao("Até amanhã", 1), opcao("1 semana", 7), opcao("2 semanas", 14), opcao("1 mês", 30)]
        self.campos = {"pausa_data": data, "pausa_escolha": escolha}

        def salvar():
            if (data.value or "").strip():
                ate = parse_data_br(data.value)
                if ate is None:
                    erro.value = "Digite a data como dd/mm/aaaa."
                    self.page.update()
                    return False
            elif escolha["dias"]:
                ate = hoje + timedelta(days=escolha["dias"])
            else:
                erro.value = "Escolha por quanto tempo."
                self.page.update()
                return False
            ok, msg = self.dados.pausar_tarefa(id_, ate)
            if not ok:
                erro.value = msg
                self.page.update()
                return False
            self._esquecer_linha()
            self.aviso(msg)
            return None

        self.dialogo(f"Pausar: {t['nome']}", ft.Column([
            txt("Enquanto pausada, ela fica em Futuras, não avisa e não quebra a sequência. Volta sozinha no dia "
                "seguinte ao fim da pausa.", 12, cor=ft.Colors.ON_SURFACE_VARIANT),
            ft.Row(botoes, wrap=True, spacing=6, run_spacing=6), data, erro], tight=True, spacing=10, width=320),
            salvar, "Pausar")

    def ver_historico_tarefa(self, id_):
        """Quantas vezes a tarefa foi feita (no mês, em 30 dias, no total), a sequência dela e as últimas vezes."""
        t = self.dados._achar("tarefas", id_)
        if not t:
            return
        h = self.dados.historico_da_tarefa(id_)
        cinza = ft.Colors.ON_SURFACE_VARIANT
        if t.get("evitar"):
            resumo = f"Aconteceu {h['nos_30_dias']}x nos últimos 30 dias" if h["total"] else "Nenhuma vez registrada."
        elif h["total"]:
            resumo = f"Feita {h['no_mes']}x neste mês · {h['nos_30_dias']}x em 30 dias · {h['total']}x no total"
            if h["sequencia"] > 1:
                resumo += f"\nSequência dela: {h['sequencia']} dias seguidos"
        else:
            resumo = "Ainda não foi feita nenhuma vez."
        linhas = [txt(resumo, 13, key="resumo_historico")]
        if h["vezes"]:
            linhas.append(txt("Últimas vezes", 13, True))
            for data, hora, pontos in h["vezes"]:
                sinal = "+" if pontos >= 0 else "−"
                linhas.append(ft.Row([txt(f"{data}  {hora}", 13, expand=True),
                                      txt(f"{sinal}{abs(pontos)}", 13, cor=cinza)], spacing=8))
        conteudo = ft.Column(linhas, tight=True, spacing=6, width=320)

        def fechar(e):
            dlg.open = False
            dlg.update()

        dlg = ft.AlertDialog(title=ft.Text(f"Histórico: {t['nome']}"), content=conteudo, scrollable=True,
                             actions=[ft.TextButton("Fechar", on_click=fechar, key="fechar_historico")])
        self.page.show_dialog(dlg)

    def ver_notas(self, id_):
        """As anotações da tarefa (dá para selecionar e copiar) e um botão para cada link."""
        t = self.dados._achar("tarefas", id_)
        if not t:
            return

        async def abrir(link):
            try:
                await self.abrir_endereco(link)
            except Exception:
                logging.warning("Não consegui abrir o link %s", link, exc_info=True)
                self.aviso("Não consegui abrir o link.")

        links = [ft.TextButton(link if len(link) <= 38 else link[:35] + "…", icon=ft.Icons.OPEN_IN_NEW,
                               on_click=lambda e, u=link: self.page.run_task(abrir, u), key=f"link_{i}")
                 for i, link in enumerate(links_do_texto(t.get("notas")))]
        conteudo = ft.Column([ft.Text(t.get("notas") or "", selectable=True, size=14, key="texto_notas"), *links],
                             tight=True, spacing=8, width=340, scroll=ft.ScrollMode.AUTO)
        self.dialogo(f"Anotações: {t['nome']}", conteudo, lambda: self.dialogo_tarefa(id_), texto_ok="Editar")

    def desfazer_deslize(self, id_):
        self._esquecer_linha(id_)
        ok, msg = self.dados.desfazer_deslize(id_)
        if not ok:
            self.aviso(msg)
        self.render()

    def _aviso_desfazer(self, texto, ao_desfazer):
        self.page.show_dialog(ft.SnackBar(ft.Text(texto), duration=6000,
                                          action=ft.SnackBarAction("Desfazer", on_click=ao_desfazer)))

    def _desfazer_marcacao(self, id_):
        t = self.dados._achar("tarefas", id_)
        if not t or not (t.get("concluida") or t.get("resgate_pendente")):
            return  # já foi desmarcada (ou removida) de outro jeito
        self._esquecer_linha(id_)
        ok, msg = self.dados.alternar_tarefa(id_)
        if not ok or msg:
            self.aviso(msg)
        self.render()

    # ---- deslizar o cartão (direita marca, esquerda remove) ----

    def _deslizavel(self, t, cartao, pode_marcar):
        """Envolve o cartão: deslizar para a direita marca (ou registra mais uma vez) e para a esquerda remove (com
        Desfazer). O cartão volta ao lugar e a lista é redesenhada com o resultado."""
        def fundo(cor, icone, texto, alinhamento):
            return ft.Container(
                ft.Row([ft.Icon(icone, color=ft.Colors.WHITE), ft.Text(texto, color=ft.Colors.WHITE, weight=ft.FontWeight.BOLD)],
                       spacing=6, tight=True),
                bgcolor=cor, alignment=alinhamento, padding=ft.Padding.symmetric(horizontal=22),
                margin=ft.Margin.symmetric(horizontal=10, vertical=3), border_radius=12)
        id_ = t["id"]
        direcao = ft.DismissDirection.HORIZONTAL if pode_marcar else ft.DismissDirection.END_TO_START

        async def decidir(e):
            try:
                await e.control.confirm_dismiss(False)  # nunca some de verdade: a ação muda os dados e a lista
            except Exception:
                logging.debug("confirm_dismiss falhou", exc_info=True)
            para_direita = getattr(e, "direction", None) in (ft.DismissDirection.START_TO_END, "startToEnd")
            if para_direita:
                vibrar(self.page)
                if limite_da_tarefa(t) is not None and not t.get("concluida"):
                    self.registrar(id_)
                else:
                    self.alternar(id_)
            else:
                self.remover_tarefa(id_)

        return ft.Dismissible(
            content=cartao, key=f"deslize_{id_}", dismiss_direction=direcao,
            background=(fundo(ft.Colors.RED_400, ft.Icons.REMOVE_CIRCLE_OUTLINE, "Aconteceu", ft.Alignment.CENTER_LEFT)
                        if t.get("evitar") else fundo(ft.Colors.GREEN_700, ft.Icons.CHECK, "Marcar", ft.Alignment.CENTER_LEFT)),
            secondary_background=fundo(ft.Colors.RED_700, ft.Icons.DELETE_OUTLINE, "Remover", ft.Alignment.CENTER_RIGHT),
            dismiss_thresholds={ft.DismissDirection.START_TO_END: 0.35, ft.DismissDirection.END_TO_START: 0.45},
            on_confirm_dismiss=decidir,
        )

    # ---- "Minha ordem": arrastar pela alça ----

    @staticmethod
    def _e_reordenavel(lista):
        return getattr(lista, "key", None) == "lista_reordenavel"

    def _ordem_manual(self):
        return self.dados.d["config"].get("ordenacao_tarefas") == "manual"

    def ao_reordenar(self, e):
        ids = list(getattr(self, "_ids_reordenaveis", []))
        velho, novo = getattr(e, "old_index", None), getattr(e, "new_index", None)
        if velho is None or novo is None or not (0 <= velho < len(ids)):
            return
        movido = ids.pop(velho)
        ids.insert(max(0, min(novo, len(ids))), movido)
        if movido is None:  # arrastou um título de bloco: nada a fazer
            self.render()
            return
        i = ids.index(movido)
        anterior = next((x for x in reversed(ids[:i]) if x), None)
        proximo = next((x for x in ids[i + 1:] if x), None)
        self._esquecer_linha()
        self.dados.mover_tarefa(movido, anterior, proximo)
        self.render()

    def resgatar_tarefa(self, id_):
        self._esquecer_linha(id_)
        ok, msg = self.dados.resgatar_tarefa(id_)
        if ok:
            self.som.tocar("resgatar")
        if (not ok) or msg:
            self.aviso(msg)
        self.render()

    def desfazer_reativacao(self, id_):
        self._esquecer_linha(id_)
        ok, msg = self.dados.desfazer_reativacao(id_)
        if (not ok) or msg:
            self.aviso(msg)
        self.render()

    def reativar_tarefa(self, id_):
        self._esquecer_linha(id_)
        ok, msg = self.dados.reativar_tarefa(id_)
        if (not ok) or msg:
            self.aviso(msg)
        self.render()

    def resgatar_todas(self):
        """Credita de uma vez todas as tarefas que estão aguardando resgate."""
        self._esquecer_linha()
        ok, msg = self.dados.resgatar_todas()
        if ok:
            self.som.tocar("resgatar")
        if (not ok) or msg:
            self.aviso(msg)
        self.render()

    def registrar(self, id_):
        self._esquecer_linha(id_)
        ok, msg = self.dados.registrar_tarefa(id_)
        if (not ok) or msg:
            self.aviso(msg)
        self.render()

    def desfazer_ultima(self, id_):
        self._esquecer_linha(id_)
        ok, msg = self.dados.desfazer_ultima(id_)
        if not ok:
            self.aviso(msg)
        self.render()

    def limpar_concluidas(self, e=None):
        self._esquecer_linha()
        self.dados.limpar_concluidas()
        self.render()

    def remover_tarefa(self, id_):
        t = next((x for x in self.dados.d["tarefas"] if x["id"] == id_), None)
        if not t:
            return

        def excluir():
            self._esquecer_linha(id_)
            self.dados.remover_tarefa(id_)

        self.dialogo("Excluir tarefa", ft.Text(f"Deseja realmente excluir “{t['nome']}”?"), excluir, "Excluir")

    def dialogo_tarefa(self, id_=None):
        t = next((x for x in self.dados.d["tarefas"] if x["id"] == id_), None)
        nome = ft.TextField(label="Nome", value=t["nome"] if t else "", autofocus=True, key="campo_nome",
                            **({} if t else {"multiline": True, "min_lines": 1, "max_lines": 5,
                                             "helper": "Para criar várias, cole uma por linha."}))
        tipo = ft.Dropdown(label="Tipo", value=t["tipo"] if t else self.tipo, key="campo_tipo",
                           options=[ft.DropdownOption(key=k, text=v) for k, v in TIPOS.items()])
        dif = ft.Dropdown(label="Dificuldade", value=t["dificuldade"] if t else "media", key="campo_dif",
                          options=[ft.DropdownOption(key=k, text=v) for k, v in DIFICULDADES.items()])
        dias_sel = set(t.get("dias", [])) if t else set()
        subtarefas = ft.TextField(
            label="Subtarefas (opcional, uma por linha)", multiline=True, min_lines=2, max_lines=8,
            value="\n".join(s["nome"] for s in (t or {}).get("subtarefas") or []), key="campo_subtarefas",
            helper="A última marcada conclui a tarefa.")
        lembrete = ft.TextField(label="Lembrete às (opcional)", value=(t or {}).get("lembrete") or "", hint_text="08:00",
                                key="campo_lembrete", dense=True, width=170, keyboard_type=ft.KeyboardType.DATETIME,
                                helper="Notificação nesse horário nos dias da tarefa.")
        notas = ft.TextField(label="Anotações (opcional)", value=(t or {}).get("notas") or "", multiline=True,
                             min_lines=2, max_lines=6, max_length=2000, key="campo_notas",
                             helper="Detalhes, links, endereço… Aparecem em “Ver anotações” no menu ⋮.")
        gatilho = (t or {}).get("gatilho") or {}
        origens = self.dados.origens_de_gatilho(t["id"] if t else None)
        origem = ft.Dropdown(label="Complementar: abrir depois de", key="campo_origem",
                             value=gatilho.get("tarefa") if any(o["id"] == gatilho.get("tarefa") for o in origens) else "",
                             options=[ft.DropdownOption(key="", text="Nenhuma")]
                             + [ft.DropdownOption(key=o["id"], text=o["nome"]) for o in origens])
        vezes_gatilho = ft.TextField(label="Feita quantas vezes", value=str(gatilho.get("vezes", 1)),
                                     keyboard_type=ft.KeyboardType.NUMBER, key="campo_vezes_gatilho")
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
        lim0 = limite_valido(t.get("limite")) if t and t["tipo"] == "diaria" else None
        lim_sem0 = limite_semanal(t.get("limite")) if t and t["tipo"] == "semanal" else None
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
                              keyboard_type=ft.KeyboardType.DATETIME, on_change=_digitando_data,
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
        vezes_semana = ft.TextField(label="Vezes por semana", value=str(lim_sem0["vezes"]) if lim_sem0 else "1",
                                    keyboard_type=ft.KeyboardType.NUMBER, dense=True, width=160, key="campo_vezes_semana")
        bloco_semanal = ft.Column([vezes_semana,
                                   txt("Com 1, é uma semanal comum (concluída, pode ser reativada). Com 2 ou mais, cada "
                                       "vez vale os pontos, até o limite da semana.", 11, cor=ft.Colors.ON_SURFACE_VARIANT)],
                                  visible=tipo.value == "semanal", spacing=8)

        def modo_mudou(e):
            bloco_semana.visible = modo.value not in ("intervalo", "limite")
            bloco_intervalo.visible = modo.value == "intervalo"
            bloco_limite.visible = modo.value == "limite"
            self.page.update()

        modo.on_select = modo_mudou

        def tipo_mudou(e):
            bloco_dias.visible = tipo.value == "diaria"
            bloco_semanal.visible = tipo.value == "semanal"
            self.page.update()

        tipo.on_select = tipo_mudou
        erro = ft.Text("", color=ft.Colors.ERROR, size=12)
        self.campos = {"nome": nome, "tipo": tipo, "dif": dif, "dias": dias_sel, "chips": chips, "modo": modo, "cada": cada, "unidade": unidade, "inicio": inicio, "vezes": vezes, "por": por, "vezes_semana": vezes_semana, "subtarefas": subtarefas,
                       "lembrete": lembrete, "notas": notas,
                       "origem": origem, "vezes_gatilho": vezes_gatilho}

        def salvar():
            if not (nome.value or "").strip():
                erro.value = "Digite um nome."
                self.page.update()
                return False
            hora = hora_valida(lembrete.value)
            if (lembrete.value or "").strip() and not hora:
                erro.value = "Hora do lembrete inválida (use, por exemplo, 08:00 ou 21h30)."
                self.page.update()
                return False
            if not t and self.dados.linhas_de_tarefas(nome.value) >= 2:
                # várias de uma vez: uma por linha, com o tipo, a dificuldade e os dias escolhidos
                dias_v = sorted(dias_sel) if tipo.value == "diaria" and modo.value == "semana" else None
                criadas, puladas = self.dados.adicionar_varias(nome.value, tipo.value, dif.value, dias_v)
                self.tipo = tipo.value
                msg = f"{criadas} tarefa{'s' if criadas != 1 else ''} criada{'s' if criadas != 1 else ''}"
                if puladas:
                    msg += f"; {puladas} pulada{'s' if puladas != 1 else ''} (já existia ou repetida)"
                self.aviso(msg + ".")
                return None
            nome.value = " ".join((nome.value or "").split())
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
            if tipo.value == "semanal":
                try:
                    n = int((vezes_semana.value or "").strip())
                    if not 1 <= n <= 99:
                        raise ValueError
                except ValueError:
                    erro.value = "Em “Vezes por semana”, use um número inteiro de 1 a 99."
                    self.page.update()
                    return False
                limite = limite_semanal({"vezes": n, "por": "semana"})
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
            itens = (subtarefas.value or "").splitlines()
            if t:
                self.dados.editar_tarefa(id_, nome.value, tipo.value, dif.value, dias, intervalo, limite, subtarefas=itens,
                                         lembrete=hora, evitar=False, notas=notas.value, quantidade=None)
            else:
                self.dados.adicionar_tarefa(nome.value.strip(), tipo.value, dif.value, dias, intervalo, limite,
                                            subtarefas=itens, lembrete=hora, notas=notas.value)
                self.tipo = tipo.value
            alvo = id_ if t else self.dados.d["tarefas"][-1]["id"]
            ok, msg = self.dados.definir_gatilho(alvo, origem.value or None, vezes_gatilho.value)
            if not ok:
                self.aviso(msg)
            elif origem.value:
                self.tipo = "diaria"  # complementar é sempre recorrente

        self.dialogo("Editar tarefa" if t else "Nova tarefa",
                     ft.Column([nome, tipo, dif, bloco_dias, bloco_semanal, origem, vezes_gatilho, lembrete, subtarefas, notas, erro],
                               tight=True, spacing=12, width=340), salvar)
