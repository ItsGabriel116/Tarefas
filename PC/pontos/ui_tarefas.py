"""TarefasMixin: métodos da interface separados por responsabilidade."""

import json
import math
import threading
import time
import tkinter as tk
from datetime import date, timedelta

import customtkinter as ctk
from ui_base import cor_destaque
import logging
import ui_avisos as avisos
from PIL import Image, ImageOps
from dados import (
    DIFICULDADES, fmt_data_br, fmt_num, fmt_quantidade, nome_contem, parse_data_br, pausada_em, quantidade_valida,
    texto_quantidade, ORDENS_TAREFAS, limite_da_tarefa, links_do_texto, resumo_dias, resumo_intervalo,
    resumo_limite,
    resumo_recorrencia, rodada_da_semana, subtarefa_feita, subtarefas_feitas, texto_progresso, texto_proxima, TIPOS,
)
from ui_base import (
    quadro_leve,
    CaixaMarcacao, CartaoSuave, chave_por_rotulo, desenhar_caixa, desenhar_etiqueta, desenhar_ponto, Dica,
    fundo_ativo, medir_tempo_ui, raio_ui, misturar_cor, plural_dias, rgb_de, TEXTO, TITULO,
)
from ui_dialogos import DialogoDias, DialogoTarefa, DialogoVezesSemana

# Paleta neutra da aba: o destaque (cor do tema) fica só para a ação principal e o item selecionado.
CARTAO = ("gray93", "gray24")  # fundo das linhas e do campo de nova tarefa
CARTAO_HOVER = ("gray88", "gray29")
NEUTRO = ("gray82", "gray25")  # menus e filtros secundários
NEUTRO_BOTAO = ("gray74", "gray32")
NEUTRO_HOVER = ("gray66", "gray38")
TEXTO_SUAVE = ("gray30", "gray70")  # texto secundário, com contraste legível nos dois modos
EFEITO_HOVER_NAS_LINHAS = True  # False: editar/remover sempre visíveis e sem mudar a cor da linha
LARGURA_ACOES = 92  # espaço reservado, na direita da linha, para detalhes/editar/remover (aparecem ao passar o mouse)
BORDA_ETIQUETA = ("gray60", "gray40")  # borda das etiquetas e da etiqueta de pontos
COR_ATRASO = "#e0a030"  # tarefas atrasadas: título do bloco, contorno do cartão e texto da etiqueta
LARGURA_PONTOS = 72  # largura fixa da etiqueta de pontos: assim ela forma uma coluna alinhada em todas as linhas
COR_CHAMA = ("#c2610c", "#f0883a")  # texto da sequência quando há dias seguidos (claro, escuro)
ANIMAR_MOEDA = True  # False: desliga a moedinha que voa até o contador de pontos
DENSIDADE = {  # medidas da linha da tarefa: normal e compacto (ligado em Configurações > Aparência)
    False: dict(topo=7, base_com_etiqueta=3, base=7, fonte=15, entre=2, etiqueta_base=7, etiqueta_fonte=11,
                etiqueta_altura=18, pontos_altura=26, pontos_fonte=14),
    True: dict(topo=4, base_com_etiqueta=2, base=4, fonte=13, entre=1, etiqueta_base=4, etiqueta_fonte=10,
               etiqueta_altura=15, pontos_altura=22, pontos_fonte=12),
}
# Espaçamento horizontal da linha da tarefa: caixa, bolinha e nome ficam à mesma distância uns dos outros, e as
# etiquetas de baixo começam alinhadas com o nome.
LADO_CAIXA, LADO_BOLINHA, ESPACO_ITENS, RECUO_LINHA = 24, 14, 8, 10
RECUO_ETIQUETAS = RECUO_LINHA + LADO_CAIXA + ESPACO_ITENS + LADO_BOLINHA + ESPACO_ITENS
ROTULOS_DIFICULDADE = {"facil": "Fácil", "media": "Média", "dificil": "Difícil"}
ROTULO_EVITAR = "A evitar"  # no menu de tipo da criação rápida: hábito a evitar (tira pontos)
COR_EVITAR = ("#b0313f", "#e0566a")


