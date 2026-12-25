"""ConfiguracoesMixin: métodos da interface separados por responsabilidade."""

import bandeja
import lembrete_pc
import customtkinter as ctk
import logging
import os
import pacote
import ui_avisos as avisos
from dados import CORES, DIAS_SEMANA, DIFICULDADES, fmt_num, MODOS, parse_reais, TIPOS
from tkinter import colorchooser, filedialog
from ui_base import (
    chave_por_rotulo, cor_da_amostra, cyberpunk, CYBERPUNK, FILTRO_IMAGENS, fundo_valido, FUNDOS, suavizacao_de_fontes_ativa, TEXTO,
    TITULO, Dica, desenhar_icone_simples,
)
from versao import VERSAO_PC as VERSAO

import backups
from fontes_app import familia_mono
from wifi_sync import PORTA as PORTA_SINC, novo_codigo, salvar_configuracao


SUBABAS = ("Pontos", "Aparência", "Dados", "Sincronização", "Sistema")


class ConfiguracoesMixin:
    def _montar_aba_config(self, aba):
        cfg = self.dados.d["config"]
        tema = cfg["tema"]
        barra = ctk.CTkFrame(aba, fg_color="transparent")
        barra.pack(fill="x", padx=6, pady=(6, 8))
        rolagem = ctk.CTkScrollableFrame(aba, fg_color="transparent")
        rolagem.pack(fill="both", expand=True)
        self._rolagem_config = rolagem
        self.subabas_config = {nome: ctk.CTkFrame(rolagem, fg_color="transparent") for nome in SUBABAS}
        self.botoes_subaba = {}
        for nome in SUBABAS:
            botao = ctk.CTkButton(barra, text=nome, width=130, border_width=1,
                                  command=lambda n=nome: self._mostrar_subaba(n))
            botao.pack(side="left", padx=(0, 6))
            self.botoes_subaba[nome] = botao
        self._cor_subaba = self.botoes_subaba[SUBABAS[0]].cget("fg_color")
        self._texto_subaba = self.botoes_subaba[SUBABAS[0]].cget("text_color")

        # --- pontos ---
        cartao = self._quadro_config(self.subabas_config["Pontos"], "Pontos por dificuldade")
        grade = ctk.CTkFrame(cartao, fg_color="transparent")
        grade.pack(anchor="w")
        self.vars_pontos = {}
        for c, dif in enumerate(DIFICULDADES.values(), start=1):
            ctk.CTkLabel(grade, text=dif).grid(row=0, column=c, padx=8)
        for r, (tipo, rotulo_tipo) in enumerate(TIPOS.items(), start=1):
            ctk.CTkLabel(grade, text=rotulo_tipo).grid(row=r, column=0, sticky="w", padx=(0, 12), pady=4)
            for c, dif in enumerate(DIFICULDADES, start=1):
                var = ctk.StringVar(value=str(cfg["pontos"][tipo][dif]))
                self.vars_pontos[(tipo, dif)] = var
                ctk.CTkEntry(grade, textvariable=var, width=80).grid(row=r, column=c, padx=8, pady=4)

        semana = ctk.CTkFrame(cartao, fg_color="transparent")
        semana.pack(anchor="w", pady=(14, 0))
        ctk.CTkLabel(semana, text="A semana começa na").pack(side="left", padx=(0, 10))
        self.menu_inicio = ctk.CTkOptionMenu(semana, values=DIAS_SEMANA, width=120)
        self.menu_inicio.set(DIAS_SEMANA[cfg["inicio_semana"]])
        self.menu_inicio.pack(side="left")

        # --- valor do ponto em reais ---
        cartao = self._quadro_config(self.subabas_config["Pontos"], "Valor do ponto e bônus", (
            "Recompensas com preço em R$ acompanham o valor do ponto: se você mudar a taxa, o custo em pontos "
            "delas é recalculado sozinho.\nMudar os valores afeta só as próximas conclusões; o que já foi ganho não muda."))
        taxa = ctk.CTkFrame(cartao, fg_color="transparent")
        taxa.pack(anchor="w")
        ctk.CTkLabel(taxa, text="1 ponto vale R$", image=self.moeda(16), compound="left", width=240, anchor="w").pack(side="left")
        self.var_taxa = ctk.StringVar(value=fmt_num(cfg["taxa_ponto"]))
        ctk.CTkEntry(taxa, textvariable=self.var_taxa, width=80).pack(side="left")

        # --- bônus por sequência ---
        seq = cfg["sequencia"]
        self.var_seq_ativa = ctk.BooleanVar(value=seq["ativa"])
        self.var_seq_bonus = ctk.StringVar(value=str(seq["bonus_por_dia"]))
        self.var_seq_teto = ctk.StringVar(value=str(seq["teto_dias"]))
        for texto, var, com_moeda in (
            ("Bônus por dia de sequência", self.var_seq_bonus, True),
            ("Teto de dias que contam", self.var_seq_teto, False),
        ):
            linha = ctk.CTkFrame(cartao, fg_color="transparent")
            linha.pack(anchor="w", pady=2)
            ctk.CTkLabel(
                linha, text=texto, width=240, anchor="w",
                image=self.moeda(16) if com_moeda else None, compound="right",
            ).pack(side="left")
            ctk.CTkEntry(linha, textvariable=var, width=80).pack(side="left")
        self.var_seq_tarefa = ctk.BooleanVar(value=bool(seq.get("bonus_tarefa", True)))
        for texto, var, dica in (
            ("Ativar bônus por sequência", self.var_seq_ativa,
             "A sequência sobe 1 dia quando você conclui todas as recorrentes do dia. Bônus = pontos por dia × dias "
             "da sequência (até o teto). Um dia sem concluir todas zera a sequência. Dias sem recorrente agendada "
             "não contam nem quebram."),
            ("Bônus pela sequência de cada recorrente", self.var_seq_tarefa,
             "+10% com 7 dias seguidos, +20% com 30, +30% com 100."),
        ):
            linha = ctk.CTkFrame(cartao, fg_color="transparent")
            linha.pack(anchor="w", pady=(8, 0))
            ctk.CTkSwitch(linha, text=texto, variable=var).pack(side="left")
            self._info_icone(linha, dica)

        ctk.CTkButton(self.subabas_config["Pontos"], text="Salvar", command=self._salvar_config).pack(
            anchor="w", pady=(0, 8)
        )

        # --- aparência ---
        cartao = self._quadro_config(self.subabas_config["Aparência"], "Aparência (aplicada na hora)")
        modo = ctk.CTkFrame(cartao, fg_color="transparent")
        modo.pack(anchor="w", pady=3)
        ctk.CTkLabel(modo, text="Modo", width=140, anchor="w").pack(side="left")
        menu_modo = ctk.CTkOptionMenu(modo, values=list(MODOS.values()), width=120, command=self._mudar_modo)
        menu_modo.set(MODOS[tema["modo"]])
        menu_modo.pack(side="left")
        self.var_cyberpunk = ctk.BooleanVar(value=cyberpunk(tema))
        linha = ctk.CTkFrame(cartao, fg_color="transparent")
        linha.pack(anchor="w", pady=(6, 0))
        ctk.CTkCheckBox(linha, text="Tema Cyberpunk", variable=self.var_cyberpunk,
                        command=self._alternar_cyberpunk).pack(side="left")
        self._info_icone(linha, "Preto, amarelo, ciano e vermelho, cantos cortados e pontos em €$. Com ele ligado, o modo "
                                "é sempre escuro; o fundo e a cor de destaque ficam guardados para quando você desligar.")

        fundo = ctk.CTkFrame(cartao, fg_color="transparent")
        fundo.pack(anchor="w", pady=(6, 3))
        ctk.CTkLabel(fundo, text="Fundo (modo escuro)", width=140, anchor="w").pack(side="left", anchor="n", pady=(8, 0))
        paleta = ctk.CTkFrame(fundo, fg_color="transparent")
        paleta.pack(side="left")
        escolhido = fundo_valido(tema.get("fundo"))
        for coluna, (chave, (nome, _matiz)) in enumerate(FUNDOS.items()):
            ctk.CTkButton(
                paleta, text="✓" if chave == escolhido else "", width=48, height=48, corner_radius=10,
                fg_color=cor_da_amostra(14, chave), hover_color=cor_da_amostra(20, chave),
                border_width=3 if chave == escolhido else 1,
                border_color=tema["cor"] if chave == escolhido else cor_da_amostra(40, chave),
                text_color=tema["cor"], font=ctk.CTkFont(family="Roboto", size=18, weight="bold"),
                command=lambda c=chave: self._mudar_fundo(c),
            ).grid(row=0, column=coluna, padx=3)
            ctk.CTkLabel(
                paleta, text=nome, font=ctk.CTkFont(family="Roboto", size=11),
                text_color=TEXTO if chave == escolhido else ("gray35", "gray70"),
            ).grid(row=1, column=coluna, padx=3, pady=(2, 0))
        if tema["modo"] == "light":
            ctk.CTkLabel(
                cartao, text="O fundo vale quando o modo é Escuro (ou Sistema com o Windows no escuro).",
                text_color="gray", anchor="w",
            ).pack(fill="x", pady=(0, 2))

        cor = ctk.CTkFrame(cartao, fg_color="transparent")
        cor.pack(anchor="w", pady=3)
        ctk.CTkLabel(cor, text="Cor de destaque", width=140, anchor="w").pack(side="left")
        atual = next((n for n, h in CORES.items() if h.lower() == tema["cor"].lower()), "Personalizada")
        menu_cor = ctk.CTkOptionMenu(cor, values=list(CORES), width=120, command=self._mudar_cor_preset)
        menu_cor.set(atual)
        menu_cor.pack(side="left")
        ctk.CTkButton(cor, text="Outra cor…", width=110, command=self._escolher_cor).pack(side="left", padx=8)

        banner = ctk.CTkFrame(cartao, fg_color="transparent")
        banner.pack(anchor="w", pady=3)
        ctk.CTkLabel(banner, text="Imagem do cabeçalho", width=140, anchor="w").pack(side="left")
        ctk.CTkButton(banner, text="Escolher imagem…", width=140, command=self._escolher_banner).pack(side="left")
        ctk.CTkButton(
            banner, text="Remover", width=90, fg_color="transparent", border_width=1,
            text_color=TEXTO, command=self._remover_banner,
            state="normal" if tema.get("banner") else "disabled",
        ).pack(side="left", padx=8)

        if suavizacao_de_fontes_ativa() is False:
            linha = ctk.CTkFrame(cartao, fg_color="transparent")
            linha.pack(anchor="w", pady=(10, 2))
            ctk.CTkLabel(linha, text="Textos serrilhados? A suavização de fontes do Windows está desligada.",
                         text_color=("#a35a00", "#f0a64a")).pack(side="left")
            self._info_icone(linha, "Para ligar: tecle Win+R, digite SystemPropertiesPerformance, marque \"Suavizar bordas "
                                    "das fontes da tela\" em Efeitos Visuais e clique em Aplicar. Depois feche e abra "
                                    "este programa.")

        posicao = ctk.CTkFrame(cartao, fg_color="transparent")
        posicao.pack(anchor="w", pady=(8, 3))
        ctk.CTkLabel(posicao, text="Menu principal", width=140, anchor="w").pack(side="left")
        menu_posicao = ctk.CTkOptionMenu(posicao, values=["À esquerda", "Em cima"], width=120,
                                         command=self._mudar_posicao_menu)
        menu_posicao.set("À esquerda" if self._menu_na_lateral() else "Em cima")
        menu_posicao.pack(side="left")

        self.var_compacto = ctk.BooleanVar(value=self._compacto())
        linha = ctk.CTkFrame(cartao, fg_color="transparent")
        linha.pack(anchor="w", pady=(10, 3))
        ctk.CTkCheckBox(linha, text="Modo compacto na lista de tarefas", variable=self.var_compacto,
                        command=self._alternar_compacto).pack(side="left")
        self._info_icone(linha, "Linhas mais baixas: cabem mais tarefas na tela.")
        ctk.CTkButton(cartao, text="Organizar abas…", command=self._janela_abas).pack(anchor="w", pady=(10, 0))

        # --- levar dados entre aparelhos, por arquivo ---
        cartao = self._quadro_config(self.subabas_config["Dados"], "Levar dados entre o PC e o celular", (
            "A cópia é um arquivo .zip com seus dados e as fotos das recompensas. Para juntar, escolha o arquivo salvo "
            "no outro aparelho: os registros de pontos dos dois lados se somam. Antes de juntar, o programa guarda "
            "uma cópia de segurança."))
        linha_pacote = ctk.CTkFrame(cartao, fg_color="transparent")
        linha_pacote.pack(anchor="w")
        ctk.CTkButton(linha_pacote, text="Salvar cópia…", command=self._exportar_pacote).pack(side="left")
        ctk.CTkButton(
            linha_pacote, text="Juntar arquivo…", fg_color="transparent", border_width=1,
            text_color=TEXTO, command=self._importar_pacote,
        ).pack(side="left", padx=8)

        # --- cópias de segurança e restauração ---
        cartao = self._quadro_config(self.subabas_config["Dados"], "Cópias de segurança", (
            "O programa guarda uma cópia por dia e outra antes de sincronizar: ficam as 5 mais recentes ao todo. "
            "As cópias manuais são contadas à parte. Ao restaurar, os dados atuais são guardados antes; tema e "
            "ordem das abas deste aparelho não mudam."))
        copias = self.dados.listar_backups()
        resumo = (f"Última cópia: {copias[0]['quando']:%d/%m/%Y %H:%M} · {len(copias)} guardada{'s' if len(copias) > 1 else ''}"
                  if copias else "Nenhuma cópia encontrada ainda.")
        ctk.CTkLabel(cartao, text=resumo, anchor="w").pack(fill="x", pady=(0, 8))
        linha_backup = ctk.CTkFrame(cartao, fg_color="transparent")
        linha_backup.pack(anchor="w")
        ctk.CTkButton(linha_backup, text="Fazer cópia agora", command=self._fazer_backup_agora).pack(side="left")
        ctk.CTkButton(
            linha_backup, text="Restaurar…", fg_color="transparent", border_width=1, text_color=TEXTO,
            command=self._janela_copias, state="normal" if copias else "disabled",
        ).pack(side="left", padx=8)
        if hasattr(os, "startfile"):
            ctk.CTkButton(
                linha_backup, text="Abrir pasta", fg_color="transparent", border_width=1,
                text_color=TEXTO, command=lambda: os.startfile(self.dados.pasta),
            ).pack(side="left")

        # --- sincronização automática pela rede local ---
        cartao = self._quadro_config(self.subabas_config["Sincronização"], "Sincronização por Wi-Fi",
                              "Os dois aparelhos precisam estar na mesma rede Wi-Fi e este programa precisa estar rodando. "
                              f"Se o celular não conectar, libere o programa no Firewall do Windows (porta {PORTA_SINC}).")
        estado_wifi = "Servidor ativo." if self._wifi_server else (
            f"Servidor indisponível, o celular não vai conseguir sincronizar. {self._wifi_erro}")
        ctk.CTkLabel(cartao, anchor="w", justify="left", wraplength=700, text=estado_wifi,
                     text_color=("gray20", "gray80") if self._wifi_server else ("#a33", "#e88")).pack(fill="x")
        self._montar_caixa_pareamento(cartao)
        ctk.CTkLabel(cartao, anchor="w", textvariable=self._var_contato, text_color="gray").pack(fill="x")
        if bandeja.disponivel():
            cartao = self._quadro_config(self.subabas_config["Sincronização"], "Segundo plano",
                                  "Assim o celular sincroniza sempre que o PC estiver ligado, sem você abrir o programa. "
                                  "Para encerrar de verdade, use Sair no menu do ícone da bandeja.")
            self.var_bandeja = ctk.BooleanVar(value=bool(self._wifi_cfg.get("bandeja")))
            ctk.CTkCheckBox(
                cartao, text="Continuar rodando ao fechar a janela (ícone na bandeja do Windows)",
                variable=self.var_bandeja, command=self._alternar_bandeja,
            ).pack(anchor="w", pady=(0, 6))
            possivel = bandeja.inicio_automatico_possivel()
            self.var_autostart = ctk.BooleanVar(value=bandeja.inicio_automatico_ativo())
            ctk.CTkCheckBox(
                cartao, text="Iniciar com o Windows, já escondido na bandeja" + ("" if possivel else " (só no .exe)"),
                variable=self.var_autostart, command=self._alternar_autostart,
                state="normal" if possivel else "disabled",
            ).pack(anchor="w")

        # --- sistema ---
        cartao = self._quadro_config(self.subabas_config["Sistema"], "Lembretes e som")
        self._montar_lembrete(cartao)
        self._montar_extras_pc(cartao)
        cartao = self._quadro_config(self.subabas_config["Sistema"], "Atualização do programa",
                              "Ao instalar, o programa fecha, troca os arquivos e abre de novo; seus dados não são "
                              "tocados. O programa também confere sozinho uma vez por dia.")
        self._montar_atualizacao(cartao)
        ctk.CTkLabel(self.subabas_config["Sistema"], text=f"{TITULO} · versão {VERSAO}", text_color="gray",
                     anchor="w").pack(fill="x")
        self._mostrar_subaba(getattr(self, "_subaba_config", SUBABAS[0]))

    def _mostrar_subaba(self, nome):
        self._subaba_config = nome
        for outro, quadro in self.subabas_config.items():
            quadro.pack_forget()
            ativa = outro == nome
            self.botoes_subaba[outro].configure(fg_color=self._cor_subaba if ativa else "transparent",
                                                text_color=self._texto_subaba if ativa else TEXTO)
        self.subabas_config[nome].pack(fill="x", padx=(0, 8))
        canvas = getattr(self._rolagem_config, "_parent_canvas", None)
        if canvas is not None:
            canvas.yview_moveto(0)

    def _quadro_config(self, pai, titulo, dica=None):
        """Quadro com título (e o ⓘ com a explicação, se houver); devolve a área do conteúdo."""
        caixa = ctk.CTkFrame(pai, corner_radius=8, fg_color=("gray92", "gray22"))
        caixa.pack(fill="x", pady=(0, 10))
        topo = ctk.CTkFrame(caixa, fg_color="transparent")
        topo.pack(anchor="w", padx=16, pady=(10, 6))
        ctk.CTkLabel(topo, text=titulo, font=ctk.CTkFont(family="Roboto", size=15, weight="bold")).pack(side="left")
        if dica:
            self._info_icone(topo, dica)
        corpo = ctk.CTkFrame(caixa, fg_color="transparent")
        corpo.pack(fill="x", padx=16, pady=(0, 12))
        return corpo

    def _info_icone(self, pai, dica):
        rotulo = ctk.CTkLabel(pai, text="", image=self.icone_glifo("ⓘ", tam=18), width=22, cursor="question_arrow")
        rotulo.pack(side="left", padx=(8, 0))
        Dica(rotulo, dica)

    def _janela_simples(self, titulo):
        janela = ctk.CTkToplevel(self)
        janela.title(titulo)
        janela.transient(self)
        janela.bind("<Escape>", lambda e: janela.destroy())
        corpo = ctk.CTkFrame(janela, fg_color="transparent")
        corpo.pack(padx=18, pady=16)
        return janela, corpo

    def _janela_copias(self):
        janela, corpo = self._janela_simples("Restaurar uma cópia")
        copias = self.dados.listar_backups()
        for item in copias[:12]:
            linha = ctk.CTkFrame(corpo, fg_color="transparent")
            linha.pack(anchor="w", pady=2)
            ctk.CTkLabel(
                linha, width=400, anchor="w",
                text=f"{item['quando']:%d/%m/%Y %H:%M} · {item['tipo']} · {backups.tamanho_legivel(item['tamanho'])}",
            ).pack(side="left")
            ctk.CTkButton(
                linha, text="Restaurar…", width=96,
                command=lambda c=item["caminho"], r=item["tipo"], q=item["quando"]: (
                    janela.destroy(), self._restaurar_backup(c, r, q)),
            ).pack(side="left", padx=6)
        if len(copias) > 12:
            ctk.CTkLabel(corpo, text_color="gray",
                         text=f"Mostrando as 12 mais recentes de {len(copias)}; as outras estão na pasta.").pack(anchor="w")
        return janela

    def _janela_abas(self):
        """Ordem e visibilidade das abas, numa janela própria."""
        janela, corpo = self._janela_simples("Organizar abas")
        self.janela_abas = janela
        cfg = self.dados.d["config"]
        ordem, ocultas = cfg["ordem_abas"], cfg["abas_ocultas"]
        for i, nome in enumerate(ordem):
            linha = ctk.CTkFrame(corpo, fg_color="transparent")
            linha.pack(anchor="w", pady=2)
            ctk.CTkLabel(linha, text=f" {i + 1}. {nome}", width=190, anchor="w",
                         image=self.icone_aba(nome, 20), compound="left").pack(side="left")
            for simbolo, passo, possivel in (("▲", -1, i > 0), ("▼", +1, i < len(ordem) - 1)):
                ctk.CTkButton(linha, text=simbolo, width=34, state="normal" if possivel else "disabled",
                              command=lambda n=nome, p=passo: self._mover_aba(n, p)).pack(side="left", padx=2)
            sw = ctk.CTkSwitch(linha, text="Visível", width=90, command=lambda n=nome: self._alternar_aba_visivel(n))
            sw.pack(side="left", padx=(14, 0))
            if nome not in ocultas:
                sw.select()
            if nome == "Configurações":
                sw.configure(state="disabled")
        ctk.CTkLabel(corpo, text="A aba Configurações não pode ser ocultada.", text_color="gray").pack(anchor="w", pady=(6, 0))
        return janela

    def _reabrir_janela_abas(self):
        """A janela principal é remontada ao mudar as abas: fecha a janelinha antes e abre de novo depois."""
        janela = getattr(self, "janela_abas", None)
        aberta = janela is not None and janela.winfo_exists()
        if aberta:
            janela.destroy()
        self._reconstruir("Configurações")
        if aberta:
            self.after(60, self._janela_abas)

    def _montar_atualizacao(self, pai):
        """Buscar atualização do programa no GitHub."""
        botoes = ctk.CTkFrame(pai, fg_color="transparent")
        botoes.pack(fill="x", pady=(6, 2))
        self.btn_buscar_atualizacao = ctk.CTkButton(botoes, text="Buscar atualização", width=160,
                                                    command=self._buscar_atualizacao)
        self.btn_buscar_atualizacao.pack(side="left")
        self.btn_instalar_atualizacao = ctk.CTkButton(botoes, text="Baixar e instalar", width=160,
                                                      command=self._instalar_atualizacao)
        self.var_atualizacao = ctk.StringVar(value=self._texto_atualizacao)
        ctk.CTkLabel(pai, textvariable=self.var_atualizacao, anchor="w", justify="left", wraplength=700).pack(
            fill="x", pady=(2, 0))
        if self._info_atualizacao:
            self.btn_instalar_atualizacao.configure(text=f"Baixar e instalar {self._info_atualizacao['versao']}")
            self.btn_instalar_atualizacao.pack(side="left", padx=(8, 0))

    def _montar_extras_pc(self, pai):
        """Som ao marcar/resgatar (deste PC)."""
        self.var_som = ctk.BooleanVar(value=bool(self._wifi_cfg.get("som")))
        ctk.CTkCheckBox(pai, text="Som ao marcar tarefas e ao resgatar", variable=self.var_som,
                        command=self._alternar_som).pack(anchor="w", pady=(10, 0))

    def _montar_lembrete(self, pai):
        """Lembrete diário pelo Windows (deste PC; não vai para o celular)."""
        linha = ctk.CTkFrame(pai, fg_color="transparent")
        linha.pack(fill="x", pady=(10, 0))
        self.var_lembrete = ctk.BooleanVar(value=bool(self._wifi_cfg.get("lembrete")))
        ctk.CTkCheckBox(linha, text="Lembrete diário (notificação do Windows) às", variable=self.var_lembrete,
                        command=self._alternar_lembrete).pack(side="left")
        self.menu_hora_lembrete = ctk.CTkOptionMenu(
            linha, width=84, values=[f"{h:02d}:00" for h in lembrete_pc.HORAS], command=self._trocar_hora_lembrete)
        self.menu_hora_lembrete.set(f"{lembrete_pc.hora(self._wifi_cfg):02d}:00")
        self.menu_hora_lembrete.pack(side="left", padx=(6, 0))
        self.var_lembretes_tarefas = ctk.BooleanVar(value=bool(self._wifi_cfg.get("lembretes_tarefas", True)))
        linha_tarefas = ctk.CTkFrame(pai, fg_color="transparent")
        linha_tarefas.pack(anchor="w", pady=(6, 0))
        ctk.CTkCheckBox(linha_tarefas, text="Lembretes das tarefas",
                        variable=self.var_lembretes_tarefas, command=self._alternar_lembretes_tarefas).pack(side="left")
        self._info_icone(linha_tarefas, "Vale para as tarefas com hora própria, definida em Editar tarefa. Avisa quantas "
                                        "recorrentes faltam e se há tarefas aguardando resgate. Com a janela fechada, "
                                        "precisa do ícone na bandeja ligado.")

    def _montar_caixa_pareamento(self, pai):
        """Código de pareamento e endereço do PC em destaque: números grandes, em fonte de largura fixa
        (Roboto Mono), para não se confundirem num parágrafo de texto corrido."""
        token = str(self._wifi_cfg["token"])
        codigo = f"{token[:3]} {token[3:]}" if len(token) == 6 and token.isdigit() else token
        mono = familia_mono()
        caixa = ctk.CTkFrame(pai, corner_radius=8, fg_color=("gray92", "gray22"))  # um pouco mais clara que o painel
        caixa.pack(fill="x", pady=(4, 8))
        legenda = ctk.CTkFont(family="Roboto", size=12)
        ctk.CTkLabel(
            caixa, text="Código de pareamento (digite no celular)", anchor="w", font=legenda, text_color=("gray35", "gray70"),
        ).grid(row=0, column=0, sticky="w", padx=(14, 0), pady=(10, 0))
        self.lbl_codigo_pareamento = ctk.CTkLabel(
            caixa, text=codigo, anchor="w", font=ctk.CTkFont(family=mono, size=26, weight="bold"), text_color=TEXTO,
        )
        self.lbl_codigo_pareamento.grid(row=1, column=0, sticky="w", padx=(14, 0), pady=(0, 8))
        ctk.CTkLabel(
            caixa, text="Endereço do PC (só se o celular não achar sozinho)", anchor="w", font=legenda,
            text_color=("gray35", "gray70"),
        ).grid(row=0, column=2, sticky="w", padx=(40, 14), pady=(10, 0))
        ctk.CTkLabel(
            caixa, text=f"{self._wifi_ip}:{PORTA_SINC}", anchor="w",
            font=ctk.CTkFont(family=mono, size=17, weight="bold"), text_color=TEXTO,
        ).grid(row=1, column=2, sticky="w", padx=(40, 14), pady=(0, 8))
        # ícones à direita do código (o nome de cada um aparece ao passar o mouse)
        botoes = ctk.CTkFrame(caixa, fg_color="transparent")
        botoes.grid(row=1, column=1, sticky="w", padx=(16, 0), pady=(0, 8))
        self.btn_qr_pareamento = self._botao_icone(botoes, "qr", "Mostrar QR code", self._mostrar_qr_pareamento)
        self.btn_novo_codigo = self._botao_icone(botoes, "renovar", "Gerar novo código", self._gerar_novo_codigo)

    def _botao_icone(self, pai, nome, dica, comando):
        imagem = ctk.CTkImage(light_image=desenhar_icone_simples(nome, (35, 35, 35), 78),
                              dark_image=desenhar_icone_simples(nome, (229, 229, 229), 78), size=(26, 26))
        botao = ctk.CTkButton(pai, text="", image=imagem, width=36, height=36, fg_color="transparent",
                              hover_color=("gray80", "gray32"), command=comando)
        botao.pack(side="left", padx=(0, 4))
        Dica(botao, dica)
        return botao

    def _endereco_qr(self):
        """O que o QR code leva: o endereço que abre o app do celular já com o código e o IP deste PC."""
        from urllib.parse import urlencode
        consulta = urlencode({"codigo": str(self._wifi_cfg["token"]), "ip": self._wifi_ip or "", "porta": PORTA_SINC})
        return f"listatarefas://atalho/conectar?{consulta}"

    def _mostrar_qr_pareamento(self):
        """Janela com o QR code do pareamento: aponte a câmera do celular e toque no link que aparece."""
        try:
            import qrcode
        except ImportError:
            avisos.aviso(TITULO, "Falta o pacote qrcode (pip install qrcode).")
            return None
        qr = qrcode.QRCode(border=2, box_size=10, error_correction=qrcode.constants.ERROR_CORRECT_M)
        qr.add_data(self._endereco_qr())
        qr.make(fit=True)
        imagem = qr.make_image(fill_color="black", back_color="white").get_image().convert("RGB")
        janela = ctk.CTkToplevel(self)
        janela.title("Conectar o celular")
        janela.transient(self)
        foto = ctk.CTkImage(light_image=imagem, dark_image=imagem, size=(280, 280))
        ctk.CTkLabel(janela, text="", image=foto).pack(padx=20, pady=(18, 8))
        ctk.CTkLabel(
            janela, wraplength=320, justify="left", anchor="w",
            text="No celular, abra a câmera (ou o Google Lens) e aponte para o código. Toque no link que aparecer: o "
                 "app abre já com o código de pareamento e o endereço deste PC.\n\nSe a câmera não oferecer abrir o "
                 f"link, digite o código {self._formatar_codigo(str(self._wifi_cfg['token']))} em Mais > Dados e "
                 "sincronização.",
        ).pack(padx=20, pady=(0, 10), fill="x")
        ctk.CTkButton(janela, text="Fechar", width=90, command=janela.destroy).pack(pady=(0, 14))
        janela.bind("<Escape>", lambda e: janela.destroy())
        janela._foto = foto
        return janela

    @staticmethod
    def _formatar_codigo(token):
        return f"{token[:3]} {token[3:]}" if len(token) == 6 and token.isdigit() else token

    def _gerar_novo_codigo(self):
        """Troca o código de pareamento (por exemplo, se alguém que não devia o viu). O celular pareado com o
        código antigo para de sincronizar até o novo ser digitado nele."""
        if not avisos.confirmar(
            TITULO,
            "Gerar um novo código de pareamento?\n\n"
            "O celular que já está pareado vai parar de sincronizar até você digitar o código novo nele "
            "(Mais > Dados e sincronização). Os dados não são alterados.",
        ):
            return
        codigo_antigo = self._wifi_cfg.get("token")
        chaves = self._wifi_cfg.get("chaves")
        chaves_antigas = dict(chaves) if isinstance(chaves, dict) else {}
        self._wifi_cfg["token"] = novo_codigo(codigo_antigo)
        if isinstance(chaves, dict):
            chaves.clear()  # código novo: os celulares pareados com o antigo pareiam de novo
        if not salvar_configuracao(self._wifi_cfg_caminho, self._wifi_cfg):
            self._wifi_cfg["token"] = codigo_antigo
            if isinstance(chaves, dict):
                chaves.update(chaves_antigas)
            avisos.aviso(TITULO, "Não consegui gravar o novo código; o código anterior continua valendo.")
            return
        if self._wifi_server:
            self._wifi_server.definir_token(self._wifi_cfg["token"])
        self.lbl_codigo_pareamento.configure(text=self._formatar_codigo(str(self._wifi_cfg["token"])))
        avisos.info(TITULO, "Novo código gerado. Digite-o no celular para voltar a sincronizar.")

    def _salvar_config(self):
        novos = {t: {} for t in TIPOS}
        try:
            for (tipo, dif), var in self.vars_pontos.items():
                valor = int(var.get().strip())
                if valor < 0:
                    raise ValueError
                novos[tipo][dif] = valor
        except ValueError:
            avisos.aviso(TITULO, "Use apenas números inteiros (0 ou mais).")
            return
        try:
            bonus = int(self.var_seq_bonus.get().strip())
            teto = int(self.var_seq_teto.get().strip())
            if bonus < 0 or teto < 1:
                raise ValueError
        except ValueError:
            avisos.aviso(TITULO, "Bônus: número inteiro (0 ou mais). Teto de dias: inteiro (1 ou mais).")
            return
        taxa = parse_reais(self.var_taxa.get())
        if not taxa:
            avisos.aviso(TITULO, "Informe o valor do ponto em reais (por exemplo, 0,10).")
            return
        inicio = DIAS_SEMANA.index(self.menu_inicio.get())
        self.dados.salvar_config(
            novos, inicio,
            {"ativa": bool(self.var_seq_ativa.get()), "bonus_por_dia": bonus, "teto_dias": teto,
             "bonus_tarefa": bool(self.var_seq_tarefa.get())},
            taxa,
        )
        self.dados.verificar_resets()
        self.atualizar()
        avisos.info(TITULO, "Configurações salvas.")

    def _exportar_pacote(self):
        caminho = filedialog.asksaveasfilename(
            title="Salvar cópia dos dados", defaultextension=".zip", initialfile=pacote.NOME_PADRAO,
            filetypes=[("Pacote de dados", "*.zip")],
        )
        if not caminho:
            return
        try:
            with open(caminho, "wb") as f:
                f.write(pacote.criar_pacote(self.dados))
        except OSError as erro:
            avisos.aviso(TITULO, f"Não consegui salvar a cópia: {erro}")
            return
        avisos.info(TITULO, "Cópia salva.")

    def _importar_pacote(self):
        caminho = filedialog.askopenfilename(
            title="Escolha o arquivo de dados do outro aparelho",
            filetypes=[("Pacote de dados", "*.zip *.json"), ("Todos os arquivos", "*.*")],
        )
        if not caminho:
            return
        try:
            with open(caminho, "rb") as f:
                resumo = pacote.juntar_em(self.dados, f.read())
        except Exception as erro:
            avisos.aviso(TITULO, f"Não consegui usar esse arquivo: {erro}")
            return
        avisos.info(TITULO, resumo)
        self._reconstruir("Configurações")

    def _fazer_backup_agora(self):
        try:
            destino = self.dados.backup_manual()
        except OSError as erro:
            avisos.aviso(TITULO, f"Não consegui salvar a cópia: {erro}")
            return
        avisos.info(TITULO, f"Cópia guardada: {os.path.basename(destino)}")
        self._reconstruir("Configurações")

    def _restaurar_backup(self, caminho, rotulo, quando):
        if not avisos.confirmar(
            TITULO,
            f"Restaurar a cópia de {quando:%d/%m/%Y %H:%M} ({rotulo})?\n\n"
            "Os dados atuais (tarefas, recompensas e pontos) serão trocados pelos da cópia. Antes disso, o programa "
            "guarda uma cópia dos dados atuais, então dá para voltar atrás.\n\n"
            "Atenção: se o celular tem dados mais novos, a próxima sincronização traz de volta o que a cópia não "
            "tem. Para voltar mesmo no tempo, restaure também no celular, ou sincronize antes de restaurar.",
        ):
            return
        ok, msg = self.dados.restaurar_backup(caminho)
        if not ok:
            avisos.aviso(TITULO, msg)
            return
        avisos.info(TITULO, msg)
        self._reconstruir("Configurações")

    def _mudar_posicao_menu(self, rotulo):
        """Troca o menu principal de lugar (esquerda/topo) e reconstrói a janela na mesma aba."""
        self._wifi_cfg["menu"] = "esquerda" if rotulo == "À esquerda" else "topo"
        salvar_configuracao(self._wifi_cfg_caminho, self._wifi_cfg)
        self._reconstruir("Configurações")

    def _mudar_modo(self, rotulo):
        self.dados.definir_tema(modo=chave_por_rotulo(MODOS, rotulo))
        self._reconstruir("Configurações")

    def _alternar_cyberpunk(self):
        self.dados.definir_tema(estilo=CYBERPUNK if self.var_cyberpunk.get() else None)
        self._reconstruir("Configurações")

    def _mudar_fundo(self, chave):
        self.dados.definir_tema(fundo=fundo_valido(chave))
        self._reconstruir("Configurações")

    def _mudar_cor_preset(self, nome):
        self.dados.definir_tema(cor=CORES[nome])
        self._reconstruir("Configurações")

    def _escolher_cor(self):
        _, hexa = colorchooser.askcolor(color=self.dados.d["config"]["tema"]["cor"], title="Cor de destaque")
        if hexa:
            self.dados.definir_tema(cor=hexa)
            self._reconstruir("Configurações")

    def _escolher_banner(self):
        caminho = filedialog.askopenfilename(title="Imagem do cabeçalho", filetypes=FILTRO_IMAGENS)
        if not caminho:
            return
        try:
            self.dados.definir_banner(caminho)
        except Exception:
            logging.exception("Não foi possível definir o cabeçalho com a imagem %s", caminho)
            avisos.aviso(TITULO, "Não foi possível abrir essa imagem.")
            return
        self._reconstruir("Configurações")

    def _remover_banner(self):
        self.dados.remover_banner()
        self._reconstruir("Configurações")

    def _alternar_aba_visivel(self, nome):
        self.dados.alternar_aba_oculta(nome)
        self._reabrir_janela_abas()

    def _mover_aba(self, nome, delta):
        self.dados.mover_aba(nome, delta)
        self._reabrir_janela_abas()
