"""ConfiguracoesMixin: métodos da interface separados por responsabilidade."""

import atalho_global
import atualizador_pc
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
    TITULO,
)
from versao import VERSAO_PC as VERSAO

import backups
from fontes_app import familia_mono
from wifi_sync import PORTA as PORTA_SINC, novo_codigo, salvar_configuracao


class ConfiguracoesMixin:
    def _montar_aba_config(self, aba):
        cfg = self.dados.d["config"]
        tema = cfg["tema"]
        rolagem = ctk.CTkScrollableFrame(aba, fg_color="transparent")
        rolagem.pack(fill="both", expand=True)

        # --- pontos ---
        self._titulo(rolagem, "Pontos por dificuldade", primeiro=True, moeda=True)
        grade = ctk.CTkFrame(rolagem, fg_color="transparent")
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

        semana = ctk.CTkFrame(rolagem, fg_color="transparent")
        semana.pack(anchor="w", pady=(14, 0))
        ctk.CTkLabel(semana, text="A semana começa na").pack(side="left", padx=(0, 10))
        self.menu_inicio = ctk.CTkOptionMenu(semana, values=DIAS_SEMANA, width=120)
        self.menu_inicio.set(DIAS_SEMANA[cfg["inicio_semana"]])
        self.menu_inicio.pack(side="left")

        # --- valor do ponto em reais ---
        self._titulo(rolagem, "Valor do ponto em reais")
        taxa = ctk.CTkFrame(rolagem, fg_color="transparent")
        taxa.pack(anchor="w")
        ctk.CTkLabel(taxa, text="1 ponto vale R$", image=self.moeda(16), compound="left").pack(side="left", padx=(0, 8))
        self.var_taxa = ctk.StringVar(value=fmt_num(cfg["taxa_ponto"]))
        ctk.CTkEntry(taxa, textvariable=self.var_taxa, width=80).pack(side="left")
        ctk.CTkLabel(
            rolagem, anchor="w", justify="left", wraplength=640, text_color="gray",
            text=(
                "Recompensas cadastradas com preço em R$ acompanham este valor: se você mudar a taxa, "
                "o custo em pontos delas é recalculado sozinho."
            ),
        ).pack(fill="x", pady=(6, 0))

        # --- bônus por sequência ---
        self._titulo(rolagem, "Bônus por sequência de dias")
        seq = cfg["sequencia"]
        self.var_seq_ativa = ctk.BooleanVar(value=seq["ativa"])
        ctk.CTkSwitch(rolagem, text="Ativar bônus por sequência", variable=self.var_seq_ativa).pack(
            anchor="w", pady=(0, 6)
        )
        self.var_seq_bonus = ctk.StringVar(value=str(seq["bonus_por_dia"]))
        self.var_seq_teto = ctk.StringVar(value=str(seq["teto_dias"]))
        for texto, var, com_moeda in (
            ("Bônus por dia de sequência", self.var_seq_bonus, True),
            ("Teto de dias que contam", self.var_seq_teto, False),
        ):
            linha = ctk.CTkFrame(rolagem, fg_color="transparent")
            linha.pack(anchor="w", pady=2)
            ctk.CTkLabel(
                linha, text=texto, width=240, anchor="w",
                image=self.moeda(16) if com_moeda else None, compound="right",
            ).pack(side="left")
            ctk.CTkEntry(linha, textvariable=var, width=80).pack(side="left")
        ctk.CTkLabel(
            rolagem, anchor="w", justify="left", wraplength=640, text_color="gray",
            text=(
                "A sequência sobe 1 dia quando você conclui todas as recorrentes do dia. "
                "Bônus = pontos por dia × dias da sequência (até o teto). "
                "Passou um dia sem concluir todas as recorrentes, a sequência volta a zero. "
                "Dias em que nenhuma recorrente está agendada não contam nem quebram a sequência."
            ),
        ).pack(fill="x", pady=(6, 0))
        self.var_seq_tarefa = ctk.BooleanVar(value=bool(seq.get("bonus_tarefa", True)))
        ctk.CTkSwitch(rolagem, text="Bônus pela sequência de cada recorrente (+10% com 7 dias seguidos, +20% com 30, "
                                    "+30% com 100)", variable=self.var_seq_tarefa).pack(anchor="w", pady=(6, 6))

        ctk.CTkButton(rolagem, text="Salvar pontos, valor do ponto e bônus", command=self._salvar_config).pack(
            anchor="w", pady=(14, 4)
        )
        ctk.CTkLabel(
            rolagem, text="Mudar os valores afeta só as próximas conclusões; o que já foi ganho não muda.",
            text_color="gray", anchor="w",
        ).pack(fill="x")

        # --- aparência ---
        self._titulo(rolagem, "Aparência (aplicada na hora)")
        modo = ctk.CTkFrame(rolagem, fg_color="transparent")
        modo.pack(anchor="w", pady=3)
        ctk.CTkLabel(modo, text="Modo", width=140, anchor="w").pack(side="left")
        menu_modo = ctk.CTkOptionMenu(modo, values=list(MODOS.values()), width=120, command=self._mudar_modo)
        menu_modo.set(MODOS[tema["modo"]])
        menu_modo.pack(side="left")
        self.var_cyberpunk = ctk.BooleanVar(value=cyberpunk(tema))
        ctk.CTkCheckBox(
            rolagem, text="Tema Cyberpunk (preto, amarelo, ciano e vermelho; cantos cortados, pontos em €$)",
            variable=self.var_cyberpunk, command=self._alternar_cyberpunk,
        ).pack(anchor="w", pady=(6, 0))
        if cyberpunk(tema):
            ctk.CTkLabel(
                rolagem, text="Com o Cyberpunk ligado, o modo é sempre escuro e o fundo e a cor de destaque abaixo "
                              "ficam guardados para quando você desligar.",
                text_color="gray", anchor="w", justify="left", wraplength=700,
            ).pack(fill="x", pady=(2, 2))

        fundo = ctk.CTkFrame(rolagem, fg_color="transparent")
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
                rolagem, text="O fundo vale quando o modo é Escuro (ou Sistema com o Windows no escuro).",
                text_color="gray", anchor="w",
            ).pack(fill="x", pady=(0, 2))

        cor = ctk.CTkFrame(rolagem, fg_color="transparent")
        cor.pack(anchor="w", pady=3)
        ctk.CTkLabel(cor, text="Cor de destaque", width=140, anchor="w").pack(side="left")
        atual = next((n for n, h in CORES.items() if h.lower() == tema["cor"].lower()), "Personalizada")
        menu_cor = ctk.CTkOptionMenu(cor, values=list(CORES), width=120, command=self._mudar_cor_preset)
        menu_cor.set(atual)
        menu_cor.pack(side="left")
        ctk.CTkButton(cor, text="Outra cor…", width=110, command=self._escolher_cor).pack(side="left", padx=8)

        banner = ctk.CTkFrame(rolagem, fg_color="transparent")
        banner.pack(anchor="w", pady=3)
        ctk.CTkLabel(banner, text="Imagem do cabeçalho", width=140, anchor="w").pack(side="left")
        ctk.CTkButton(banner, text="Escolher imagem…", width=140, command=self._escolher_banner).pack(side="left")
        ctk.CTkButton(
            banner, text="Remover", width=90, fg_color="transparent", border_width=1,
            text_color=TEXTO, command=self._remover_banner,
            state="normal" if tema.get("banner") else "disabled",
        ).pack(side="left", padx=8)

        if suavizacao_de_fontes_ativa() is False:
            ctk.CTkLabel(
                rolagem, anchor="w", justify="left", wraplength=700, text_color=("#a35a00", "#f0a64a"),
                text="Textos e bordas serrilhados? O Windows está com \"Suavizar bordas das fontes da tela\" desligado, e "
                     "o programa desenha os textos e os cantos arredondados com ele. Para ligar: tecle Win+R, digite "
                     "SystemPropertiesPerformance, marque \"Suavizar bordas das fontes da tela\" em Efeitos Visuais e "
                     "clique em Aplicar (vale para o Windows todo; depois feche e abra este programa).",
            ).pack(fill="x", pady=(10, 2))

        posicao = ctk.CTkFrame(rolagem, fg_color="transparent")
        posicao.pack(anchor="w", pady=(8, 3))
        ctk.CTkLabel(posicao, text="Menu principal", width=140, anchor="w").pack(side="left")
        menu_posicao = ctk.CTkOptionMenu(posicao, values=["À esquerda", "Em cima"], width=120,
                                         command=self._mudar_posicao_menu)
        menu_posicao.set("À esquerda" if self._menu_na_lateral() else "Em cima")
        menu_posicao.pack(side="left")

        self.var_compacto = ctk.BooleanVar(value=self._compacto())
        ctk.CTkCheckBox(
            rolagem, text="Modo compacto na lista de tarefas (linhas mais baixas, cabem mais tarefas na tela)",
            variable=self.var_compacto, command=self._alternar_compacto,
        ).pack(anchor="w", pady=(10, 3))

        # --- ordem e visibilidade das abas ---
        self._titulo(rolagem, "Ordem e visibilidade das abas")
        ordem = cfg["ordem_abas"]
        ocultas = cfg["abas_ocultas"]
        for i, nome in enumerate(ordem):
            linha = ctk.CTkFrame(rolagem, fg_color="transparent")
            linha.pack(anchor="w", pady=2)
            ctk.CTkLabel(
                linha, text=f" {i + 1}. {nome}", width=190, anchor="w",
                image=self.icone_aba(nome, 20), compound="left",
            ).pack(side="left")
            ctk.CTkButton(
                linha, text="▲", width=34, state="normal" if i > 0 else "disabled",
                command=lambda n=nome: self._mover_aba(n, -1),
            ).pack(side="left", padx=2)
            ctk.CTkButton(
                linha, text="▼", width=34, state="normal" if i < len(ordem) - 1 else "disabled",
                command=lambda n=nome: self._mover_aba(n, +1),
            ).pack(side="left", padx=2)
            sw = ctk.CTkSwitch(
                linha, text="Visível", width=90, command=lambda n=nome: self._alternar_aba_visivel(n)
            )
            sw.pack(side="left", padx=(14, 0))
            if nome not in ocultas:
                sw.select()
            if nome == "Configurações":
                sw.configure(state="disabled")
        ctk.CTkLabel(
            rolagem, text="A aba Configurações não pode ser ocultada.", text_color="gray", anchor="w"
        ).pack(fill="x", pady=(6, 0))
        # --- levar dados entre aparelhos, por arquivo ---
        self._titulo(rolagem, "Levar dados entre o PC e o celular (por arquivo)")
        linha_pacote = ctk.CTkFrame(rolagem, fg_color="transparent")
        linha_pacote.pack(anchor="w")
        ctk.CTkButton(linha_pacote, text="Salvar cópia dos dados…", command=self._exportar_pacote).pack(side="left")
        ctk.CTkButton(
            linha_pacote, text="Juntar com dados de outro aparelho…", fg_color="transparent", border_width=1,
            text_color=TEXTO, command=self._importar_pacote,
        ).pack(side="left", padx=8)
        ctk.CTkLabel(
            rolagem, anchor="w", justify="left", wraplength=640, text_color="gray",
            text=(
                "A cópia é um arquivo .zip com seus dados e as fotos das recompensas. Para juntar, escolha o arquivo "
                "salvo no outro aparelho: os registros de pontos dos dois lados se somam, sem perder nada. "
                "Antes de juntar, o programa guarda uma cópia de segurança (dados.antes-de-juntar.json)."
            ),
        ).pack(fill="x", pady=(6, 0))

        # --- cópias de segurança e restauração ---
        self._titulo(rolagem, "Cópias de segurança")
        ctk.CTkLabel(
            rolagem, anchor="w", justify="left", wraplength=700, text_color="gray",
            text=(
                "O programa guarda sozinho uma cópia completa por dia (as 5 mais recentes) e outra antes de aplicar "
                "uma sincronização. Se algo der errado, restaure uma delas: os dados atuais são guardados antes, "
                "então dá para desfazer. Tema e ordem das abas deste aparelho não mudam."
            ),
        ).pack(fill="x", pady=(0, 6))
        linha_backup = ctk.CTkFrame(rolagem, fg_color="transparent")
        linha_backup.pack(anchor="w", pady=(0, 6))
        ctk.CTkButton(linha_backup, text="Fazer uma cópia agora", command=self._fazer_backup_agora).pack(side="left")
        if hasattr(os, "startfile"):
            ctk.CTkButton(
                linha_backup, text="Abrir a pasta das cópias", fg_color="transparent", border_width=1,
                text_color=TEXTO, command=lambda: os.startfile(self.dados.pasta),
            ).pack(side="left", padx=8)
        copias = self.dados.listar_backups()
        if not copias:
            ctk.CTkLabel(rolagem, text="Nenhuma cópia encontrada ainda.", text_color="gray", anchor="w").pack(fill="x")
        for item in copias[:12]:
            linha_copia = ctk.CTkFrame(rolagem, fg_color="transparent")
            linha_copia.pack(anchor="w", pady=1)
            ctk.CTkLabel(
                linha_copia, width=470, anchor="w",
                text=f"{item['quando']:%d/%m/%Y %H:%M} · {item['tipo']} · {backups.tamanho_legivel(item['tamanho'])}",
            ).pack(side="left")
            ctk.CTkButton(
                linha_copia, text="Restaurar…", width=96, fg_color="transparent", border_width=1, text_color=TEXTO,
                command=lambda c=item["caminho"], r=item["tipo"], q=item["quando"]: self._restaurar_backup(c, r, q),
            ).pack(side="left", padx=6)
        if len(copias) > 12:
            ctk.CTkLabel(
                rolagem, anchor="w", text_color="gray",
                text=f"(mostrando as 12 mais recentes de {len(copias)}; as outras estão na pasta das cópias)",
            ).pack(fill="x", pady=(2, 0))

        # --- sincronização automática pela rede local ---
        self._titulo(rolagem, "Sincronização automática por Wi-Fi")
        if self._wifi_server:
            estado_wifi = "Servidor ativo. Os dois aparelhos precisam estar na mesma rede Wi-Fi e este programa precisa estar rodando."
        else:
            estado_wifi = f"Servidor indisponível, o celular não vai conseguir sincronizar. {self._wifi_erro}"
        ctk.CTkLabel(rolagem, anchor="w", justify="left", wraplength=700, text=estado_wifi,
                     text_color=("gray20", "gray80") if self._wifi_server else ("#a33", "#e88")).pack(fill="x", pady=(0, 2))
        self._montar_caixa_pareamento(rolagem)
        ctk.CTkLabel(rolagem, anchor="w", justify="left", wraplength=700, text=(
            "No celular, abra Mais > Dados e sincronização e informe o código; o celular procura o PC sozinho, "
            "mesmo que o IP mude. O celular continua funcionando offline; sincroniza quando o PC estiver acessível. "
            f"Se o celular não conseguir conectar, o Firewall do Windows pode estar bloqueando a porta {PORTA_SINC}: "
            "na primeira vez o Windows pergunta se este programa pode acessar a rede, e é preciso clicar em "
            "\"Permitir acesso\" para redes privadas. Se você recusou, abra \"Firewall e proteção de rede\" > "
            "\"Permitir um aplicativo pelo firewall\" e marque este programa (ou o Python) em \"Privada\"."
        ), text_color=("gray20", "gray80")).pack(fill="x", pady=(0, 4))
        ctk.CTkLabel(rolagem, anchor="w", textvariable=self._var_contato, text_color="gray").pack(fill="x", pady=(0, 8))
        if bandeja.disponivel():
            self.var_bandeja = ctk.BooleanVar(value=bool(self._wifi_cfg.get("bandeja")))
            ctk.CTkCheckBox(
                rolagem, text="Continuar rodando ao fechar a janela (ícone na bandeja do Windows)",
                variable=self.var_bandeja, command=self._alternar_bandeja,
            ).pack(anchor="w", pady=(0, 6))
            possivel = bandeja.inicio_automatico_possivel()
            self.var_autostart = ctk.BooleanVar(value=bandeja.inicio_automatico_ativo())
            ctk.CTkCheckBox(
                rolagem, text="Iniciar com o Windows, já escondido na bandeja" + ("" if possivel else " (só no .exe)"),
                variable=self.var_autostart, command=self._alternar_autostart,
                state="normal" if possivel else "disabled",
            ).pack(anchor="w", pady=(0, 6))
            ctk.CTkLabel(
                rolagem, anchor="w", justify="left", wraplength=700, text_color="gray",
                text="Assim o celular consegue sincronizar sempre que o PC estiver ligado, sem você abrir o programa. "
                     "Para encerrar de verdade, use Sair no menu do ícone da bandeja.",
            ).pack(fill="x", pady=(0, 4))

        self._montar_lembrete(rolagem)
        self._montar_extras_pc(rolagem)
        self._montar_atualizacao(rolagem)

        ctk.CTkLabel(rolagem, text=f"{TITULO} · versão {VERSAO}", text_color="gray", anchor="w").pack(
            fill="x", pady=(22, 0)
        )

    def _montar_atualizacao(self, pai):
        """Buscar atualização do programa no GitHub (repositório privado: token só de leitura, como no celular)."""
        cfg = self._atualizacao_cfg
        ctk.CTkLabel(pai, text="Atualização do programa", anchor="w",
                     font=ctk.CTkFont(family="Roboto", size=15, weight="bold")).pack(fill="x", pady=(18, 4))
        grade = ctk.CTkFrame(pai, fg_color="transparent")
        grade.pack(fill="x")
        ctk.CTkLabel(grade, text="Repositório", anchor="w").grid(row=0, column=0, sticky="w", padx=(0, 8), pady=2)
        self.ent_atu_repo = ctk.CTkEntry(grade, width=360)
        self.ent_atu_repo.insert(0, cfg.get("repo") or atualizador_pc.REPO_PADRAO)
        self.ent_atu_repo.grid(row=0, column=1, sticky="w", pady=2)
        ctk.CTkLabel(grade, text="Token (só leitura)", anchor="w").grid(row=1, column=0, sticky="w", padx=(0, 8), pady=2)
        self.ent_atu_token = ctk.CTkEntry(grade, width=360, show="•")
        self.ent_atu_token.insert(0, cfg.get("token", ""))
        self.ent_atu_token.grid(row=1, column=1, sticky="w", pady=2)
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
        ctk.CTkLabel(
            pai, anchor="w", justify="left", wraplength=700, text_color="gray",
            text="O token é o mesmo tipo do celular: em GitHub > Settings > Developer settings > Fine-grained tokens, "
                 "um token só deste repositório com Contents: somente leitura (pode usar o mesmo do celular). "
                 "Ao instalar, o programa fecha, troca os arquivos e abre de novo; seus dados não são tocados. "
                 "Com o token salvo, o programa confere sozinho uma vez por dia.",
        ).pack(fill="x", pady=(2, 4))

    def _montar_extras_pc(self, pai):
        """Som ao marcar/resgatar e o atalho global Ctrl+Alt+T (deste PC)."""
        self.var_som = ctk.BooleanVar(value=bool(self._wifi_cfg.get("som")))
        ctk.CTkCheckBox(pai, text="Som ao marcar tarefas e ao resgatar", variable=self.var_som,
                        command=self._alternar_som).pack(anchor="w", pady=(10, 0))
        if atalho_global.disponivel() or os.environ.get("LT_TESTES_ATALHO"):
            self.var_atalho_global = ctk.BooleanVar(value=self._atalho_global is not None)
            ctk.CTkCheckBox(pai, text=f"Atalho global {atalho_global.TECLAS}: abre a nova tarefa de qualquer programa",
                            variable=self.var_atalho_global, command=self._alternar_atalho_global).pack(
                anchor="w", pady=(6, 0))
            ctk.CTkLabel(pai, anchor="w", justify="left", wraplength=700, text_color="gray",
                         text="Funciona mesmo com o programa escondido na bandeja.").pack(fill="x", pady=(2, 4))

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
        ctk.CTkCheckBox(pai, text="Lembretes das tarefas (as que têm hora própria, definida em Editar tarefa)",
                        variable=self.var_lembretes_tarefas, command=self._alternar_lembretes_tarefas).pack(
            anchor="w", pady=(6, 0))
        ctk.CTkLabel(
            pai, anchor="w", justify="left", wraplength=700, text_color="gray",
            text="Avisa quantas recorrentes faltam e se há tarefas aguardando resgate; se não faltar nada, não avisa. "
                 "Com a janela fechada, precisa do ícone na bandeja ligado. Se o PC for ligado depois da hora, avisa "
                 "ao abrir o programa.",
        ).pack(fill="x", pady=(2, 4))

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
        ).grid(row=0, column=1, sticky="w", padx=(60, 14), pady=(10, 0))
        ctk.CTkLabel(
            caixa, text=f"{self._wifi_ip}:{PORTA_SINC}", anchor="w",
            font=ctk.CTkFont(family=mono, size=17, weight="bold"), text_color=TEXTO,
        ).grid(row=1, column=1, sticky="w", padx=(60, 14), pady=(0, 8))
        botoes = ctk.CTkFrame(pai, fg_color="transparent")
        botoes.pack(anchor="w", pady=(0, 6))
        ctk.CTkButton(
            botoes, text="Mostrar QR code", width=150, command=self._mostrar_qr_pareamento,
        ).pack(side="left", padx=(0, 8))
        ctk.CTkButton(
            botoes, text="Gerar novo código", width=150, fg_color="transparent", border_width=1, text_color=TEXTO,
            command=self._gerar_novo_codigo,
        ).pack(side="left")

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
        self._reconstruir("Configurações")

    def _mover_aba(self, nome, delta):
        self.dados.mover_aba(nome, delta)
        self._reconstruir("Configurações")