class TarefasMixin:
    def _montar_aba_tarefas(self, aba):
        # Ao reconstruir a interface (ex.: trocar o tema) a faixa antiga já foi destruída: esquece-a antes de os
        # contadores tentarem mostrá-la/escondê-la (dava "bad window path name").
        self.faixa_resgate = None
        aba.grid_columnconfigure(0, weight=1)
        aba.grid_rowconfigure(3, weight=1)

        barra = ctk.CTkFrame(aba, fg_color="transparent")
        barra.grid(row=0, column=0, sticky="ew", pady=(0, 8))
        self.ent_tarefa = ctk.CTkEntry(barra, placeholder_text="Nova tarefa...", border_width=0, fg_color=CARTAO)
        self.ent_tarefa.pack(side="left", fill="x", expand=True, padx=(0, 6))
        self.ent_tarefa.bind("<Return>", lambda e: self._add_tarefa())
        self.ent_tarefa.bind("<<Paste>>", self._colar_varias)  # colar uma lista: uma tarefa por linha
        menu_neutro = dict(fg_color=NEUTRO_BOTAO, button_color=NEUTRO_HOVER, button_hover_color=("gray58", "gray42"),
                           text_color=TEXTO)
        self.menu_tipo = ctk.CTkOptionMenu(barra, values=list(TIPOS.values()) + [ROTULO_EVITAR], width=100,
                                           command=self._tipo_nova_mudou, **menu_neutro)
        self.menu_tipo.pack(side="left", padx=3)
        self.menu_dif = ctk.CTkOptionMenu(barra, values=list(DIFICULDADES.values()), width=100, **menu_neutro)
        self.menu_dif.pack(side="left", padx=3)
        self.btn_dias = ctk.CTkButton(barra, text="Todos os dias", width=130, fg_color="transparent", border_width=1,
                                      text_color=TEXTO, command=self._escolher_dias_nova)
        self.btn_dias.pack(side="left", padx=3)
        self.btn_adicionar = ctk.CTkButton(barra, text="Adicionar", width=90, command=self._add_tarefa)
        self.btn_adicionar.pack(side="left", padx=(3, 0))
        # Como o campo de nome não tem rótulo, os menus explicam o que escolhem ao parar o mouse sobre eles.
        Dica(self.menu_tipo, "Tipo da tarefa: recorrente, semanal ou outra")
        Dica(self.menu_dif, "Dificuldade: define os pontos da tarefa")
        self._dica_dias = Dica(self.btn_dias, "Em que dias a tarefa recorrente aparece")

        self._ligar_atalhos_filtros()

        filtros = ctk.CTkFrame(aba, fg_color="transparent")
        filtros.grid(row=1, column=0, sticky="ew", pady=(0, 8))
        filtros.grid_columnconfigure(0, weight=1)
        self._filtro_estado = "Em aberto"
        self._filtro_tipo_tarefas = "Recorrentes"
        # Hierarquia: o tipo é o filtro principal (cor de destaque, largura toda, maior); o estado é secundário:
        # uma linha própria logo abaixo, alinhada à esquerda, menor e em tons neutros.
        self._filtro_tipo_valores = ("Recorrentes", "Semanais", "Outras")
        self.filtro_tipo_tarefas = ctk.CTkSegmentedButton(
            filtros, values=list(self._filtro_tipo_valores), command=self._mudar_filtro_tipo, height=32,
            font=ctk.CTkFont(family="Roboto", size=14, weight="bold"),
        )
        self.filtro_tipo_tarefas.grid(row=0, column=0, sticky="ew")
        self.filtro_tipo_tarefas.set(self._filtro_tipo_tarefas)
        self._filtro_estado_valores = ("Em aberto", "Concluídas", "Futuras")
        self.filtro_estado = ctk.CTkSegmentedButton(
            filtros, values=list(self._filtro_estado_valores), command=self._mudar_filtro_estado, height=24,
            font=ctk.CTkFont(family="Roboto", size=12), fg_color=NEUTRO, unselected_color=NEUTRO,
            unselected_hover_color=("gray76", "gray30"), selected_color=NEUTRO_HOVER,
            selected_hover_color=NEUTRO_HOVER, text_color=TEXTO,
        )
        self.filtro_estado.grid(row=1, column=0, sticky="w", pady=(6, 0))
        self.filtro_estado.set(self._filtro_estado)
        # À direita do estado: busca por nome e ordem da lista (preferência deste aparelho).
        ferramentas = ctk.CTkFrame(filtros, fg_color="transparent")
        ferramentas.grid(row=1, column=0, sticky="e", pady=(6, 0))
        self._busca_tarefas = ""
        self.ent_busca = ctk.CTkEntry(ferramentas, placeholder_text="Buscar…", width=150, height=24, border_width=0,
                                      fg_color=CARTAO)
        self.ent_busca.pack(side="left", padx=(0, 6))
        self.ent_busca.bind("<KeyRelease>", lambda e: self._busca_mudou())
        self.ent_busca.bind("<Escape>", lambda e: self._limpar_busca())
        self.menu_ordem_tarefas = ctk.CTkOptionMenu(
            ferramentas, values=list(ORDENS_TAREFAS.values()), width=190, height=24, command=self._ordem_tarefas_mudou,
            fg_color=NEUTRO_BOTAO, button_color=NEUTRO_HOVER, button_hover_color=("gray58", "gray42"), text_color=TEXTO,
        )
        self.menu_ordem_tarefas.set(ORDENS_TAREFAS.get(self.dados.d["config"].get("ordenacao_tarefas"), "Nome"))
        self.menu_ordem_tarefas.pack(side="left")
        Dica(self.ent_busca, "Filtra a lista pelo nome (Ctrl+F; Esc limpa)")
        Dica(self.menu_ordem_tarefas, "Ordem das tarefas na lista")
        self.btn_mais_tarefas = ctk.CTkButton(
            ferramentas, text="Mais ▾", width=64, height=24, fg_color=NEUTRO_BOTAO, hover_color=NEUTRO_HOVER,
            text_color=TEXTO, command=self._menu_mais_tarefas)
        self.btn_mais_tarefas.pack(side="left", padx=(6, 0))
        Dica(self.btn_mais_tarefas, "Modelos de rotina e lixeira")
        self._atualizar_contadores_filtros()

        # Faixa fixa acima da lista: aparece só quando há tarefas marcadas aguardando resgate, com o ganho total.
        self.faixa_resgate = ctk.CTkFrame(aba, corner_radius=raio_ui(10), fg_color=("gray88", "gray22"))
        self.faixa_resgate.grid(row=2, column=0, sticky="ew", pady=(0, 6))
        self.lbl_resgate_info = ctk.CTkLabel(
            self.faixa_resgate, text="", anchor="w", font=ctk.CTkFont(family="Roboto", size=13, weight="bold"),
            image=self.moeda(16), compound="right",
        )
        self.lbl_resgate_info.pack(side="left", padx=(14, 0), pady=8)
        # Para quem marca várias durante o dia e resgata tudo no fim.
        self.btn_resgatar_todas = ctk.CTkButton(self.faixa_resgate, text="Resgatar todas", width=140,
                                                command=self._resgatar_todas)
        self.btn_resgatar_todas.pack(side="right", padx=10, pady=6)
        self.faixa_resgate.grid_remove()

        self.lista_tarefas = ctk.CTkScrollableFrame(aba)
        self.lista_tarefas.grid(row=3, column=0, sticky="nsew")
        # Linhas já desenhadas (id da tarefa -> (assinatura do que a linha mostra, widget)): marcar uma tarefa
        # só refaz a linha que mudou, em vez de apagar e recriar a lista inteira.
        self._linhas_tarefas = {}       # as que estão na tela agora
        self._linhas_guardadas = {}     # as de outros filtros, prontas (escondidas) para a troca ser imediata
        self._cabecalhos_guardados = {}  # títulos/avisos da lista, reaproveitados enquanto não mudam
        self._job_lotes = self._job_aquecer = None
        # Compatibilidade com a rotina de atualização existente: todas as referências apontam
        # para a lista única, e a atualização é consolidada em uma única renderização.
        self.lista_tarefas.grid_columnconfigure(0, weight=1)
        rodape = ctk.CTkFrame(aba, fg_color="transparent")
        rodape.grid(row=4, column=0, sticky="ew", pady=(6, 0))
        self.btn_limpar_concluidas = ctk.CTkButton(
            rodape, text="Limpar concluídas", width=140, fg_color="transparent", border_width=1,
            text_color=TEXTO, command=self._limpar_concluidas)
        self._mostrar_limpar_concluidas()
        # Aviso de "tarefa removida" com o botão Desfazer (some sozinho depois de alguns segundos).
        self.faixa_desfazer = ctk.CTkFrame(rodape, corner_radius=raio_ui(8), fg_color=("gray85", "gray25"))
        self.lbl_desfazer = ctk.CTkLabel(self.faixa_desfazer, text="", anchor="w")
        self.lbl_desfazer.pack(side="left", padx=(10, 8), pady=3)
        ctk.CTkButton(self.faixa_desfazer, text="Desfazer", width=80, height=24,
                      command=self._desfazer_remocao).pack(side="left", padx=(0, 6), pady=3)
        self._job_desfazer = None

    def _compacto(self):
        """Modo compacto (preferência deste aparelho, guardada junto da configuração local)."""
        return bool(getattr(self, "_wifi_cfg", {}).get("compacto"))

    def _dens(self):
        return DENSIDADE[self._compacto()]

    @staticmethod
    def _misturar(cor_hex, alvo, fracao):
        return misturar_cor(cor_hex, alvo, fracao)

    @staticmethod
    def _valor_filtro_com_contagem(valor):
        # Os botões exibem contagens, mas a lógica interna usa rótulos estáveis.
        return valor.split(" (", 1)[0]

    ATALHOS = (
        ("Ctrl+N", "Nova tarefa (vai para o campo de digitar)"),
        ("Ctrl+F", "Buscar tarefas"),
        ("Ctrl+1 / 2 / 3", "Recorrentes / Semanais / Outras"),
        ("Alt+1 / 2 / 3", "Em aberto / Concluídas / Futuras"),
        ("Ctrl+Tab", "Próxima aba (Ctrl+Shift+Tab: a anterior)"),
        ("Ctrl+Z", "Desfazer a remoção de uma tarefa (enquanto o aviso aparece)"),
        ("F5", "Chamar o celular para sincronizar agora"),
        ("F1", "Esta lista de atalhos"),
    )

    def _ligar_atalhos_filtros(self):
        """Atalhos de teclado (a lista completa fica em ATALHOS e aparece com F1)."""
        for i in range(3):
            self.bind_all(f"<Control-Key-{i + 1}>", lambda e, i=i: self._atalho_filtro("tipo", i))
            self.bind_all(f"<Alt-Key-{i + 1}>", lambda e, i=i: self._atalho_filtro("estado", i))
        self.bind_all("<Control-n>", lambda e: self._atalho_nova_tarefa())
        self.bind_all("<Control-f>", lambda e: self._atalho_busca())
        self.bind_all("<Control-Tab>", lambda e: self._atalho_trocar_aba(1))
        for tecla in ("<Control-Shift-Tab>", "<Control-ISO_Left_Tab>"):  # ISO_Left_Tab: o nome no Linux
            try:
                self.bind_all(tecla, lambda e: self._atalho_trocar_aba(-1))
            except Exception:
                logging.debug("Tecla %s não existe neste sistema", tecla)
        self.bind_all("<Control-z>", lambda e: self._atalho_desfazer())
        self.bind_all("<F5>", lambda e: self._atalho_sincronizar())
        self.bind_all("<F1>", lambda e: self._atalho_ajuda())

    def _atalho_trocar_aba(self, passo):
        nomes = [n for n in self.dados.d["config"]["ordem_abas"] if n in self._abas_visiveis]
        if not nomes:
            return "break"
        atual = self.abas.get()
        i = nomes.index(atual) if atual in nomes else -passo
        self._selecionar_aba_navegacao(nomes[(i + passo) % len(nomes)])
        return "break"

    def _atalho_desfazer(self):
        foco = self.focus_get()
        if isinstance(foco, (tk.Entry, tk.Text)):  # num campo de texto, Ctrl+Z é do campo
            return None
        if self.dados.pode_desfazer():
            self._desfazer_acao()
            return "break"
        if self._job_desfazer is not None:
            self._desfazer_remocao()
            return "break"
        return None

    def _desfazer_acao(self):
        """Ctrl+Z (ou "Mais ▾" > Desfazer): volta a última ação (marcar, resgatar, criar, editar, remover…)."""
        ok, msg = self.dados.desfazer_acao()
        if self._job_desfazer is not None:
            self.after_cancel(self._job_desfazer)
            self._esconder_desfazer()
        self.atualizar()
        if ok:
            self._avisar(msg)
        else:
            avisos.aviso(TITULO, msg)
        return ok

    def _atalho_sincronizar(self):
        servidor = getattr(self, "_wifi_server", None)
        if servidor is None:
            if self._ui_construida:
                self._avisar("A sincronização por Wi-Fi não está ligada.")
            return "break"
        threading.Thread(target=servidor.acordar_celulares, daemon=True, name="acordar-celulares").start()
        if self._ui_construida:
            self._avisar("Chamando o celular para sincronizar…")
        return "break"

    def _atalho_ajuda(self):
        janela = getattr(self, "_janela_atalhos", None)
        if janela is not None and janela.winfo_exists():
            janela.lift()
            return "break"
        janela = ctk.CTkToplevel(self)
        janela.title("Atalhos de teclado")
        janela.resizable(False, False)
        janela.transient(self)
        quadro = ctk.CTkFrame(janela, fg_color="transparent")
        quadro.pack(padx=18, pady=14)
        mono = ctk.CTkFont(family="Roboto Mono", size=13, weight="bold")
        for linha, (tecla, texto) in enumerate(self.ATALHOS):
            ctk.CTkLabel(quadro, text=tecla, font=mono, anchor="w").grid(row=linha, column=0, sticky="w", padx=(0, 16), pady=2)
            ctk.CTkLabel(quadro, text=texto, anchor="w").grid(row=linha, column=1, sticky="w", pady=2)
        ctk.CTkButton(janela, text="Fechar", width=90, command=janela.destroy).pack(pady=(0, 12))
        janela.bind("<Escape>", lambda e: janela.destroy())
        self._janela_atalhos = janela
        return "break"

    def _atalho_filtro(self, nivel, indice):
        if self.abas.get() != "Tarefas":
            self._selecionar_aba_navegacao("Tarefas")
        if nivel == "tipo":
            valor = self._filtro_tipo_valores[indice]
            self._mudar_filtro_tipo(valor)
            widget = self.filtro_tipo_tarefas
        else:
            valor = self._filtro_estado_valores[indice]
            self._mudar_filtro_estado(valor)
            widget = self.filtro_estado
        try:  # destaca o botão escolhido (o texto exibido tem a contagem)
            botoes = getattr(widget, "_buttons_dict", {})
            texto = botoes[valor].cget("text") if valor in botoes else valor
            widget.set(valor if valor in botoes else texto)
        except Exception:
            logging.debug("Ignorado em _atalho_filtro (ui_tarefas.py)", exc_info=True)
        return "break"

    def _atalho_busca(self):
        if self.abas.get() != "Tarefas":
            self._selecionar_aba_navegacao("Tarefas")
        self.ent_busca.focus_set()
        return "break"

    def _atalho_nova_tarefa(self):
        if self.abas.get() != "Tarefas":
            self._selecionar_aba_navegacao("Tarefas")
        self.ent_tarefa.focus_set()
        return "break"

    def _mudar_filtro_estado(self, valor):
        self._filtro_estado = self._valor_filtro_com_contagem(valor)
        self._render_tarefas(self.lista_tarefas, self._filtro_tipo_tarefas)

    def _mudar_filtro_tipo(self, valor):
        self._filtro_tipo_tarefas = self._valor_filtro_com_contagem(valor)
        self._render_tarefas(self.lista_tarefas, self._filtro_tipo_tarefas)

    def _visivel_hoje(self, tarefa):
        """tarefa_visivel_hoje com resultado guardado durante um redesenho (cada tarefa era consultada 2 a 3 vezes)."""
        guardado = getattr(self, "_visivel_hoje_cache", None)
        if guardado is None:
            return self.dados.tarefa_visivel_hoje(tarefa)
        resultado = guardado.get(tarefa["id"])
        if resultado is None:
            resultado = guardado[tarefa["id"]] = self.dados.tarefa_visivel_hoje(tarefa)
        return resultado

    def _atualizar_contadores_filtros(self):
        self._mostrar_limpar_concluidas()
        """Atualiza as quantidades dos dois níveis de filtros sem alterar a seleção."""
        self._atualizar_botao_resgatar_todas()
        tarefas = [
            t for t in self.dados.d["tarefas"]
            if not t.get("arquivada")
        ]
        por_estado = {"Em aberto": 0, "Concluídas": 0, "Futuras": 0}
        por_tipo = {"Recorrentes": 0, "Semanais": 0, "Outras": 0}
        total_tipo = {"Recorrentes": 0, "Semanais": 0, "Outras": 0}
        mapa_tipo = {"diaria": "Recorrentes", "semanal": "Semanais", "outra": "Outras"}

        for tarefa in tarefas:
            concluida = bool(tarefa.get("concluida"))
            futura = (
                (tarefa.get("tipo") == "diaria" or pausada_em(tarefa))
                and not concluida
                and not self._visivel_hoje(tarefa)
            )
            if concluida:
                estado = "Concluídas"
            elif futura:
                estado = "Futuras"
            else:
                estado = "Em aberto"
            tipo = mapa_tipo.get(tarefa.get("tipo"))
            if tipo == self._filtro_tipo_tarefas:  # os números do estado valem só para a aba de tipo selecionada
                por_estado[estado] += 1
            if tipo:
                total_tipo[tipo] += 1
                # Os contadores de categoria acompanham o estado selecionado.
                if self._filtro_estado == "Concluídas":
                    incluir = concluida
                elif self._filtro_estado == "Futuras":
                    incluir = futura
                else:
                    incluir = estado == "Em aberto"
                if incluir:
                    por_tipo[tipo] += 1

        valores_estado = [f"{nome} ({por_estado[nome]})" for nome in self._filtro_estado_valores]
        # "Recorrentes (0 de 2)": quantas estão no estado escolhido, de quantas existem (só um número se forem iguais)
        valores_tipo = [
            f"{nome} ({por_tipo[nome]})" if por_tipo[nome] == total_tipo[nome]
            else f"{nome} ({por_tipo[nome]} de {total_tipo[nome]})"
            for nome in self._filtro_tipo_valores
        ]

        # Os valores internos dos filtros permanecem estáveis (sem as contagens). Quando
        # possível, atualizamos só o texto dos botões existentes, sem recriar os seis botões.
        atualizou_estado = self._atualizar_rotulos_segmentados(
            self.filtro_estado, self._filtro_estado_valores, valores_estado
        )
        atualizou_tipo = self._atualizar_rotulos_segmentados(
            self.filtro_tipo_tarefas, self._filtro_tipo_valores, valores_tipo
        )
        # Compatibilidade defensiva com versões de CustomTkinter cuja estrutura interna seja diferente.
        if not atualizou_estado:
            selecionado = self._filtro_estado
            self.filtro_estado.configure(values=valores_estado)
            self.filtro_estado.set(next((v for v in valores_estado if self._valor_filtro_com_contagem(v) == selecionado), valores_estado[0]))
        if not atualizou_tipo:
            selecionado = self._filtro_tipo_tarefas
            self.filtro_tipo_tarefas.configure(values=valores_tipo)
            self.filtro_tipo_tarefas.set(next((v for v in valores_tipo if self._valor_filtro_com_contagem(v) == selecionado), valores_tipo[0]))

    @staticmethod
    def _atualizar_rotulos_segmentados(widget, valores_base, rotulos):
        """Atualiza captions mantendo os valores/controles originais do segmented button."""
        botoes = getattr(widget, "_buttons_dict", None)
        if not isinstance(botoes, dict) or not all(valor in botoes for valor in valores_base):
            return False
        try:
            for valor, rotulo in zip(valores_base, rotulos):
                botoes[valor].configure(text=rotulo)
        except Exception:
            return False
        return True

    def _tipo_nova_mudou(self, rotulo):
        diaria = rotulo == TIPOS["diaria"]
        semanal = rotulo == TIPOS["semanal"]
        # a repetição escolhida vale para um tipo só: ao trocar de tipo, volta ao padrão dele
        self._dias_nova = []
        self._intervalo_nova = None
        self._limite_nova = None
        self.btn_dias.configure(text="1x por semana" if semanal else "Todos os dias")
        self._dica_dias.texto = ("Quantas vezes por semana a tarefa pode ser feita" if semanal
                                 else "Em que dias a tarefa recorrente aparece")
        # O botão de repetição vale para recorrentes (dias) e semanais (vezes por semana); em "Outra" ele some.
        if diaria or semanal:
            if not self.btn_dias.winfo_ismapped():
                self.btn_dias.pack(side="left", padx=3, before=self.btn_adicionar)
        else:
            self.btn_dias.pack_forget()

    def _escolher_dias_nova(self):
        if self.menu_tipo.get() == TIPOS["semanal"]:
            dialogo = DialogoVezesSemana(self, self._limite_nova)
            self.wait_window(dialogo)
            if dialogo.confirmado:
                self._limite_nova = dialogo.resultado
                self.btn_dias.configure(text=resumo_limite(self._limite_nova) if self._limite_nova else "1x por semana")
            return
        dialogo = DialogoDias(self, self._dias_nova, self._intervalo_nova, self._limite_nova)
        self.wait_window(dialogo)
        if dialogo.confirmado:
            self._dias_nova = dialogo.resultado["dias"]
            self._intervalo_nova = dialogo.resultado["intervalo"]
            self._limite_nova = dialogo.resultado["limite"]
            if self._limite_nova:
                texto = resumo_limite(self._limite_nova)
            elif self._intervalo_nova:
                texto = resumo_intervalo(self._intervalo_nova)
            else:
                texto = resumo_dias(self._dias_nova)
            self.btn_dias.configure(text=texto)

    def _add_tarefa(self):
        nome = self.ent_tarefa.get().strip()
        if not nome:
            return
        dif = chave_por_rotulo(DIFICULDADES, self.menu_dif.get())
        if self.menu_tipo.get() == ROTULO_EVITAR:
            self.dados.adicionar_tarefa(nome, "outra", dif, evitar=True)
            self.ent_tarefa.delete(0, "end")
            self.atualizar_tarefas()
            self._avisar("Hábito a evitar criado (em Outras): marque cada vez que acontecer; tira os pontos.")
            return
        tipo = chave_por_rotulo(TIPOS, self.menu_tipo.get())
        self.dados.adicionar_tarefa(
            nome, tipo, dif, self._dias_nova if tipo == "diaria" else [],
            self._intervalo_nova if tipo == "diaria" else None,
            self._limite_nova if tipo in ("diaria", "semanal") else None,
        )
        self.ent_tarefa.delete(0, "end")
        self._dias_nova = []
        self._intervalo_nova = None
        self._limite_nova = None
        self.btn_dias.configure(text="1x por semana" if tipo == "semanal" else "Todos os dias")
        self.atualizar_tarefas()

    def _colar_varias(self, evento=None, texto=None):
        """Colar no "Nova tarefa..." um texto com várias linhas cria uma tarefa por linha (com o tipo e a
        dificuldade escolhidos), depois de confirmar. Uma linha só: cola normalmente."""
        if texto is None:
            try:
                texto = self.clipboard_get()
            except tk.TclError:
                return None
        n = self.dados.linhas_de_tarefas(texto)
        if n < 2:
            return None
        if self.menu_tipo.get() == ROTULO_EVITAR:
            tipo, rotulo_tipo = "outra", "Outras"
        else:
            tipo = chave_por_rotulo(TIPOS, self.menu_tipo.get())
            rotulo_tipo = self.menu_tipo.get()
        dif = chave_por_rotulo(DIFICULDADES, self.menu_dif.get())
        if not avisos.confirmar(TITULO, f"Criar {n} tarefas ({rotulo_tipo}, {self.menu_dif.get()}), uma por linha?\n"
                                        "Nomes que já existem são pulados."):
            return "break"
        criadas, puladas = self.dados.adicionar_varias(texto, tipo, dif, self._dias_nova if tipo == "diaria" else None)
        self.ent_tarefa.delete(0, "end")
        self.atualizar_tarefas()
        msg = f"{criadas} tarefa{'s' if criadas != 1 else ''} criada{'s' if criadas != 1 else ''}"
        if puladas:
            msg += f"; {puladas} pulada{'s' if puladas != 1 else ''} (já existia ou repetida)"
        self._avisar(msg + ".")
        return "break"

    def _tipo_tarefa(self, id_):
        tarefa = next((x for x in self.dados.d["tarefas"] if x["id"] == id_), None)
        return tarefa.get("tipo") if tarefa else None

    def _alternar(self, id_):
        tipo = self._tipo_tarefa(id_)
        antes = self.dados._achar("tarefas", id_) or {}
        estava_feita = bool(antes.get("concluida") or antes.get("resgate_pendente"))
        ok, msg = self.dados.alternar_tarefa(id_)
        depois = self.dados._achar("tarefas", id_) or {}
        if ok and not estava_feita and (depois.get("concluida") or depois.get("resgate_pendente")):
            self.som.tocar("marcar")
        if not ok:
            avisos.aviso(TITULO, msg)
            self._invalidar_linha_tarefa(id_)  # a caixa já foi marcada/desmarcada na tela, mas nada mudou nos dados
            if tipo:
                self.atualizar_tarefas()
        elif tipo:
            self.atualizar_tarefas()
        else:
            self.atualizar()
        if ok and msg:
            self._avisar(msg)

    def _menu_subtarefas(self, id_, evento=None):
        """Menu com uma caixa por subtarefa, aberto ao clicar em "Subtarefas N/M"."""
        t = self.dados._achar("tarefas", id_)
        if not t or not t.get("subtarefas"):
            return None
        menu = tk.Menu(self, tearoff=0)
        travada = bool(t.get("concluida") or t.get("resgate_pendente"))
        for s in t["subtarefas"]:
            var = tk.BooleanVar(master=menu, value=subtarefa_feita(self.dados.d, t, s))
            menu.add_checkbutton(label=s["nome"], variable=var, state="disabled" if travada else "normal",
                                 command=lambda sid=s["id"]: self._alternar_subtarefa(id_, sid))
        if travada:
            menu.add_separator()
            menu.add_command(label="Desmarque a tarefa para mexer nas subtarefas", state="disabled")
        if evento is not None:
            try:
                menu.tk_popup(evento.x_root, evento.y_root)
            finally:
                menu.grab_release()
        return menu

    def _alternar_subtarefa(self, id_, sub_id):
        tipo = self._tipo_tarefa(id_)
        ok, msg = self.dados.alternar_subtarefa(id_, sub_id)
        if not ok:
            avisos.aviso(TITULO, msg)
        self._invalidar_linha_tarefa(id_)
        if tipo:
            self.atualizar_tarefas()
        else:
            self.atualizar()
        if ok and msg:
            self._avisar(msg)

    def _resgatar_tarefa(self, id_):
        """Credita os pontos de uma tarefa que estava aguardando resgate."""
        tipo = self._tipo_tarefa(id_)
        origem = self._origem_linha(id_)
        ok, msg = self.dados.resgatar_tarefa(id_)
        if not ok:
            avisos.aviso(TITULO, msg)
            self._invalidar_linha_tarefa(id_)
        if tipo:
            self.atualizar_tarefas()
        else:
            self.atualizar()
        if ok and msg:
            self._avisar(msg)
        if ok:
            self.som.tocar("resgatar")
            self._voar_moeda(origem)

    def _resgatar_todas(self):
        """Credita de uma vez todas as tarefas que estão aguardando resgate."""
        origem = self._origem_widget(getattr(self, "btn_resgatar_todas", None))
        ok, msg = self.dados.resgatar_todas()
        if not ok:
            avisos.info(TITULO, msg)
        self.atualizar_tarefas()
        if ok and msg:
            self._avisar(msg)
        if ok:
            self.som.tocar("resgatar")
            self._voar_moeda(origem)

    def _tarefas_aguardando_resgate(self):
        return [t for t in self.dados.d["tarefas"] if t.get("resgate_pendente") and not t.get("arquivada")]

    def _atualizar_botao_resgatar_todas(self):
        """Mostra a faixa "N aguardando resgate · +pontos [Resgatar todas]" só quando há o que resgatar."""
        faixa = getattr(self, "faixa_resgate", None)
        if faixa is None:
            return
        pendentes = self._tarefas_aguardando_resgate()
        if not pendentes:
            faixa.grid_remove()
            return
        total = sum(self.dados.pontos_da_tarefa(t) for t in pendentes)
        self.lbl_resgate_info.configure(text=f"{len(pendentes)} aguardando resgate · +{total}")
        faixa.grid()

    def _registrar(self, id_):
        """Tarefa com limite: mais uma vez feita (até o limite do período)."""
        tipo = self._tipo_tarefa(id_)
        origem = self._origem_linha(id_)
        ok, msg = self.dados.registrar_tarefa(id_)
        if not ok:
            avisos.aviso(TITULO, msg)
        elif tipo:
            self.atualizar_tarefas()
        else:
            self.atualizar()
        if ok:
            self._voar_moeda(origem)

    def _desfazer_reativacao(self, id_):
        ok, msg = self.dados.desfazer_reativacao(id_)
        if not ok:
            avisos.aviso(TITULO, msg)
        self.atualizar_tarefas()

    def _reativar_tarefa(self, id_):
        ok, msg = self.dados.reativar_tarefa(id_)
        if not ok:
            avisos.aviso(TITULO, msg)
        self.atualizar_tarefas()

    def _desfazer_ultima(self, id_):
        tipo = self._tipo_tarefa(id_)
        ok, msg = self.dados.desfazer_ultima(id_)
        if not ok:
            avisos.aviso(TITULO, msg)
        elif tipo:
            self.atualizar_tarefas()
        else:
            self.atualizar()

    @staticmethod
    def _origem_widget(widget):
        """Centro do widget na tela (x, y) ou None. Medido antes de a lista ser redesenhada."""
        try:
            return (widget.winfo_rootx() + widget.winfo_width() // 2, widget.winfo_rooty() + widget.winfo_height() // 2)
        except Exception:
            return None

    def _origem_linha(self, id_):
        """Ponto da linha da tarefa onde ficam os pontos (perto da direita), de onde a moedinha sai."""
        registro = getattr(self, "_linhas_tarefas", {}).get(id_)
        if registro is None:
            return None
        try:
            bloco = registro[1]
            return (bloco.winfo_rootx() + max(20, bloco.winfo_width() - 110), bloco.winfo_rooty() + bloco.winfo_height() // 2)
        except Exception:
            return None

    def _voar_moeda(self, origem, duracao=0.45):
        """Animação curta: uma moeda sai de `origem` (x, y na tela) e voa até o contador de pontos, que pisca em
        dourado ao chegar. Nunca atrapalha o uso: qualquer falha é ignorada e janela escondida não anima."""
        if not ANIMAR_MOEDA or origem is None:
            return
        try:
            if not self._visivel_para_o_usuario() or getattr(self, "_moedas_voando", 0) >= 3:
                return
            alvo = self.lbl_pontos
            x0, y0 = origem[0] - self.winfo_rootx() - 11, origem[1] - self.winfo_rooty() - 11
            x1 = alvo.winfo_rootx() - self.winfo_rootx() + alvo.winfo_width() // 2 - 11
            y1 = alvo.winfo_rooty() - self.winfo_rooty() + alvo.winfo_height() // 2 - 11
            moeda = ctk.CTkLabel(self, text="", image=self.moeda(22), width=22, height=22, fg_color="transparent")
            moeda.place(x=x0, y=y0)
            moeda.lift()
        except Exception:
            return
        self._moedas_voando = getattr(self, "_moedas_voando", 0) + 1
        inicio = time.monotonic()

        def passo():
            try:
                p = min(1.0, (time.monotonic() - inicio) / duracao)
                suave = 1 - (1 - p) ** 3  # começa rápido e desacelera
                arco = -math.sin(math.pi * p) * 36  # sobe um pouco no meio do caminho
                moeda.place(x=round(x0 + (x1 - x0) * suave), y=round(y0 + (y1 - y0) * suave + arco))
                if p < 1.0:
                    self.after(16, passo)
                else:
                    terminar()
            except Exception:
                terminar()

        def terminar():
            self._moedas_voando = max(0, getattr(self, "_moedas_voando", 1) - 1)
            try:
                moeda.destroy()
                self._piscar_pontos()
            except Exception:
                logging.debug("Ignorado em terminar (ui_tarefas.py)", exc_info=True)

        passo()

    def _piscar_pontos(self):
        """Contador de pontos fica dourado por um instante (chegada da moeda)."""
        if getattr(self, "_cor_pontos_original", None) is None:
            self._cor_pontos_original = self.lbl_pontos.cget("text_color")
        self.lbl_pontos.configure(text_color=("#b8860b", "#ffd24a"))

        def voltar():
            try:
                self.lbl_pontos.configure(text_color=self._cor_pontos_original)
            except Exception:
                logging.debug("Ignorado em voltar (ui_tarefas.py)", exc_info=True)
            self._cor_pontos_original = None
        self.after(280, voltar)

    def _alternar_compacto(self):
        """Liga/desliga o modo compacto da lista de tarefas (preferência só deste aparelho)."""
        self._wifi_cfg["compacto"] = bool(self.var_compacto.get())
        from wifi_sync import salvar_configuracao
        salvar_configuracao(self._wifi_cfg_caminho, self._wifi_cfg)
        self.atualizar_tarefas()  # a densidade faz parte da assinatura das linhas: todas são redesenhadas

    def _avisar(self, texto, ms=5000):
        if self._aviso_job:
            self.after_cancel(self._aviso_job)
        self._garantir_aviso()
        self.lbl_aviso.configure(text=texto)
        if "+" in texto:  # aviso com pontos: mostra a moeda
            self.lbl_aviso.pack_configure(padx=(14, 4))
            self.lbl_aviso_moeda.pack(side="left", padx=(0, 14))
        else:
            self.lbl_aviso_moeda.pack_forget()
            self.lbl_aviso.pack_configure(padx=14)
        self.aviso.place(relx=1.0, x=-10, rely=0.5, anchor="e")
        self.aviso.lift()  # por cima da meta, mesmo que ela tenha sido montada depois
        self._aviso_job = self.after(ms, self._esconder_aviso)

    def _esconder_aviso(self):
        self._aviso_job = None
        if self.aviso is not None:
            self.aviso.place_forget()

    def _mostrar_limpar_concluidas(self):
        """O botão só aparece quando há o que limpar."""
        botao = getattr(self, "btn_limpar_concluidas", None)
        if botao is None or not botao.winfo_exists():
            return
        if any(t["concluida"] and not t.get("arquivada") for t in self.dados.d["tarefas"]):
            botao.pack(side="right")
        else:
            botao.pack_forget()

    def _limpar_concluidas(self):
        if not any(t["concluida"] and not t.get("arquivada") for t in self.dados.d["tarefas"]):
            avisos.info(TITULO, "Não há tarefas concluídas para limpar.")
            return
        if avisos.confirmar(
            TITULO,
            "Limpar as tarefas concluídas?\n\n"
            "• Outras: são removidas.\n"
            "• Recorrentes e semanais: saem da lista e voltam em 'Em aberto' no próximo reset.\n\n"
            "(Os pontos e o histórico são mantidos.)",
        ):
            self.dados.limpar_concluidas()
            self.atualizar_tarefas()

    def _editar_tarefa(self, id_):
        t = next((x for x in self.dados.d["tarefas"] if x["id"] == id_), None)
        if not t:
            return
        dialogo = DialogoTarefa(self, t)
        self.wait_window(dialogo)
        if dialogo.confirmado:
            self.dados.editar_tarefa(id_, **dialogo.resultado)
            self.atualizar_tarefas()

    TEMPO_DESFAZER_MS = 8000

    def _remover_tarefa(self, id_):
        """Remove na hora (sem pergunta) e oferece "Desfazer" por alguns segundos."""
        t = self.dados._achar("tarefas", id_)
        if not t:
            return
        self.dados.remover_tarefa(id_)
        self.atualizar_tarefas()
        self.lbl_desfazer.configure(text=f"“{t['nome']}” removida.")
        self.faixa_desfazer.pack(side="left")
        if self._job_desfazer is not None:
            self.after_cancel(self._job_desfazer)
        self._job_desfazer = self.after(self.TEMPO_DESFAZER_MS, self._esconder_desfazer)

    def _esconder_desfazer(self):
        self._job_desfazer = None
        self.faixa_desfazer.pack_forget()

    def _desfazer_remocao(self):
        if self._job_desfazer is not None:
            self.after_cancel(self._job_desfazer)
        self._esconder_desfazer()
        ok, msg = self.dados.restaurar_tarefa()
        if not ok:
            avisos.aviso(TITULO, msg)
        self.atualizar_tarefas()

    def _busca_mudou(self):
        texto = self.ent_busca.get().strip()
        if texto != self._busca_tarefas:
            self._busca_tarefas = texto
            self._render_tarefas(self.lista_tarefas, self._filtro_tipo_tarefas)

    def _limpar_busca(self):
        self.ent_busca.delete(0, "end")
        self._busca_mudou()

    def _ordem_tarefas_mudou(self, rotulo):
        self.dados.definir_ordenacao_tarefas(chave_por_rotulo(ORDENS_TAREFAS, rotulo))
        self._render_tarefas(self.lista_tarefas, self._filtro_tipo_tarefas)

    def _render_sequencia(self):
        info = self.dados.info_sequencia()
        if not info["ativa"]:
            if self._seq_visivel:
                self.frm_seq.pack_forget()
                self._seq_visivel = False
            return
        if not self._seq_visivel:
            self._garantir_sequencia()
            self.frm_seq.pack(side="left", padx=(0, 14), pady=6)
            self._seq_visivel = True
        # Com dias seguidos, a sequência ganha a chama e a cor de destaque; zerada, fica discreta como antes.
        if info["dias"] > 0:
            self.lbl_seq.configure(text=f" Sequência: {plural_dias(info['dias'])}", image=self.chama(18),
                                   compound="left", text_color=COR_CHAMA)
        else:
            self.lbl_seq.configure(text=f"Sequência: {plural_dias(info['dias'])}", image=None, text_color=TEXTO)
        com_moeda = False
        progresso = None  # fração das recorrentes de hoje já feitas (None: sem barra)
        if not info["tem_diarias"]:
            texto = "Nenhuma recorrente para hoje" if info["ha_diarias"] else "Cadastre recorrentes para usar a sequência"
        elif info["hoje_ok"]:
            texto = "Hoje: sequência garantida"
            progresso = 1.0
        else:
            total, faltam = info["total"], info["faltam"]
            texto = f"Hoje: {total - faltam} de {total} recorrentes · bônus +{info['proximo_bonus']}"
            progresso = (total - faltam) / total if total else 0.0
            com_moeda = True
        self.lbl_seq_info.configure(text=texto)
        if com_moeda:
            self.lbl_seq_moeda.pack(side="left", padx=(3, 0))
        else:
            self.lbl_seq_moeda.pack_forget()
        if progresso is None:
            self.barra_seq.pack_forget()
        else:
            self.barra_seq.set(progresso)
            self.barra_seq.pack(anchor="w", pady=(4, 0))

    def _miniatura_meta(self, rel):
        """Miniatura compacta da foto da recompensa escolhida como meta."""
        if not rel:
            return None
        cache = getattr(self, "_cache_meta_mini", None)
        if cache is None:
            cache = self._cache_meta_mini = {}
        if rel not in cache:
            try:
                with Image.open(self.dados.caminho_imagem(rel)) as im:
                    im = ImageOps.fit(im.convert("RGBA"), (80, 104), method=Image.Resampling.LANCZOS)
                cache[rel] = ctk.CTkImage(light_image=im, dark_image=im, size=(40, 52))
            except Exception:
                logging.exception("Não foi possível carregar a miniatura da recompensa-meta: %s", rel)
                cache[rel] = None
        return cache[rel]

    def _render_meta(self):
        meta = self.dados.meta()
        if meta is None:
            if self.meta_box is not None:
                self.meta_box.place_forget()
            return
        self._garantir_meta()
        nome = meta["nome"] if len(meta["nome"]) <= 28 else meta["nome"][:27] + "…"
        self.lbl_meta_nome.configure(text=f"Meta: {nome}")

        miniatura = self._miniatura_meta(meta.get("imagem"))
        if miniatura is not self._meta_imagem_atual:
            self.lbl_meta_imagem.configure(image=miniatura, text="")
            self._meta_imagem_atual = miniatura
        if miniatura:
            self.lbl_meta_imagem.configure(width=40, height=52)
            self.lbl_meta_imagem.pack_configure(padx=(0, 8))
        else:
            self.lbl_meta_imagem.configure(image=None, text="", width=1, height=1)
            self.lbl_meta_imagem.pack_configure(padx=0)

        self.barra_meta.set(max(0.0, min(1.0, self.dados.pontos / meta["custo"])))
        pronto = self.dados.pontos >= meta["custo"]
        self.lbl_meta_txt.configure(text="Pronta para resgatar!" if pronto else f"{self.dados.pontos}/{meta['custo']}")
        falta_texto = "" if pronto else self._texto_falta_meta(meta["custo"] - self.dados.pontos)
        if falta_texto:
            self.lbl_meta_falta.configure(text=falta_texto)
            if not self._meta_falta_visivel:
                self.lbl_meta_falta.pack(fill="x", pady=(1, 0))
                self._meta_falta_visivel = True
        elif self._meta_falta_visivel:
            self.lbl_meta_falta.pack_forget()
            self._meta_falta_visivel = False
        self.meta_box.place(relx=1.0, x=-10, rely=0.5, anchor="e")

    def _ritmo_por_dia(self):
        """Média de pontos ganhos por dia nos últimos 28 dias (0 se ainda não há histórico)."""
        try:
            return sum(p for _, p in self.dados.serie_dias(28)) / 28
        except Exception:
            return 0.0

    def _texto_falta_meta(self, faltam):
        """'faltam 612 · ~9 semanas': pontos que faltam e, se houver ritmo nos últimos 28 dias, uma estimativa."""
        if faltam <= 0:
            return ""
        texto = f"faltam {faltam}"
        ritmo = self._ritmo_por_dia()
        if ritmo <= 0:
            return texto
        dias = max(1, math.ceil(faltam / ritmo))
        if dias <= 14:
            prazo = f"~{dias} dia{'s' if dias != 1 else ''}"
        elif dias < 60:
            semanas = round(dias / 7)
            prazo = f"~{semanas} semanas"
        else:
            meses = round(dias / 30)
            prazo = f"~{meses} mes{'es' if meses != 1 else ''}"
        return f"{texto} · {prazo} no ritmo atual"

    def _invalidar_linha_tarefa(self, id_):
        registro = getattr(self, "_linhas_tarefas", {}).pop(id_, None)
        guardado = getattr(self, "_linhas_guardadas", {}).pop(id_, None)
        registro = registro if registro is not None else guardado
        if registro is not None:
            try:
                registro[1].destroy()
            except Exception:
                logging.debug("Ignorado em _invalidar_linha_tarefa (ui_tarefas.py)", exc_info=True)

    def _assinatura_tarefa(self, t, variante):
        """Tudo o que a linha da tarefa mostra. Se isto não mudou, a linha já desenhada continua valendo."""
        recorrente = t["tipo"] == "diaria" or limite_da_tarefa(t) is not None
        return (
            variante, self._compacto(), t["nome"], t["tipo"], t.get("dificuldade"), bool(t.get("concluida")), bool(t.get("resgate_pendente")),
            t.get("contagem", 0),
            self.dados.pontos_da_tarefa(t), limite_da_tarefa(t) is not None,
            resumo_recorrencia(t) if recorrente else None,
            texto_proxima(t) if recorrente else None,
            texto_progresso(t) if recorrente else None,
            rodada_da_semana(self.dados.d, t), self.dados.pode_desfazer_reativacao(t["id"]),
            subtarefas_feitas(self.dados.d, t),
            bool(t.get("evitar")), t.get("deslizes_hoje", 0), t.get("lembrete"), t.get("notas"), self._ordem_manual(),
            bool(t.get("fixada")), t.get("pausada_ate") if pausada_em(t) else None, t.get("feita_as"), t.get("marcada_as"),
            json.dumps(t.get("quantidade"), sort_keys=True), t.get("progresso"), t.get("evento_progresso"),
        )

    def _ordem_manual(self):
        """"Minha ordem": as linhas ganham a alça de arrastar."""
        return self.dados.d["config"].get("ordenacao_tarefas") == "manual"

    @medir_tempo_ui
    def _render_tarefas(self, frame, tipo):
        self._visivel_hoje_cache = {}  # vale só durante este redesenho
        try:
            self._render_tarefas_interno(frame, tipo)
        finally:
            self._visivel_hoje_cache = None

    def _render_tarefas_interno(self, frame, tipo):
        self._atualizar_contadores_filtros()
        tipo = self._valor_filtro_com_contagem(tipo)
        tipo_chave = {"Recorrentes": "diaria", "Semanais": "semanal", "Outras": "outra"}.get(tipo, tipo)
        busca = getattr(self, "_busca_tarefas", "")
        tarefas = [t for t in self.dados.d["tarefas"] if t["tipo"] == tipo_chave and not t.get("arquivada")
                   and nome_contem(t["nome"], busca)]
        # fora de hoje: recorrentes de outros dias e tarefas pausadas (de qualquer categoria)
        outros_dias = [t for t in tarefas if not self._visivel_hoje(t) and not t["concluida"]]
        tarefas = [t for t in tarefas if self._visivel_hoje(t) or (t["concluida"] and tipo_chave != "diaria")]
        abertas = self.dados.tarefas_em_ordem(t for t in tarefas if not t["concluida"])
        concluidas = self.dados.tarefas_em_ordem(t for t in tarefas if t["concluida"])
        outros_dias = self.dados.tarefas_em_ordem(outros_dias)
        estado = getattr(self, "_filtro_estado", "Em aberto")
        atrasadas = []
        if estado == "Em aberto":
            # Atrasadas (tarefas por intervalo que já passaram do dia) sobem para um bloco próprio, no topo.
            # A ordem alfabética vale dentro de cada bloco.
            atrasadas = [t for t in abertas if self._esta_atrasada(t)]
            abertas = [t for t in abertas if not self._esta_atrasada(t)]
        if estado == "Em aberto":
            titulo, lista, vazio, variante = f"Em aberto ({len(abertas)})", abertas, "Nada em aberto.", "normal"
        elif estado == "Concluídas":
            titulo, lista, vazio, variante = f"Concluídas ({len(concluidas)})", concluidas, "Nada concluído ainda.", "normal"
        else:
            titulo, lista, vazio, variante = (
                f"Em outros dias ({len(outros_dias)})", outros_dias, "Nenhuma tarefa futura nesta categoria.", "futura"
            )

        if busca:
            vazio = f"Nenhuma tarefa com “{busca}” aqui."
        # ---- Desenho. Três economias (medidas: criar uma linha custa ~20 ms; reposicionar todas, ~90 ms):
        #  1) linhas de outros filtros ficam guardadas (escondidas) em vez de destruídas: trocar de categoria ou de
        #     estado só mostra as que já existem;
        #  2) só entra/sai do empacotamento quem mudou: as demais não são tocadas;
        #  3) linhas novas são criadas em lotes (LOTE_LINHAS por vez), para a tela aparecer logo.
        for job in ("_job_lotes", "_job_aquecer"):
            if getattr(self, job, None) is not None:
                try:
                    self.after_cancel(getattr(self, job))
                except Exception:
                    logging.debug("Ignorado em _render_tarefas_interno (ui_tarefas.py)", exc_info=True)
                setattr(self, job, None)
        todas = atrasadas + lista
        self._ordem_tarefas_visiveis = [t["id"] for t in todas] if variante != "futura" else []
        desejadas = {t["id"]: self._assinatura_tarefa(t, variante) for t in todas}
        guardadas = self._linhas_guardadas
        guardadas.update(self._linhas_tarefas)
        existentes = {t["id"] for t in self.dados.d["tarefas"] if not t.get("arquivada")}
        for id_ in [i for i in guardadas if i not in existentes]:  # tarefa removida ou arquivada: a linha some
            guardadas.pop(id_)[1].destroy()

        plano = []  # de cima para baixo: (widget, opções do pack)
        cabecalhos_usados = {}

        def cabecalho(chave, criar, **opcoes):
            widget = self._cabecalhos_guardados.get(chave)
            if widget is None:
                widget = criar()
            cabecalhos_usados[chave] = widget
            plano.append((widget, opcoes))

        def avisar_vazio(texto):
            # Estado vazio amigável: frase de destaque e uma linha de apoio, centralizadas.
            if variante == "futura" or busca:
                principal, apoio = texto, ""
            elif estado == "Concluídas":
                principal, apoio = "Nada concluído ainda", "Marque uma tarefa e resgate os pontos para ela aparecer aqui."
            elif not any(t["tipo"] == tipo_chave and not t.get("arquivada") for t in self.dados.d["tarefas"]):
                principal, apoio = "Nenhuma tarefa aqui ainda", "Use o campo acima para adicionar a primeira."
            else:
                principal, apoio = "Tudo em dia!", "Não há nada em aberto nesta aba."

            def criar():
                caixa = ctk.CTkFrame(frame, fg_color="transparent")
                ctk.CTkLabel(caixa, text=principal, text_color=TEXTO,
                             font=ctk.CTkFont(family="Roboto", size=17, weight="bold")).pack()
                if apoio:
                    ctk.CTkLabel(caixa, text=apoio, text_color=TEXTO_SUAVE,
                                 font=ctk.CTkFont(family="Roboto", size=13)).pack(pady=(2, 0))
                return caixa
            cabecalho(("vazio", principal, apoio), criar, fill="x", pady=(28, 8))

        def titulo_bloco(texto, cor, topo):
            cabecalho(("titulo", texto, str(cor)), lambda: ctk.CTkLabel(
                frame, text=texto, anchor="w", text_color=cor,
                font=ctk.CTkFont(family="Roboto", size=12, weight="bold")), fill="x", padx=4, pady=(topo, 4))

        orcamento = [self.LOTE_LINHAS if self._linhas_em_lotes else 10 ** 9]
        faltam = [0]

        def desenhar(grupo):
            entre = self._dens()["entre"]
            for t in grupo:
                registro = guardadas.get(t["id"])
                if registro is not None and registro[0] != desejadas[t["id"]]:
                    guardadas.pop(t["id"])[1].destroy()  # a tarefa mudou: a linha é refeita
                    registro = None
                if registro is None:
                    if orcamento[0] <= 0:
                        faltam[0] += 1  # fica para o próximo lote
                        continue
                    orcamento[0] -= 1
                    bloco = (self._criar_linha_futura if variante == "futura" else self._criar_linha_tarefa)(frame, t)
                    registro = guardadas[t["id"]] = (desejadas[t["id"]], bloco)
                plano.append((registro[1], dict(fill="x", pady=entre)))

        if variante == "futura":
            # Só aqui o título explica algo; nos demais filtros ele repetia o botão selecionado acima.
            if not lista:  # como antes: sem título, só o aviso
                avisar_vazio(vazio)
            else:
                titulo_bloco(titulo, TEXTO_SUAVE, 14)
        else:
            if atrasadas:
                titulo_bloco(f"Atrasadas ({len(atrasadas)})", COR_ATRASO, 4)
                desenhar(atrasadas)
                if lista:
                    titulo_bloco(f"Em dia ({len(lista)})", TEXTO_SUAVE, 12)
            elif not lista:
                avisar_vazio(vazio)
        desenhar(lista)
        if estado == "Em aberto" and not faltam[0]:
            self._extras_lista_em_aberto(frame, todas, outros_dias, cabecalho)

        for chave, widget in list(self._cabecalhos_guardados.items()):
            if chave not in cabecalhos_usados:
                widget.destroy()
        self._cabecalhos_guardados = cabecalhos_usados
        self._empacotar_plano(frame, plano)
        visiveis = {w for w, _ in plano}
        self._linhas_tarefas = {i: r for i, r in guardadas.items() if r[1] in visiveis}
        if faltam[0]:
            # lista "virtual": o próximo lote só é criado quando a tela precisa dele (a lista não enche a área
            # visível ou você rolou perto do fim). Tarefas que nunca aparecem na tela não custam nada.
            self._job_lotes = self.after(1, self._talvez_proximo_lote)
        elif self._linhas_em_lotes:
            self._job_aquecer = self.after(self.ESPERA_AQUECER_MS, self._aquecer_linhas)

    LOTE_LINHAS = 12          # linhas novas criadas por vez (o resto vem logo em seguida, sem travar a janela)
    LOTE_AQUECER = 3          # linhas de outros filtros preparadas por vez, com o programa parado
    ESPERA_AQUECER_MS = 400
    _linhas_em_lotes = True   # os testes desligam para ter a lista inteira na hora

    @staticmethod
    def _empacotar_plano(frame, plano):
        """Deixa empacotados em `frame` exatamente os widgets do plano, nessa ordem, mexendo só em quem entra ou sai.
        Se a ordem dos que ficam mudou (ex.: outra ordenação), reempacota tudo."""
        desejados = [w for w, _ in plano]
        conjunto = set(desejados)
        atuais = frame.pack_slaves()
        for w in atuais:
            if w not in conjunto:
                w.pack_forget()
                ao_esconder = getattr(w, "_ao_esconder", None)
                if ao_esconder:  # sai escondida com o mouse em cima: não volta "acesa" quando reaparecer
                    ao_esconder()
        ficam = [w for w in atuais if w in conjunto]
        ja = set(ficam)
        if ficam != [w for w in desejados if w in ja]:
            for w in ficam:
                w.pack_forget()
            ficam, ja = [], set()
        anterior = None
        for w, opcoes in plano:
            if w not in ja:
                if anterior is not None:
                    w.pack(after=anterior, **opcoes)
                elif ficam:
                    w.pack(before=ficam[0], **opcoes)
                else:
                    w.pack(**opcoes)
            anterior = w

    ESPERA_ROLAGEM_MS = 120   # com linhas ainda por criar, de quanto em quanto tempo olha a rolagem
    MAX_AQUECER = 48          # linhas escondidas preparadas de antemão (o resto só quando aparecer na tela)

    def _precisa_de_mais_linhas(self):
        """A área visível da lista ainda não está cheia, ou a rolagem chegou perto do fim?"""
        try:
            area = self.lista_tarefas._parent_canvas
            _, fim = area.yview()
            return fim >= 0.85
        except Exception:
            return True

    def _talvez_proximo_lote(self):
        self._job_lotes = None
        try:
            na_aba = self.abas.get() == "Tarefas"
        except Exception:
            na_aba = True
        if na_aba and self._precisa_de_mais_linhas():
            self._proximo_lote_de_linhas()
        else:
            self._job_lotes = self.after(self.ESPERA_ROLAGEM_MS, self._talvez_proximo_lote)

    def _proximo_lote_de_linhas(self):
        self._job_lotes = None
        self._render_tarefas(self.lista_tarefas, self._filtro_tipo_tarefas)

    def _concluir_lotes_de_linhas(self):
        """Cria de uma vez o que ainda estava para vir em lotes (usado pelos testes)."""
        while self._job_lotes is not None:
            self.after_cancel(self._job_lotes)
            self._proximo_lote_de_linhas()

    def _aquecer_linhas(self):
        """Com o programa parado, prepara (escondidas) as linhas das tarefas que ainda não têm uma, algumas por vez:
        a primeira troca de categoria ou de estado já encontra tudo pronto."""
        self._job_aquecer = None
        try:
            if self.abas.get() != "Tarefas":
                return
            feitas = 0
            for t in self.dados.d["tarefas"]:
                if len(self._linhas_guardadas) >= self.MAX_AQUECER:
                    return  # lista grande: as outras só quando aparecerem (lista virtual)
                if t.get("arquivada") or t["id"] in self._linhas_guardadas:
                    continue
                futura = ((t["tipo"] == "diaria" or pausada_em(t)) and not t["concluida"]
                          and not self.dados.tarefa_visivel_hoje(t))
                variante = "futura" if futura else "normal"
                criar = self._criar_linha_futura if futura else self._criar_linha_tarefa
                self._linhas_guardadas[t["id"]] = (self._assinatura_tarefa(t, variante), criar(self.lista_tarefas, t))
                feitas += 1
                if feitas >= self.LOTE_AQUECER:
                    self._job_aquecer = self.after(80, self._aquecer_linhas)
                    return
        except Exception:
            logging.debug("Ignorado em _aquecer_linhas (ui_tarefas.py)", exc_info=True)

    @staticmethod
    def _esta_atrasada(t):
        """Tarefa por intervalo que passou do dia e continua em aberto (marcada e aguardando resgate não conta)."""
        if t.get("concluida") or t.get("resgate_pendente"):
            return False
        situacao = texto_proxima(t)
        return bool(situacao and situacao[1])

    def _extras_lista_em_aberto(self, frame, lista, outros_dias, cabecalho):
        """Preenche o fim da lista: atalho para as tarefas de outros dias."""
        if outros_dias:
            n = len(outros_dias)
            cor = cor_destaque(self.dados.d["config"]["tema"])
            cabecalho(("link", n, cor), lambda: ctk.CTkButton(
                frame, text=f"{n} tarefa{'s' if n != 1 else ''} em outros dias · ver futuras  ›", anchor="w",
                fg_color="transparent", hover_color=CARTAO_HOVER, height=28, cursor="hand2",
                text_color=(self._misturar(cor, 0, 0.35), self._misturar(cor, 255, 0.45)),
                font=ctk.CTkFont(family="Roboto", size=13, weight="bold"), command=self._ir_para_futuras,
            ), fill="x", padx=4, pady=(10, 0))
    def _ir_para_futuras(self):
        self.filtro_estado.set("Futuras")
        self._mudar_filtro_estado("Futuras")

    def _par_rgb(self, cor):
        """(rgb no modo claro, rgb no modo escuro) de uma cor do CustomTkinter."""
        return rgb_de(self, cor, 0), rgb_de(self, cor, 1)

    def _imagem_etiqueta(self, texto, tam, cor_texto, altura, moeda=False, negrito=False, largura=None):
        """CTkImage da etiqueta inteira (borda, texto e moeda desenhados com bordas suaves), com cache.
        Devolve (imagem, largura, altura). Só o modo (claro/escuro) atual é desenhado: trocar o modo remonta a
        janela, e a chave do cache leva o modo e o fundo escolhido (a borda muda com ele)."""
        cache = self.__dict__.setdefault("_cache_etiquetas", {})
        modo = 1 if ctk.get_appearance_mode() == "Dark" else 0
        chave = (texto, tam, str(cor_texto), altura, moeda, negrito, largura, modo, fundo_ativo())
        if chave not in cache:
            img, larg, alt = desenhar_etiqueta(
                texto, tam, rgb_de(self, cor_texto, modo), rgb_de(self, BORDA_ETIQUETA, modo), altura,
                moeda=moeda, negrito=negrito, largura=largura,
            )
            cache[chave] = (ctk.CTkImage(light_image=img, dark_image=img, size=(larg, alt)), larg, alt)
        return cache[chave]

    def _etiqueta(self, parent, texto, imagem=None, tamanho=None, cor_texto=TEXTO_SUAVE):
        """Etiqueta com borda fina e cantos arredondados (mesmo estilo dos botões contornados). Desenhada como
        imagem; `imagem`, quando dada, é sempre a moeda de pontos (vai à direita do texto)."""
        dens = self._dens()
        altura = dens["etiqueta_altura"] + 4
        try:
            img, larg, alt = self._imagem_etiqueta(texto, tamanho or dens["etiqueta_fonte"], cor_texto, altura,
                                                   moeda=imagem is not None)
            rotulo = ctk.CTkLabel(parent, text="", image=img, width=larg, height=alt, fg_color="transparent")
            rotulo.texto_etiqueta = texto  # o texto está dentro da imagem: guardado aqui para os testes e a depuração
            return rotulo
        except Exception:
            logging.exception("Não consegui desenhar a etiqueta como imagem; usando o desenho padrão")
        caixa = ctk.CTkFrame(
            parent, fg_color="transparent", border_width=1, border_color=BORDA_ETIQUETA, corner_radius=raio_ui(8)
        )
        ctk.CTkLabel(
            caixa, text=texto, image=imagem, compound="right",
            font=ctk.CTkFont(family="Roboto", size=tamanho or dens["etiqueta_fonte"]), text_color=cor_texto,
            height=dens["etiqueta_altura"],
        ).pack(padx=9, pady=1)
        return caixa

    def _etiqueta_pontos(self, parent, pontos, concluida=False, negativo=False):
        """Pontos da tarefa numa etiqueta com borda (mesmo estilo das outras) e largura fixa, para formar uma coluna."""
        dens = self._dens()
        texto = f"−{pontos}" if negativo else f"+{pontos}"
        try:
            img, larg, alt = self._imagem_etiqueta(
                texto, dens["pontos_fonte"], COR_EVITAR if negativo else (TEXTO_SUAVE if concluida else TEXTO),
                dens["pontos_altura"], moeda=True, negrito=True, largura=LARGURA_PONTOS,
            )
            rotulo = ctk.CTkLabel(parent, text="", image=img, width=larg, height=alt, fg_color="transparent")
            rotulo.texto_etiqueta = texto
            return rotulo
        except Exception:
            logging.exception("Não consegui desenhar a etiqueta de pontos como imagem; usando o desenho padrão")
        caixa = ctk.CTkFrame(
            parent, width=LARGURA_PONTOS, height=dens["pontos_altura"], fg_color="transparent", border_width=1,
            border_color=BORDA_ETIQUETA, corner_radius=raio_ui(8),
        )
        ctk.CTkLabel(
            caixa, text=texto, image=self.moeda(16), compound="right", height=dens["pontos_altura"] - 6,
            font=ctk.CTkFont(family="Roboto", size=dens["pontos_fonte"], weight="bold"),
            text_color=TEXTO_SUAVE if concluida else TEXTO,
        ).place(relx=0.5, rely=0.5, anchor="center")
        return caixa

    def _fundo_pai(self, widget):
        """(rgb claro, rgb escuro) do que aparece atrás de um cartão colocado em `widget`."""
        atual = widget
        while atual is not None:
            try:
                cor = atual.cget("fg_color")
            except Exception:
                cor = None
            if cor and cor != "transparent":
                return self._par_rgb(cor)
            atual = getattr(atual, "master", None)
        return self._par_rgb(("gray86", "gray17"))

    def _cartao(self, frame, borda_hex=None):
        """Cartão de uma linha da lista (fundo CARTAO), com cantos suaves; `borda_hex` liga uma borda de 1 px."""
        borda = None
        if borda_hex:
            rgb = rgb_de(self, borda_hex, 0)
            borda = (rgb, rgb)
        return CartaoSuave(frame, self._fundo_pai(frame), cor_borda=borda, fg_color=CARTAO, cor_borda_tk=borda_hex)

    def _caixa_marcacao(self, pai, comando):
        """Caixa de marcação de uma tarefa (imagem com bordas suaves, na cor de destaque do tema)."""
        cor = cor_destaque(self.dados.d["config"]["tema"])
        cache = self.__dict__.setdefault("_cache_caixas", {})
        if cor not in cache:
            vazias, marcadas = [], []
            destaque = rgb_de(self, cor, 0)
            for modo, borda in ((0, (62, 69, 74)), (1, (148, 154, 159))):
                vazias.append(desenhar_caixa(False, borda, destaque))
                marcadas.append(desenhar_caixa(True, borda, destaque))
            cache[cor] = (
                ctk.CTkImage(light_image=vazias[0], dark_image=vazias[1], size=(24, 24)),
                ctk.CTkImage(light_image=marcadas[0], dark_image=marcadas[1], size=(24, 24)),
            )
        return CaixaMarcacao(pai, cache[cor][0], cache[cor][1], comando=comando)

    def _ponto_dificuldade(self, pai, cor_hex):
        """Bolinha colorida da dificuldade (imagem com borda suave)."""
        cache = self.__dict__.setdefault("_cache_pontos", {})
        if cor_hex not in cache:
            img = desenhar_ponto(cor_hex, LADO_BOLINHA)
            cache[cor_hex] = ctk.CTkImage(light_image=img, dark_image=img, size=(LADO_BOLINHA, LADO_BOLINHA))
        rotulo = ctk.CTkLabel(pai, text="", image=cache[cor_hex], width=LADO_BOLINHA, height=22)
        rotulo.ponto_dificuldade = cor_hex
        return rotulo

    def _botao_tarefa(self, linha, texto, comando, hover="#7a2b2b", empacotar=True):
        icone = self.icone_glifo(texto)
        botao = ctk.CTkButton(
            linha, text="" if icone else texto, image=icone,
            width=28, fg_color="transparent", hover_color=hover,
            text_color=TEXTO, command=comando,
        )
        if empacotar:
            botao.pack(side="right")
        return botao

    def _montar_acoes(self, linha, especificacao):
        """Reserva, com largura fixa (a linha não "pula"), o espaço dos botões de editar/remover. Devolve
        (mostrar, ocultar). `especificacao`: lista de (texto, comando, hover), da direita para a esquerda."""
        escala = ctk.ScalingTracker.get_widget_scaling(self)  # o tk.Frame não acompanha a escala da tela sozinho
        quadro = quadro_leve(linha, width=round(LARGURA_ACOES * escala), height=round(28 * escala))
        quadro.pack_propagate(False)
        quadro.pack(side="right")
        botoes = []  # criados só na primeira vez que o mouse chega à linha (cada botão custa ~3 ms)

        def mostrar():
            if not botoes:
                botoes.extend(self._botao_tarefa(quadro, texto, comando, hover=hover, empacotar=False)
                              for texto, comando, hover in especificacao)
            for botao in botoes:
                botao.pack(side="right")

        def ocultar():
            for botao in botoes:
                botao.pack_forget()
        return mostrar, ocultar

    @staticmethod
    def _pintar_bloco(bloco, cor):
        """Muda o fundo da linha. Os filhos "transparentes" guardam a cor do pai em que foram criados e só o
        primeiro nível é atualizado pelo CustomTkinter, então a nova cor é repassada a todos os níveis."""
        bloco.configure(fg_color=cor)

        cor_tk = bloco._apply_appearance_mode(cor)

        def repassar(widget):
            for filho in widget.winfo_children():
                if getattr(filho, "_quadro_leve", False):  # tk.Frame comum (quadro_leve): a cor é "bg"
                    filho.configure(bg=cor_tk)
                    repassar(filho)
                    continue
                try:
                    filho.configure(bg_color=cor)
                except Exception:
                    logging.debug("Ignorado em repassar (ui_tarefas.py)", exc_info=True)  # peças internas do Tk não têm bg_color
                repassar(filho)
        repassar(bloco)

    def _interativa(self, bloco, mostrar, ocultar):
        """Editar/remover aparecem (e a linha clareia) só com o mouse sobre ela. Com EFEITO_HOVER_NAS_LINHAS
        desligado, os botões ficam sempre visíveis."""
        if not EFEITO_HOVER_NAS_LINHAS:
            mostrar()
            return

        def entrar():
            self._pintar_bloco(bloco, CARTAO_HOVER)
            mostrar()

        def sair():
            self._pintar_bloco(bloco, CARTAO)
            ocultar()
        self._destacar_ao_passar_o_mouse(bloco, entrar, sair)

    @staticmethod
    def _destacar_ao_passar_o_mouse(bloco, ao_entrar, ao_sair):
        """Chama ao_entrar/ao_sair quando o mouse entra/sai do bloco inteiro (ignora a passagem entre filhos)."""
        estado = {"dentro": False}

        def dentro_do_bloco():
            try:
                x, y = bloco.winfo_pointerxy()
                alvo = bloco.winfo_containing(x, y)
            except Exception:
                return False
            while alvo is not None:
                if alvo is bloco:
                    return True
                alvo = getattr(alvo, "master", None)
            return False

        def entrou(_evento=None):
            if not estado["dentro"]:
                estado["dentro"] = True
                ao_entrar()

        def saiu(_evento=None):
            def conferir():
                if estado["dentro"] and not dentro_do_bloco():
                    estado["dentro"] = False
                    ao_sair()
            try:
                bloco.after(40, conferir)
            except Exception:
                logging.debug("Ignorado em conferir (ui_tarefas.py)", exc_info=True)

        def ao_esconder():
            if estado["dentro"]:
                estado["dentro"] = False
                ao_sair()
        bloco._ao_esconder = ao_esconder

        def ligar(widget):
            try:
                widget.bind("<Enter>", entrou, add="+")
                widget.bind("<Leave>", saiu, add="+")
            except Exception:
                logging.debug("Ignorado em ligar (ui_tarefas.py)", exc_info=True)
            for filho in widget.winfo_children():
                ligar(filho)

        ligar(bloco)

    def _criar_linha_tarefa(self, frame, t):
        """Linha de uma tarefa (a do filtro Em aberto/Concluídas), como um cartão. O empacotamento é feito por quem chama."""
        atrasada = self._esta_atrasada(t)
        bloco = self._cartao(frame, COR_ATRASO if atrasada else None)
        linha = quadro_leve(bloco)
        dens = self._dens()
        linha.pack(fill="x", padx=(RECUO_LINHA, 6), pady=(dens["topo"], dens["base_com_etiqueta"]))
        pts = self.dados.pontos_da_tarefa(t)
        com_limite = limite_da_tarefa(t) is not None
        aguardando = bool(t.get("resgate_pendente"))  # marcada, mas os pontos ainda não foram resgatados
        # os itens da direita são empacotados antes, para nunca ficarem cortados em nomes longos
        acoes = [("✕", lambda i=t["id"]: self._remover_tarefa(i), "#7a2b2b")]
        if not t["concluida"] and not aguardando:  # só tarefas em aberto (e não pendentes) podem ser editadas
            acoes.append(("✎", lambda i=t["id"]: self._editar_tarefa(i), ("gray75", "gray30")))
        acoes.append(("ⓘ", lambda i=t["id"]: self._detalhes_tarefa(i), ("gray75", "gray30")))
        mostrar, ocultar = self._montar_acoes(linha, acoes)
        if t.get("evitar"):
            return self._linha_evitar(bloco, linha, t, pts, mostrar, ocultar)
        # Empacotar os pontos primeiro e depois os controles faz com que -1/+1
        # apareçam imediatamente à esquerda dos pontos (lado direito da linha).
        if aguardando:
            ctk.CTkButton(
                linha, text="Resgatar", width=78, height=24,
                command=lambda i=t["id"]: self._resgatar_tarefa(i),
            ).pack(side="right", padx=(4, 2))
        else:
            self._etiqueta_pontos(linha, pts, t["concluida"]).pack(side="right", padx=(4, 2))
        if self.dados.pode_desfazer_reativacao(t["id"]):  # reativou sem querer: volta para Concluídas
            bt_desfazer = ctk.CTkButton(
                linha, text="↶", width=30, height=24,
                command=lambda i=t["id"]: self._desfazer_reativacao(i),
                fg_color="transparent", border_width=1, border_color=("gray60", "gray40"),
                hover_color=("gray80", "gray30"), text_color=TEXTO,
            )
            bt_desfazer.pack(side="right", padx=(4, 2))
            Dica(bt_desfazer, "Desfazer a reativação (a tarefa volta para Concluídas)")
        if t["tipo"] == "semanal" and t["concluida"] and not com_limite:
            # semanal concluída: pode ser aberta de novo nesta semana, sem esperar a semana virar
            bt_reativar = ctk.CTkButton(
                linha, text="↻ Reativar", width=88, height=24,
                command=lambda i=t["id"]: self._reativar_tarefa(i),
                fg_color="transparent", border_width=1, border_color=("gray60", "gray40"),
                hover_color=("gray80", "gray30"), text_color=TEXTO,
            )
            bt_reativar.pack(side="right", padx=(4, 2))
            Dica(bt_reativar, "Fazer de novo nesta semana (os pontos já ganhos continuam)")
        if com_limite and not t["concluida"]:
            vezes = limite_da_tarefa(t)["vezes"]
            feitas = t.get("contagem", 0)
            ctk.CTkButton(
                linha, text="+1", width=34, height=24,
                command=lambda i=t["id"]: self._registrar(i),
                fg_color=NEUTRO_HOVER, hover_color=("gray58", "gray44"), text_color=TEXTO,
            ).pack(side="right", padx=(4, 2))
            # progresso do limite entre o -1 e o +1 (ex.: 1/5). Ao atingir o limite a tarefa vai para Concluídas.
            contador = ctk.CTkLabel(
                linha, text=f"{feitas}/{vezes}", width=40, font=ctk.CTkFont(family="Roboto", size=13, weight="bold"),
                text_color=TEXTO_SUAVE,
            )
            contador.pack(side="right", padx=(2, 0))
            Dica(contador, texto_progresso(t) or f"{feitas} de {vezes}")
            if t.get("contagem"):
                ctk.CTkButton(
                    linha, text="-1", width=34, height=24,
                    command=lambda i=t["id"]: self._desfazer_ultima(i),
                    fg_color="transparent", border_width=1, border_color=("gray60", "gray40"),
                    hover_color=("gray80", "gray30"), text_color=TEXTO,
                ).pack(side="right", padx=(4, 0))
        qtd = quantidade_valida(t.get("quantidade"))
        if qtd and not t["concluida"] and not aguardando:  # tarefa com quantidade: "+" registra quanto fez
            bt_mais = ctk.CTkButton(
                linha, text="+", width=34, height=24, command=lambda i=t["id"]: self._janela_quantidade(i),
                fg_color=NEUTRO_HOVER, hover_color=("gray58", "gray44"), text_color=TEXTO,
            )
            bt_mais.pack(side="right", padx=(4, 2))
            Dica(bt_mais, "Registrar quanto você fez")
            ctk.CTkLabel(linha, text=texto_quantidade(t), font=ctk.CTkFont(family="Roboto", size=13, weight="bold"),
                         text_color=TEXTO_SUAVE).pack(side="right", padx=(2, 0))
            if t.get("evento_progresso"):
                bt_menos = ctk.CTkButton(
                    linha, text="−", width=30, height=24, command=lambda i=t["id"]: self._desfazer_progresso(i),
                    fg_color="transparent", border_width=1, border_color=("gray60", "gray40"),
                    hover_color=("gray80", "gray30"), text_color=TEXTO,
                )
                bt_menos.pack(side="right", padx=(4, 0))
                Dica(bt_menos, "Tirar o último registro")
        # Indicador visual de dificuldade: verde = fácil, amarelo = médio, vermelho = difícil.
        dificuldade = t.get("dificuldade", "media")
        cores_dificuldade = {"facil": "#35B86B", "media": "#F2C744", "dificil": "#E34B4B"}
        cor_dificuldade = cores_dificuldade.get(str(dificuldade).lower(), "#F2C744")
        indicador = self._ponto_dificuldade(linha, cor_dificuldade)
        Dica(indicador, f"Dificuldade: {ROTULOS_DIFICULDADE.get(str(dificuldade).lower(), 'Média')}")
        if self._ordem_manual():
            self._alca_arrastar(linha, t["id"])
        cb = self._caixa_marcacao(linha, lambda i=t["id"]: self._alternar(i))
        cb.pack(side="left")
        if t["concluida"] or aguardando:
            cb.select()
        indicador.pack(side="left", padx=(ESPACO_ITENS, ESPACO_ITENS))
        rotulo = ctk.CTkLabel(
            linha, text=("★ " if t.get("fixada") else "") + t["nome"], anchor="w",
            font=ctk.CTkFont(family="Roboto", size=dens["fonte"]),
            text_color=TEXTO_SUAVE if t["concluida"] else TEXTO,
        )
        rotulo.pack(side="left", padx=(0, 10))
        rotulo.bind("<Button-1>", lambda _e, i=t["id"]: self._alternar(i))
        rodada = rodada_da_semana(self.dados.d, t)
        feitas, total_subs = subtarefas_feitas(self.dados.d, t)
        repete = t["tipo"] == "diaria" or com_limite
        if repete:  # repetição (dias, intervalo ou limite de vezes), abaixo do nome
            self._etiquetas_repeticao(linha, t, 0, ao_lado=True)
        hora_feita = t.get("feita_as") or (t.get("marcada_as") if aguardando else None)
        if (rodada > 1 and not repete) or total_subs or t.get("lembrete") or t.get("notas") or hora_feita:
            sub = quadro_leve(linha)
            sub.pack(side="left", padx=(6, 0))
            if hora_feita:
                self._etiqueta(sub, f"feita às {hora_feita}", cor_texto=TEXTO_SUAVE).pack(side="left", padx=(0, 6))
            if t.get("notas"):
                self._etiqueta_notas(sub, t)
            if t.get("lembrete"):
                etq = self._etiqueta(sub, f"Lembrete {t['lembrete']}", cor_texto=TEXTO_SUAVE)
                etq.pack(side="left", padx=(0, 6))
                Dica(etq, "Lembrete desta tarefa (notificação do Windows e do celular)")
            if rodada > 1 and not repete:  # semanal reativada: mostra que é mais uma vez na mesma semana
                self._etiqueta(sub, f"{rodada}ª vez nesta semana", cor_texto=TEXTO_SUAVE).pack(side="left", padx=(0, 6))
            if total_subs:  # clique abre a lista para marcar cada uma
                etq = self._etiqueta(sub, f"Subtarefas {feitas}/{total_subs}", cor_texto=TEXTO_SUAVE)
                etq.pack(side="left")
                etq.configure(cursor="hand2")
                etq.bind("<Button-1>", lambda e, i=t["id"]: self._menu_subtarefas(i, e))
                Dica(etq, "\n".join(("✓ " if subtarefa_feita(self.dados.d, t, s) else "○ ") + s["nome"]
                                     for s in t["subtarefas"]) + "\n(clique para marcar)")
        linha.pack_configure(pady=(dens["topo"], dens["base"]))
        if qtd:  # barra fina com o quanto já foi feito
            barra = ctk.CTkProgressBar(bloco, height=4, progress_color=cor_destaque(self.dados.d["config"]["tema"]),
                                       fg_color=("gray75", "gray35"))  # trilho visível também no modo escuro
            barra.set(1.0 if (t["concluida"] or aguardando) else min(1.0, (t.get("progresso") or 0) / qtd["meta"]))
            barra.pack(fill="x", padx=(RECUO_ETIQUETAS, 14), pady=(0, dens["etiqueta_base"] + 2))
        bloco.elevar_cantos()
        self._interativa(bloco, mostrar, ocultar)
        self._ligar_menu_tarefa(bloco, t["id"])
        return bloco

    def _janela_quantidade(self, id_):
        """Quanto você fez agora: um número (ou um dos atalhos: ¼ e ½ da meta, ou o que falta)."""
        t = self.dados._achar("tarefas", id_)
        qtd = quantidade_valida((t or {}).get("quantidade"))
        if not t or not qtd:
            return None
        janela = ctk.CTkToplevel(self)
        janela.title(t["nome"])
        janela.transient(self)
        corpo = ctk.CTkFrame(janela, fg_color="transparent")
        corpo.pack(padx=16, pady=14)
        unidade = f" {qtd['unidade']}" if qtd["unidade"] else ""
        ctk.CTkLabel(corpo, text=f"{t['nome']}: {texto_quantidade(t)}", anchor="w",
                     font=ctk.CTkFont(family="Roboto", size=14, weight="bold")).pack(fill="x")
        linha = ctk.CTkFrame(corpo, fg_color="transparent")
        linha.pack(fill="x", pady=(8, 4))
        ctk.CTkLabel(linha, text="Fiz mais").pack(side="left", padx=(0, 6))
        campo = ctk.CTkEntry(linha, width=90)
        campo.pack(side="left")
        ctk.CTkLabel(linha, text=unidade.strip() or "").pack(side="left", padx=(6, 0))
        erro = ctk.CTkLabel(corpo, text="", text_color=("#a33", "#e88"), anchor="w")

        def somar(valor=None):
            ok, msg = self.dados.registrar_progresso(id_, campo.get() if valor is None else valor)
            if not ok:
                erro.configure(text=msg)
                return False
            depois = self.dados._achar("tarefas", id_) or {}
            if depois.get("resgate_pendente"):
                self.som.tocar("marcar")
            janela.destroy()
            self._invalidar_linha_tarefa(id_)
            self.atualizar_tarefas()
            self._avisar(msg)
            return True

        falta = max(0.0, qtd["meta"] - (t.get("progresso") or 0))
        atalhos = []
        for v in (qtd["meta"] / 4, qtd["meta"] / 2, falta):
            v = round(v, 2) if v < 10 else round(v)
            if v > 0 and v not in atalhos:
                atalhos.append(v)
        rapidos = ctk.CTkFrame(corpo, fg_color="transparent")
        rapidos.pack(fill="x", pady=(2, 4))
        for v in atalhos:
            rot = f"+{fmt_quantidade(v)}{unidade}" + (" (o que falta)" if v == (round(falta, 2) if falta < 10 else round(falta)) else "")
            ctk.CTkButton(rapidos, text=rot, width=80, fg_color="transparent", border_width=1, text_color=TEXTO,
                          command=lambda x=v: somar(x)).pack(side="left", padx=(0, 6))
        erro.pack(fill="x")
        ctk.CTkButton(janela, text="Somar", width=90, command=somar).pack(pady=(0, 12))
        campo.bind("<Return>", lambda e: somar())
        janela.bind("<Escape>", lambda e: janela.destroy())
        campo.focus_set()
        janela._campo, janela._somar = campo, somar
        return janela

    def _desfazer_progresso(self, id_):
        ok, msg = self.dados.desfazer_progresso(id_)
        self._invalidar_linha_tarefa(id_)
        self.atualizar_tarefas()
        if not ok:
            avisos.aviso(TITULO, msg)

    def _linha_evitar(self, bloco, linha, t, pts, mostrar, ocultar):
        """Hábito a evitar: em vez da caixa, "Aconteceu" (tira os pontos) e, se já aconteceu hoje, o ↶."""
        dens = self._dens()
        self._etiqueta_pontos(linha, pts, negativo=True).pack(side="right", padx=(4, 2))
        bt = ctk.CTkButton(linha, text="Aconteceu", width=86, height=24, fg_color=COR_EVITAR,
                           hover_color=("#8f2833", "#c44a5c"), text_color="white",
                           command=lambda i=t["id"]: self._alternar(i))
        bt.pack(side="right", padx=(4, 2))
        Dica(bt, f"Registrar mais uma vez (−{pts} pontos)")
        vezes = t.get("deslizes_hoje", 0)
        if vezes:
            desfazer = ctk.CTkButton(
                linha, text="↶", width=30, height=24, command=lambda i=t["id"]: self._desfazer_deslize(i),
                fg_color="transparent", border_width=1, border_color=("gray60", "gray40"),
                hover_color=("gray80", "gray30"), text_color=TEXTO,
            )
            desfazer.pack(side="right", padx=(4, 2))
            Dica(desfazer, "Desfazer a última vez de hoje (devolve os pontos)")
        if self._ordem_manual():
            self._alca_arrastar(linha, t["id"])
        ctk.CTkLabel(linha, text="⊘", width=LADO_CAIXA, text_color=COR_EVITAR,
                     font=ctk.CTkFont(family="Roboto", size=18, weight="bold")).pack(side="left")
        ctk.CTkLabel(
            linha, text=("★ " if t.get("fixada") else "") + t["nome"], anchor="w",
            font=ctk.CTkFont(family="Roboto", size=dens["fonte"]), text_color=TEXTO,
        ).pack(side="left", fill="x", expand=True, padx=(ESPACO_ITENS + LADO_BOLINHA + ESPACO_ITENS, 0))
        sub = quadro_leve(bloco)
        sub.pack(anchor="w", padx=(RECUO_ETIQUETAS, 0), pady=(0, dens["etiqueta_base"]))
        if t.get("notas"):
            self._etiqueta_notas(sub, t)
        self._etiqueta(sub, "Hábito a evitar", cor_texto=COR_EVITAR).pack(side="left", padx=(0, 6))
        self._etiqueta(sub, f"{vezes}x hoje" if vezes else "Nenhuma vez hoje", cor_texto=TEXTO_SUAVE).pack(side="left")
        bloco.elevar_cantos()
        self._interativa(bloco, mostrar, ocultar)
        self._ligar_menu_tarefa(bloco, t["id"])
        return bloco

    # ---- "Minha ordem": arrastar pela alça ≡ ----

    def _alca_arrastar(self, linha, id_):
        alca = ctk.CTkLabel(linha, text="≡", width=16, text_color=TEXTO_SUAVE, cursor="fleur",
                            font=ctk.CTkFont(family="Roboto", size=18, weight="bold"))
        alca.pack(side="left", padx=(0, 4))
        alca.bind("<ButtonPress-1>", lambda e, i=id_: self._arrasto_inicio(i))
        alca.bind("<B1-Motion>", self._arrasto_mover)
        alca.bind("<ButtonRelease-1>", self._arrasto_fim)
        Dica(alca, "Arraste para mudar a ordem")
        return alca

    def _blocos_visiveis(self):
        return [(i, self._linhas_tarefas[i][1]) for i in getattr(self, "_ordem_tarefas_visiveis", [])
                if i in self._linhas_tarefas]

    def _arrasto_inicio(self, id_):
        ids = [i for i, _ in self._blocos_visiveis()]
        if id_ not in ids:
            return
        self._arrasto_tarefa = {"id": id_, "idx": ids.index(id_), "alvo": ids.index(id_)}

    def _arrasto_mover(self, evento):
        arrasto = getattr(self, "_arrasto_tarefa", None)
        blocos = self._blocos_visiveis()
        if not arrasto or not blocos:
            return
        alvo = len(blocos)  # depois da última
        for i, (_, bloco) in enumerate(blocos):
            if evento.y_root < bloco.winfo_rooty() + bloco.winfo_height() / 2:
                alvo = i
                break
        arrasto["alvo"] = alvo
        self._marcar_destino(blocos, alvo)
        try:  # rola a lista quando o mouse chega perto da borda
            area = self.lista_tarefas._parent_canvas
            topo = area.winfo_rooty()
            if evento.y_root < topo + 24:
                area.yview_scroll(-1, "units")
            elif evento.y_root > topo + area.winfo_height() - 24:
                area.yview_scroll(1, "units")
        except Exception:
            logging.debug("Ignorado em _arrasto_mover (ui_tarefas.py)", exc_info=True)

    def _marcar_destino(self, blocos, alvo):
        """Uma faixa na cor de destaque mostra onde a tarefa vai cair."""
        marcador = getattr(self, "_marcador_destino", None)
        if marcador is None or not marcador.winfo_exists():
            marcador = self._marcador_destino = ctk.CTkFrame(
                self.lista_tarefas, height=3, corner_radius=0, fg_color=cor_destaque(self.dados.d["config"]["tema"]))
        if alvo < len(blocos):
            marcador.place(in_=blocos[alvo][1], x=0, y=-3, relwidth=1)
        else:
            marcador.place(in_=blocos[-1][1], x=0, rely=1.0, y=1, relwidth=1)
        marcador.lift()

    def _arrasto_fim(self, _evento=None):
        arrasto, self._arrasto_tarefa = getattr(self, "_arrasto_tarefa", None), None
        marcador = getattr(self, "_marcador_destino", None)
        if marcador is not None and marcador.winfo_exists():
            marcador.place_forget()
        if not arrasto:
            return None
        ids = [i for i, _ in self._blocos_visiveis()]
        if arrasto["id"] not in ids:
            return None
        ordem = [i for i in ids if i != arrasto["id"]]
        destino = arrasto["alvo"] - (1 if arrasto["alvo"] > arrasto["idx"] else 0)
        if destino == arrasto["idx"]:
            return None
        ordem.insert(destino, arrasto["id"])
        anterior = ordem[destino - 1] if destino > 0 else None
        proximo = ordem[destino + 1] if destino + 1 < len(ordem) else None
        self.dados.mover_tarefa(arrasto["id"], anterior, proximo)
        self.atualizar_tarefas()
        return ordem

    # ---- anotações ----

    def _etiqueta_notas(self, pai, t):
        etq = self._etiqueta(pai, "Anotações", cor_texto=TEXTO_SUAVE)
        etq.pack(side="left", padx=(0, 6))
        etq.configure(cursor="hand2")
        etq.bind("<Button-1>", lambda e, i=t["id"]: self._ver_notas(i))
        previa = t["notas"] if len(t["notas"]) <= 300 else t["notas"][:300] + "…"
        Dica(etq, previa + "\n(clique para abrir)")
        return etq

    def _detalhes_tarefa(self, id_):
        """Detalhes: quantas vezes foi feita (no mês, em 30 dias, no total), a sequência dela, as últimas vezes (data e
        hora) e as anotações."""
        t = self.dados._achar("tarefas", id_)
        if not t:
            return None
        h = self.dados.historico_da_tarefa(id_)
        janela = ctk.CTkToplevel(self)
        janela.title(f"Detalhes: {t['nome']}")
        janela.transient(self)
        corpo = ctk.CTkFrame(janela, fg_color="transparent")
        corpo.pack(padx=16, pady=14, fill="both", expand=True)
        negrito = ctk.CTkFont(family="Roboto", size=15, weight="bold")
        ctk.CTkLabel(corpo, text=t["nome"], font=negrito, anchor="w").pack(fill="x")
        if t.get("evitar"):
            resumo = (f"Aconteceu {h['nos_30_dias']}x nos últimos 30 dias" if h["total"] else "Nenhuma vez registrada")
        else:
            resumo = (f"Feita {h['no_mes']}x neste mês · {h['nos_30_dias']}x em 30 dias · {h['total']}x no total"
                      if h["total"] else "Ainda não foi feita nenhuma vez.")
            if h["sequencia"] > 1:
                resumo += f"\nSequência dela: {h['sequencia']} dias seguidos"
        ctk.CTkLabel(corpo, text=resumo, anchor="w", justify="left", text_color=TEXTO_SUAVE).pack(fill="x", pady=(2, 8))
        if h["vezes"]:
            ctk.CTkLabel(corpo, text="Últimas vezes", anchor="w", font=ctk.CTkFont(family="Roboto", weight="bold")).pack(
                fill="x")
            lista = ctk.CTkScrollableFrame(corpo, height=min(220, 26 * len(h["vezes"])), width=360)
            lista.pack(fill="x", pady=(2, 8))
            for data, hora, pontos in h["vezes"]:
                linha = ctk.CTkFrame(lista, fg_color="transparent")
                linha.pack(fill="x")
                ctk.CTkLabel(linha, text=f"{data}  {hora}", anchor="w").pack(side="left")
                sinal = "+" if pontos >= 0 else "−"
                ctk.CTkLabel(linha, text=f"{sinal}{fmt_num(abs(pontos))}", anchor="e", text_color=TEXTO_SUAVE).pack(
                    side="right")
        if t.get("notas"):
            ctk.CTkLabel(corpo, text="Anotações", anchor="w", font=ctk.CTkFont(family="Roboto", weight="bold")).pack(
                fill="x")
            ctk.CTkLabel(corpo, text=t["notas"] if len(t["notas"]) <= 400 else t["notas"][:400] + "…", anchor="w",
                         justify="left", wraplength=360).pack(fill="x")
            ctk.CTkButton(corpo, text="Ver anotações", width=120, command=lambda: (janela.destroy(), self._ver_notas(id_))
                          ).pack(anchor="w", pady=(4, 0))
        botoes = ctk.CTkFrame(corpo, fg_color="transparent")
        botoes.pack(anchor="w", pady=(10, 0))
        ctk.CTkButton(botoes, text="Soltar do topo" if t.get("fixada") else "★ Fixar no topo", width=130,
                      fg_color="transparent", border_width=1, text_color=TEXTO,
                      command=lambda: (janela.destroy(), self._fixar(id_))).pack(side="left", padx=(0, 6))
        if pausada_em(t):
            ctk.CTkButton(botoes, text="Retomar", width=100, fg_color="transparent", border_width=1, text_color=TEXTO,
                          command=lambda: (janela.destroy(), self._pausar(id_, None))).pack(side="left")
        elif not t.get("evitar"):
            ctk.CTkButton(botoes, text="Pausar…", width=100, fg_color="transparent", border_width=1, text_color=TEXTO,
                          command=lambda: (janela.destroy(), self._janela_pausa(id_))).pack(side="left")
        ctk.CTkButton(janela, text="Fechar", width=90, command=janela.destroy).pack(pady=(0, 12))
        janela.bind("<Escape>", lambda e: janela.destroy())
        self._janela_detalhes = janela
        return janela

    # ---- "Mais ▾": modelos de rotina e lixeira ----

    def _menu_mais_tarefas(self):
        menu = tk.Menu(self, tearoff=0)
        rotulo = self.dados.pode_desfazer()
        menu.add_command(label=f"Desfazer {rotulo} (Ctrl+Z)" if rotulo else "Desfazer (nada para desfazer)",
                         command=self._desfazer_acao, state="normal" if rotulo else "disabled")
        menu.add_separator()
        menu.add_command(label="Modelos de rotina…", command=self._janela_modelos)
        n = len(self.dados.lixeira())
        menu.add_command(label=f"Lixeira ({n})…" if n else "Lixeira (vazia)…", command=self._janela_lixeira)
        b = self.btn_mais_tarefas
        try:
            menu.tk_popup(b.winfo_rootx(), b.winfo_rooty() + b.winfo_height())
        finally:
            menu.grab_release()
        return menu

    def _janela_modelos(self):
        """Modelos de rotina: criar as tarefas de um modelo, apagar um modelo ou salvar um novo com as tarefas
        escolhidas."""
        janela = ctk.CTkToplevel(self)
        janela.title("Modelos de rotina")
        janela.transient(self)
        corpo = ctk.CTkFrame(janela, fg_color="transparent")
        corpo.pack(padx=16, pady=14, fill="both", expand=True)
        ctk.CTkLabel(corpo, text="Um modelo guarda um conjunto de tarefas (como “Rotina da manhã”) para criar todas de "
                                 "uma vez. Tarefas com o mesmo nome que já existem são puladas.",
                     wraplength=420, justify="left", anchor="w", text_color=TEXTO_SUAVE).pack(fill="x", pady=(0, 8))
        lista = ctk.CTkFrame(corpo, fg_color="transparent")
        lista.pack(fill="x")

        def redesenhar():
            for w in lista.winfo_children():
                w.destroy()
            modelos = self.dados.modelos()
            if not modelos:
                ctk.CTkLabel(lista, text="Nenhum modelo ainda.", text_color=TEXTO_SUAVE, anchor="w").pack(fill="x")
            for m in modelos:
                linha = ctk.CTkFrame(lista, fg_color="transparent")
                linha.pack(fill="x", pady=2)
                ctk.CTkLabel(linha, text=f"{m['nome']}  ·  {len(m['tarefas'])} tarefa{'s' if len(m['tarefas']) != 1 else ''}",
                             anchor="w").pack(side="left", fill="x", expand=True)
                ctk.CTkButton(linha, text="Apagar", width=70, fg_color="transparent", border_width=1, text_color=TEXTO,
                              command=lambda i=m["id"]: (self.dados.remover_modelo(i), redesenhar())).pack(side="right")
                ctk.CTkButton(linha, text="Criar tarefas", width=110,
                              command=lambda i=m["id"]: aplicar(i)).pack(side="right", padx=(0, 6))

        def aplicar(id_):
            ok, msg = self.dados.aplicar_modelo(id_)
            self.atualizar_tarefas()
            self._avisar(msg)
            janela.destroy()

        redesenhar()
        ctk.CTkLabel(corpo, text="Salvar um modelo novo", anchor="w",
                     font=ctk.CTkFont(family="Roboto", weight="bold")).pack(fill="x", pady=(14, 2))
        nome = ctk.CTkEntry(corpo, placeholder_text="Nome do modelo (ex.: Rotina da manhã)", width=420)
        nome.pack(anchor="w")
        escolha = ctk.CTkScrollableFrame(corpo, height=160, width=400)
        escolha.pack(fill="x", pady=(6, 4))
        marcadas = {}
        for t in sorted(self.dados.d["tarefas"], key=lambda x: x["nome"].casefold()):
            if t.get("arquivada"):
                continue
            var = ctk.BooleanVar(value=False)
            ctk.CTkCheckBox(escolha, text=t["nome"], variable=var).pack(anchor="w", pady=1)
            marcadas[t["id"]] = var
        aviso = ctk.CTkLabel(corpo, text="", anchor="w", text_color=TEXTO_SUAVE)
        aviso.pack(fill="x")

        def salvar():
            ok, msg = self.dados.salvar_modelo(nome.get(), [i for i, v in marcadas.items() if v.get()])
            aviso.configure(text=msg)
            if ok:
                nome.delete(0, "end")
                for v in marcadas.values():
                    v.set(False)
                redesenhar()

        ctk.CTkButton(corpo, text="Salvar modelo", width=130, command=salvar).pack(anchor="w", pady=(4, 0))
        ctk.CTkButton(janela, text="Fechar", width=90, command=janela.destroy).pack(pady=(0, 12))
        janela.bind("<Escape>", lambda e: janela.destroy())
        self._janela_modelos_aberta = janela
        janela._salvar_modelo, janela._nome_modelo, janela._marcadas = salvar, nome, marcadas  # para os testes
        return janela

    def _janela_lixeira(self):
        """Tarefas e recompensas removidas nos últimos 30 dias (deste aparelho e as que vieram removidas do outro)."""
        janela = ctk.CTkToplevel(self)
        janela.title("Lixeira")
        janela.transient(self)
        corpo = ctk.CTkFrame(janela, fg_color="transparent")
        corpo.pack(padx=16, pady=14, fill="both", expand=True)
        ctk.CTkLabel(corpo, text=f"Removidas nos últimos {self.dados.DIAS_LIXEIRA} dias. Ao restaurar, voltam também "
                                 "no outro aparelho na próxima sincronização.",
                     wraplength=440, justify="left", anchor="w", text_color=TEXTO_SUAVE).pack(fill="x", pady=(0, 8))
        lista = ctk.CTkScrollableFrame(corpo, height=260, width=440)
        lista.pack(fill="both", expand=True)

        def redesenhar():
            for w in lista.winfo_children():
                w.destroy()
            itens = self.dados.lixeira()
            if not itens:
                ctk.CTkLabel(lista, text="A lixeira está vazia.", text_color=TEXTO_SUAVE, anchor="w").pack(fill="x")
            for e in itens:
                linha = ctk.CTkFrame(lista, fg_color="transparent")
                linha.pack(fill="x", pady=2)
                tipo = "Tarefa" if e["lista"] == "tarefas" else "Recompensa"
                quando = str(e.get("removida_em", ""))
                data = f"{quando[8:10]}/{quando[5:7]}" if len(quando) >= 10 else ""
                ctk.CTkLabel(linha, text=f"{tipo}: {e['item'].get('nome', '')}", anchor="w").pack(
                    side="left", fill="x", expand=True)
                ctk.CTkLabel(linha, text=f"removida em {data}", text_color=TEXTO_SUAVE).pack(side="left", padx=8)
                ctk.CTkButton(linha, text="Restaurar", width=90,
                              command=lambda x=e: restaurar(x["lista"], x["item"]["id"])).pack(side="right")

        def restaurar(lista_, id_):
            ok, msg = self.dados.restaurar_da_lixeira(lista_, id_)
            self._avisar(msg)
            self.atualizar()
            redesenhar()

        def esvaziar():
            if avisos.confirmar(TITULO, "Apagar de vez tudo o que está na lixeira?", parent=janela):
                self.dados.esvaziar_lixeira()
                redesenhar()

        redesenhar()
        botoes = ctk.CTkFrame(janela, fg_color="transparent")
        botoes.pack(fill="x", padx=16, pady=(0, 12))
        ctk.CTkButton(botoes, text="Fechar", width=90, command=janela.destroy).pack(side="right")
        ctk.CTkButton(botoes, text="Esvaziar lixeira", width=130, fg_color="transparent", border_width=1,
                      text_color=TEXTO, command=esvaziar).pack(side="left")
        janela.bind("<Escape>", lambda e: janela.destroy())
        janela._restaurar = restaurar  # para os testes
        return janela

    def _ver_notas(self, id_):
        """Janela com as anotações da tarefa (texto selecionável) e um botão para cada link."""
        t = self.dados._achar("tarefas", id_)
        if not t:
            return None
        janela = ctk.CTkToplevel(self)
        janela.title(f"Anotações: {t['nome']}")
        janela.transient(self)
        texto = ctk.CTkTextbox(janela, width=460, height=220, wrap="word")
        texto.insert("1.0", t.get("notas") or "")
        texto.configure(state="disabled")  # dá para selecionar e copiar, não para editar (isso é no ✎)
        texto.pack(padx=14, pady=(14, 6), fill="both", expand=True)
        rodape = ctk.CTkFrame(janela, fg_color="transparent")
        rodape.pack(fill="x", padx=14, pady=(0, 12))
        import webbrowser
        for link in links_do_texto(t.get("notas")):
            rotulo = link if len(link) <= 40 else link[:37] + "…"
            ctk.CTkButton(rodape, text=f"Abrir {rotulo}", width=10, command=lambda u=link: webbrowser.open(u)).pack(
                anchor="w", pady=2)
        botoes = ctk.CTkFrame(rodape, fg_color="transparent")
        botoes.pack(fill="x", pady=(6, 0))
        ctk.CTkButton(botoes, text="Editar", width=90, fg_color="transparent", border_width=1, text_color=TEXTO,
                      command=lambda: (janela.destroy(), self._editar_tarefa(id_))).pack(side="right", padx=(6, 0))
        ctk.CTkButton(botoes, text="Fechar", width=90, command=janela.destroy).pack(side="right")
        janela.bind("<Escape>", lambda e: janela.destroy())
        self._janela_notas = janela
        return janela

    def _desfazer_deslize(self, id_):
        ok, msg = self.dados.desfazer_deslize(id_)
        if not ok:
            avisos.aviso(TITULO, msg)
        self.atualizar_tarefas()

    def _criar_linha_futura(self, frame, t):
        """Linha de uma tarefa do filtro Futuras ("em outros dias")."""
        bloco = self._cartao(frame)
        linha = quadro_leve(bloco)
        dens = self._dens()
        linha.pack(fill="x", padx=(10, 6), pady=(dens["topo"], dens["base_com_etiqueta"]))
        mostrar, ocultar = self._montar_acoes(linha, [
            ("✕", lambda i=t["id"]: self._remover_tarefa(i), "#7a2b2b"),
            ("✎", lambda i=t["id"]: self._editar_tarefa(i), ("gray75", "gray30")),
        ])
        if pausada_em(t):
            bt = ctk.CTkButton(linha, text="Retomar", width=78, height=24, command=lambda i=t["id"]: self._pausar(i, None))
            bt.pack(side="right", padx=(4, 2))
            Dica(bt, "Tirar a pausa: a tarefa volta hoje")
        ctk.CTkLabel(linha, text=("★ " if t.get("fixada") else "") + t["nome"], text_color=TEXTO_SUAVE, anchor="w",
                     font=ctk.CTkFont(family="Roboto", size=dens["fonte"])).pack(side="left", fill="x", expand=True,
                                                                                 padx=(4, 0))
        if pausada_em(t):
            etq = quadro_leve(bloco)
            etq.pack(anchor="w", padx=(14, 0), pady=(0, dens["etiqueta_base"]))
            self._etiqueta(etq, f"pausada até {fmt_data_br(date.fromisoformat(t['pausada_ate']))[:5]}", cor_texto=COR_ATRASO).pack(side="left")
            if t["tipo"] == "diaria":
                self._etiqueta(etq, resumo_recorrencia(t)).pack(side="left", padx=(6, 0))
        else:
            self._etiquetas_repeticao(bloco, t, (14, 0))
        bloco.elevar_cantos()
        self._interativa(bloco, mostrar, ocultar)
        self._ligar_menu_tarefa(bloco, t["id"])
        return bloco

    # ---- fixar no topo e pausar (clique direito na tarefa, ou nos detalhes) ----

    def _ligar_menu_tarefa(self, bloco, id_):
        """Clique direito em qualquer parte da linha abre o menu da tarefa."""
        def ligar(w):
            try:
                w.bind("<Button-3>", lambda e=None, i=id_: self._menu_tarefa(i, e), add="+")
            except (NotImplementedError, ValueError, tk.TclError):
                pass
            for f in w.winfo_children():
                ligar(f)
        ligar(bloco)

    def _menu_tarefa(self, id_, evento=None):
        t = self.dados._achar("tarefas", id_)
        if not t:
            return None
        menu = tk.Menu(self, tearoff=0)
        menu.add_command(label="Soltar do topo" if t.get("fixada") else "Fixar no topo", command=lambda: self._fixar(id_))
        if pausada_em(t):
            menu.add_command(label=f"Retomar (pausada até {fmt_data_br(date.fromisoformat(t['pausada_ate']))[:5]})",
                             command=lambda: self._pausar(id_, None))
        elif not t.get("evitar"):
            menu.add_command(label="Pausar…", command=lambda: self._janela_pausa(id_))
        menu.add_separator()
        menu.add_command(label="Detalhes…", command=lambda: self._detalhes_tarefa(id_))
        if evento is not None:
            try:
                menu.tk_popup(evento.x_root, evento.y_root)
            finally:
                menu.grab_release()
        return menu

    def _fixar(self, id_):
        fixada = self.dados.fixar_tarefa(id_)
        if fixada is None:
            return
        self._invalidar_linha_tarefa(id_)
        self.atualizar_tarefas()
        self._avisar("Fixada no topo." if fixada else "Solta do topo.")

    def _pausar(self, id_, ate):
        ok, msg = self.dados.pausar_tarefa(id_, ate)
        if not ok:
            avisos.aviso(TITULO, msg)
            return False
        self._invalidar_linha_tarefa(id_)
        self.atualizar_tarefas()
        if msg:
            self._avisar(msg, ms=5000)
        return True

    def _janela_pausa(self, id_):
        """Pausar até: amanhã, 1 ou 2 semanas, ou uma data digitada."""
        t = self.dados._achar("tarefas", id_)
        if not t:
            return None
        hoje = date.today()
        janela = ctk.CTkToplevel(self)
        janela.title("Pausar tarefa")
        janela.transient(self)
        corpo = ctk.CTkFrame(janela, fg_color="transparent")
        corpo.pack(padx=16, pady=14, fill="both")
        ctk.CTkLabel(corpo, text=f"Pausar “{t['nome']}”", anchor="w",
                     font=ctk.CTkFont(family="Roboto", size=15, weight="bold")).pack(fill="x")
        ctk.CTkLabel(corpo, anchor="w", justify="left", wraplength=340, text_color=TEXTO_SUAVE,
                     text="Enquanto pausada, ela fica em Futuras, não avisa e não quebra a sequência. "
                          "No dia seguinte ao fim da pausa, volta sozinha.").pack(fill="x", pady=(2, 8))

        def pausar(ate):
            if self._pausar(id_, ate):
                janela.destroy()

        for rotulo, dias in (("Até amanhã", 1), ("Por 1 semana", 7), ("Por 2 semanas", 14), ("Por 1 mês", 30)):
            ctk.CTkButton(corpo, text=rotulo, width=200,
                          command=lambda d=dias: pausar(hoje + timedelta(days=d))).pack(anchor="w", pady=2)
        linha = ctk.CTkFrame(corpo, fg_color="transparent")
        linha.pack(fill="x", pady=(8, 0))
        data = ctk.CTkEntry(linha, placeholder_text="Até (dd/mm/aaaa)", width=150)
        data.pack(side="left")

        def pela_data():
            dia = parse_data_br(data.get())
            if dia is None:
                avisos.aviso(TITULO, "Digite a data como dd/mm/aaaa.")
                return
            pausar(dia)
        ctk.CTkButton(linha, text="Pausar", width=80, command=pela_data).pack(side="left", padx=(6, 0))
        data.bind("<Return>", lambda e: pela_data())
        ctk.CTkButton(janela, text="Cancelar", width=90, fg_color="transparent", border_width=1, text_color=TEXTO,
                      command=janela.destroy).pack(pady=(4, 12))
        janela.bind("<Escape>", lambda e: janela.destroy())
        janela._pausar = pausar
        janela._data = data
        janela._pela_data = pela_data
        return janela

    def _etiquetas_repeticao(self, bloco, t, recuo, ao_lado=False):
        """Etiqueta com a repetição; nas tarefas por intervalo, outra com a situação (vence hoje, atrasada, próxima)."""
        linha = quadro_leve(bloco)
        dens = self._dens()
        if ao_lado:
            linha.pack(side="left")
        else:
            linha.pack(anchor="w", padx=recuo, pady=(0, dens["etiqueta_base"]))
        self._etiqueta(linha, resumo_recorrencia(t)).pack(side="left")
        situacao = texto_proxima(t)
        if situacao:
            texto, atrasada = situacao
            self._etiqueta(linha, texto, cor_texto=COR_ATRASO if atrasada else TEXTO_SUAVE).pack(side="left", padx=(6, 0))
        # Tarefa com limite em aberto: o progresso fica no contador "1/5" da direita (a dica dele traz o período e
        # as vezes de hoje). A etiqueta só aparece quando o contador não existe, ou seja, já concluída ("Limite atingido").
        progresso = texto_progresso(t) if t.get("concluida") else None
        if progresso:
            self._etiqueta(linha, progresso, cor_texto=TEXTO_SUAVE).pack(side="left", padx=(6, 0))
