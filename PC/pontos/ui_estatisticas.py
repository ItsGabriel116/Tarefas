"""EstatisticasMixin: métodos da interface separados por responsabilidade."""

import customtkinter as ctk
from ui_base import cor_destaque
import os
import tkinter as tk
from dados import fmt_reais
from datetime import datetime
from ui_base import FUNDO_GRAFICO, medir_tempo_ui, plural_dias


def fmt_num_curto(valor):
    """1234 -> "1,2 mil" (rótulos das barras: os meses passam de mil pontos)."""
    if valor >= 10000:
        return f"{valor / 1000:.0f} mil"
    if valor >= 1000:
        return f"{valor / 1000:.1f} mil".replace(".", ",")
    return str(int(valor)) if float(valor).is_integer() else f"{valor:.1f}".replace(".", ",")


ALTURA_GRAFICO = 320


class EstatisticasMixin:
    def _montar_aba_estatisticas(self, aba):
        aba.grid_columnconfigure(0, weight=1)
        self.frm_stats = aba

        self.frm_cards = ctk.CTkFrame(aba, fg_color="transparent")
        self.frm_cards.grid(row=0, column=0, sticky="ew")
        self.frm_cards.bind("<Configure>", lambda e: self._arrumar_cartoes_stats(), add="+")

        caixa = ctk.CTkFrame(aba, fg_color=FUNDO_GRAFICO)
        caixa.grid(row=1, column=0, sticky="new", pady=(10, 0))
        caixa.grid_columnconfigure(0, weight=1)
        topo = ctk.CTkFrame(caixa, fg_color="transparent")
        topo.grid(row=0, column=0, sticky="ew", padx=12, pady=(10, 0))
        self.lbl_titulo_grafico = ctk.CTkLabel(topo, text="", font=ctk.CTkFont(family="Roboto", size=14, weight="bold"))
        self.lbl_titulo_grafico.pack(side="left")
        seg = ctk.CTkSegmentedButton(topo, values=["Meses", "Semanas", "Dias", "Semanais", "Constância"],
                                     command=self._mudar_grafico)
        seg.set(self._stats_modo)
        seg.pack(side="right")
        ctk.CTkButton(topo, text="Resumo da semana", width=140, fg_color="transparent", border_width=1,
                      text_color=("gray10", "gray90"), command=self._janela_resumo_semana).pack(side="right", padx=(0, 8))
        self.canvas = tk.Canvas(caixa, highlightthickness=0, bg=self._cor(FUNDO_GRAFICO),
                                height=int(ALTURA_GRAFICO * ctk.ScalingTracker.get_widget_scaling(aba)))
        self.canvas.grid(row=1, column=0, sticky="nsew", padx=10, pady=10)
        self.canvas.bind("<Configure>", lambda e: self._desenhar_grafico())
        self.canvas.bind("<Motion>", self._passou_no_calendario)
        self._celulas_constancia = []  # (x0, y0, x1, y1, texto) do quadro de constância desenhado

        # "Semanais": no lugar do gráfico, quantas vezes cada tarefa semanal foi feita nesta semana
        self.frm_semanais = ctk.CTkScrollableFrame(caixa, fg_color="transparent", height=ALTURA_GRAFICO)
        self.frm_semanais.grid_columnconfigure(0, weight=1)

    def _montar_aba_historico(self, aba):
        topo = ctk.CTkFrame(aba, fg_color="transparent")
        topo.pack(fill="x", pady=(0, 6))
        self.btn_exportar_csv = ctk.CTkButton(topo, text="Exportar planilha (CSV)", width=180,
                                              command=self._exportar_csv)
        self.btn_exportar_csv.pack(side="right")
        self.filtro_hist = ctk.CTkSegmentedButton(topo, values=["Todos", "Ganhos", "Gastos"],
                                                  command=lambda _v: self._render_historico())
        self.filtro_hist.set("Todos")
        self.filtro_hist.pack(side="left")
        self._historico_dias = []
        self.lista_hist = ctk.CTkScrollableFrame(aba)
        self.lista_hist.pack(fill="both", expand=True)
        self.lista_hist.grid_columnconfigure(0, weight=1)
        # As linhas são preservadas por ID e atualizadas/reordenadas quando os dados mudam.
        self._historico_linhas = {}
        self._historico_msg_vazio = ctk.CTkFrame(self.lista_hist, fg_color="transparent")
        ctk.CTkLabel(self._historico_msg_vazio, text="Sem histórico ainda.",
                     font=ctk.CTkFont(family="Roboto", size=16, weight="bold")).pack()
        ctk.CTkLabel(self._historico_msg_vazio, text="Conclua uma tarefa ou resgate uma recompensa para ver aqui.",
                     text_color="gray").pack(pady=(4, 12))
        ctk.CTkButton(self._historico_msg_vazio, text="Ir para Tarefas", width=160,
                      command=lambda: self._selecionar_aba_navegacao("Tarefas")).pack()
        self._historico_rodape = ctk.CTkFrame(self.lista_hist, fg_color="transparent")
        self._historico_contagem = ctk.CTkLabel(self._historico_rodape, text="", text_color="gray")
        self._historico_contagem.pack(pady=(10, 4))
        self._historico_btn_mais = ctk.CTkButton(
            self._historico_rodape, text="Ver mais", command=self._mostrar_mais_historico, width=120,
        )
        self._historico_btn_mais.pack(pady=(0, 12))

    def _janela_resumo_semana(self, inicio=None):
        """Resumo da semana: pontos e tarefas (comparados com a semana anterior), o melhor dia, a recorrente mais
        esquecida e a sequência. Sem `inicio`: a última semana fechada (ou a atual, a partir das 18h do último dia)."""
        r = self.dados.resumo_da_semana(inicio)
        linhas = self.dados.texto_resumo_da_semana(r)
        janela = ctk.CTkToplevel(self)
        janela.title("Resumo da semana")
        janela.transient(self)
        corpo = ctk.CTkFrame(janela, fg_color="transparent")
        corpo.pack(padx=18, pady=14, fill="both")
        ctk.CTkLabel(corpo, text=linhas[0], anchor="w",
                     font=ctk.CTkFont(family="Roboto", size=15, weight="bold")).pack(fill="x")
        ctk.CTkLabel(corpo, text=linhas[1], anchor="w", image=self.moeda(18), compound="right",
                     font=ctk.CTkFont(family="Roboto", size=20, weight="bold")).pack(anchor="w", pady=(4, 6))
        for linha in linhas[2:]:
            ctk.CTkLabel(corpo, text=linha, anchor="w", justify="left", wraplength=380).pack(fill="x", pady=1)
        navegar = ctk.CTkFrame(janela, fg_color="transparent")
        navegar.pack(pady=(4, 12))
        from datetime import timedelta

        def ir(dias):
            janela.destroy()
            self._janela_resumo_semana(r["inicio"] + timedelta(days=dias))
        ctk.CTkButton(navegar, text="‹ Semana anterior", width=130, fg_color="transparent", border_width=1,
                      text_color=("gray10", "gray90"), command=lambda: ir(-7)).pack(side="left", padx=4)
        ctk.CTkButton(navegar, text="Fechar", width=90, command=janela.destroy).pack(side="left", padx=4)
        if r["inicio"] < self.dados.semana_do_resumo():
            ctk.CTkButton(navegar, text="Próxima ›", width=100, fg_color="transparent", border_width=1,
                          text_color=("gray10", "gray90"), command=lambda: ir(7)).pack(side="left", padx=4)
        janela.bind("<Escape>", lambda e: janela.destroy())
        janela._linhas = linhas
        return janela

    def _conferir_resumo_semana(self):
        """Uma vez por semana (a partir das 18h do último dia dela): abre o resumo, ou avisa pela bandeja se a
        janela estiver escondida. Só se houve alguma atividade."""
        from wifi_sync import salvar_configuracao
        inicio = self.dados.semana_do_resumo()
        if self._wifi_cfg.get("resumo_semana_visto") == inicio.isoformat():
            return None
        r = self.dados.resumo_da_semana(inicio)
        if not (r["pontos"] or r["tarefas"] or r["pontos_anterior"]):
            return None
        self._wifi_cfg["resumo_semana_visto"] = inicio.isoformat()
        salvar_configuracao(self._wifi_cfg_caminho, self._wifi_cfg)
        if self._ui_construida and self._visivel_para_o_usuario():
            return self._janela_resumo_semana(inicio)
        if self._bandeja is not None:
            linhas = self.dados.texto_resumo_da_semana(r)
            self._bandeja.notificar("Resumo da semana", " · ".join(linhas[1:3]))
        return None

    def _mudar_grafico(self, modo):
        self._stats_modo = modo
        if modo == "Semanais":
            self.canvas.grid_remove()
            self.frm_semanais.grid(row=1, column=0, sticky="nsew", padx=10, pady=10)
            self._render_frequencia_semanais()
        else:
            self.frm_semanais.grid_remove()
            self.canvas.grid(row=1, column=0, sticky="nsew", padx=10, pady=10)
            self._desenhar_grafico()

    def _render_frequencia_semanais(self):
        if self._stats_modo != "Semanais":
            return
        self.lbl_titulo_grafico.configure(text="Semanais: vezes nesta semana (e média das 4 anteriores)")
        self._limpar(self.frm_semanais)
        freq = self.dados.frequencia_semanais()
        if not freq:
            ctk.CTkLabel(self.frm_semanais, text="Nenhuma tarefa semanal.", text_color="gray").grid(row=0, column=0, pady=20)
            return
        for i, f in enumerate(freq):
            ctk.CTkLabel(self.frm_semanais, text=f["nome"], anchor="w").grid(row=i, column=0, sticky="ew", padx=(4, 6), pady=2)
            media = str(round(f["media"], 1)).replace(".", ",")
            ctk.CTkLabel(self.frm_semanais, text=f"{f['esta_semana']}x", anchor="e",
                         font=ctk.CTkFont(family="Roboto", size=14, weight="bold")).grid(row=i, column=1, sticky="e", padx=6)
            ctk.CTkLabel(self.frm_semanais, text=f"média {media}x", text_color="gray", anchor="e", width=90).grid(
                row=i, column=2, sticky="e", padx=(6, 4))

    @medir_tempo_ui
    def _render_estatisticas(self):
        self._limpar(self.frm_cards)
        info = self.dados.info_estatisticas()
        cartoes = [
            ("Saldo atual", str(info["saldo"]), True, f"≈ {fmt_reais(info['equivalente_reais'])}"),
            ("Pontos ganhos", str(info["total_ganho"]), True, None),
            ("Pontos gastos", str(info["total_gasto"]), True, None),
            ("Tarefas concluídas", str(info["tarefas"]), False, None),
            ("Sequência atual", plural_dias(info["sequencia_atual"]), False,
             f"Melhor: {plural_dias(info['melhor_sequencia'])}"),
            ("Resgates", str(info["resgates"]), False, None),
        ]
        produtivo = self.dados.horario_produtivo()
        if produtivo:  # 7º cartão: a hora em que você mais marca tarefas (últimos 60 dias)
            h = produtivo["hora"]
            cartoes.append(("Mais produtivo", f"{h:02d}h–{(h + 1) % 24:02d}h", False,
                            f"{round(produtivo['parte'] * 100)}% em 60 dias"))
        for i, (titulo, valor, com_moeda, sub) in enumerate(cartoes):
            cartao = ctk.CTkFrame(self.frm_cards, corner_radius=10, fg_color=("gray84", "gray22"))
            ctk.CTkLabel(cartao, text=titulo, text_color="gray", font=ctk.CTkFont(family="Roboto", size=12), anchor="w").pack(
                fill="x", padx=10, pady=(10, 0)
            )
            ctk.CTkLabel(
                cartao, text=valor, font=ctk.CTkFont(family="Roboto", size=22, weight="bold"), anchor="w",
                image=self.moeda(20) if com_moeda else None, compound="right",
            ).pack(anchor="w", padx=10)
            ctk.CTkLabel(cartao, text=sub or " ", text_color="gray", font=ctk.CTkFont(family="Roboto", size=11), anchor="w").pack(
                fill="x", padx=10, pady=(0, 10)
            )
        self._arrumar_cartoes_stats()
        self._desenhar_grafico()
        self._render_frequencia_semanais()

    def _arrumar_cartoes_stats(self):
        """Todos os números numa linha só; em janelas estreitas, quatro por linha."""
        cartoes = self.frm_cards.winfo_children()
        if not cartoes:
            return
        largura = self.frm_cards.winfo_width() / ctk.ScalingTracker.get_widget_scaling(self.frm_cards)
        cols = len(cartoes) if largura >= 900 else 4
        for c in range(8):
            self.frm_cards.grid_columnconfigure(c, weight=1 if c < cols else 0, uniform="stats" if c < cols else "")
        for i, cartao in enumerate(cartoes):
            cartao.grid(row=i // cols, column=i % cols, sticky="nsew", padx=3, pady=3)

    def _desenhar_grafico(self):
        if self.frm_stats is None or self._stats_modo == "Semanais":
            return
        c = self.canvas
        c.delete("all")
        c.configure(bg=self._cor(FUNDO_GRAFICO))
        largura, altura = c.winfo_width(), c.winfo_height()
        if largura < 80 or altura < 80:
            return
        self._celulas_constancia = []
        if self._stats_modo == "Constância":
            self._desenhar_constancia(c, largura, altura)
            return
        if self._stats_modo == "Meses":
            serie = self.dados.serie_meses(12)
            self.lbl_titulo_grafico.configure(text="Pontos ganhos por mês (últimos 12)")
        elif self._stats_modo == "Semanas":
            serie = self.dados.serie_semanas(8)
            self.lbl_titulo_grafico.configure(text="Pontos ganhos por semana (últimas 8, pelo dia de início)")
        else:
            serie = self.dados.serie_dias(14)
            self.lbl_titulo_grafico.configure(text="Pontos ganhos por dia (últimos 14)")
        if not self.dados.info_estatisticas()["total_ganho"]:  # sem dados: um aviso no lugar do gráfico vazio
            c.create_text(largura / 2, altura / 2, text="O gráfico aparece quando você ganhar os primeiros pontos.",
                          fill="gray55", font=("Roboto", 12))
            return
        cor_texto = self._cor(("gray25", "gray75"))
        cor_linha = self._cor(("gray65", "gray35"))
        cor_barra = cor_destaque(self.dados.d["config"]["tema"])
        fonte = ("TkDefaultFont", 9)
        m_esq, m_dir, m_cima, m_baixo = 40, 14, 22, 26
        base = altura - m_baixo
        area = base - m_cima
        maximo = max([v for _, v in serie] + [1])
        c.create_line(m_esq, base, largura - m_dir, base, fill=cor_linha)
        c.create_text(m_esq - 6, base, text="0", anchor="e", fill=cor_texto, font=fonte)
        c.create_text(m_esq - 6, m_cima, text=fmt_num_curto(maximo), anchor="e", fill=cor_texto, font=fonte)
        c.create_line(m_esq, m_cima, largura - m_dir, m_cima, fill=cor_linha, dash=(2, 4))
        larg_barra = (largura - m_esq - m_dir) / len(serie)
        for i, (rotulo, valor) in enumerate(serie):
            valor = max(0, valor)
            x0 = m_esq + i * larg_barra + larg_barra * 0.18
            x1 = m_esq + (i + 1) * larg_barra - larg_barra * 0.18
            y0 = base - (valor / maximo) * area
            if valor > 0:
                c.create_rectangle(x0, y0, x1, base, fill=cor_barra, outline="")
                c.create_text((x0 + x1) / 2, y0 - 8, text=fmt_num_curto(valor), fill=cor_texto, font=fonte)
            c.create_text((x0 + x1) / 2, base + 12, text=rotulo, fill=cor_texto, font=fonte)

    def _mostrar_mais_historico(self):
        self._historico_limite += 50
        self._render_historico()

    @medir_tempo_ui
    def _render_historico(self):
        """Atualiza as linhas visíveis sem destruir widgets que representam eventos existentes."""
        todos = self.dados.historico_exibicao()
        filtro = self.filtro_hist.get()
        filtrados = [h for h in todos if filtro == "Todos" or (h["pontos"] > 0) == (filtro == "Ganhos")]
        itens = filtrados[:self._historico_limite]
        for cabecalho in self._historico_dias:
            cabecalho.destroy()
        self._historico_dias = []
        totais = {}
        for h in filtrados:
            dia = _quando(h)[0]
            totais[dia] = totais.get(dia, 0) + h["pontos"]
        ids_existentes = {h.get("_ui_id") for h in todos if h.get("_ui_id")}

        # Remova somente registros que realmente saíram do histórico (ex.: após sincronização).
        for chave in list(self._historico_linhas):
            if chave not in ids_existentes:
                self._historico_linhas.pop(chave)["frame"].destroy()

        if not itens:
            for linha in self._historico_linhas.values():
                linha["frame"].grid_remove()
            self._historico_msg_vazio.grid(row=0, column=0, pady=40)
            self._historico_rodape.grid_remove()
            return
        self._historico_msg_vazio.grid_remove()

        ids_visiveis = set()
        posicao, dia_atual = 0, None
        for indice, h in enumerate(itens):
            chave = h.get("_ui_id") or f"registro-sem-id:{indice}"
            ids_visiveis.add(chave)
            dia, quando = _quando(h)
            if dia != dia_atual:
                dia_atual = dia
                cabecalho = ctk.CTkFrame(self.lista_hist, fg_color="transparent")
                negrito = ctk.CTkFont(family="Roboto", size=14, weight="bold")
                ctk.CTkLabel(cabecalho, text=dia, font=negrito, anchor="w").pack(side="left")
                ctk.CTkLabel(cabecalho, text=f"{totais[dia]:+d}", font=negrito, image=self.moeda(14),
                             compound="right").pack(side="right")
                cabecalho.grid(row=posicao, column=0, sticky="ew", pady=(10, 2))
                self._historico_dias.append(cabecalho)
                posicao += 1
            pontos = h["pontos"]
            sinal = "+" if pontos > 0 else ""
            cor = "#4caf50" if pontos > 0 else "#e57373"
            assinatura = (quando, h["descricao"], f"{sinal}{pontos}", cor)

            linha = self._historico_linhas.get(chave)
            if linha is None:
                frame = ctk.CTkFrame(self.lista_hist, fg_color="transparent")
                lbl_data = ctk.CTkLabel(frame, text="", text_color="gray", width=70, anchor="w")
                lbl_data.pack(side="left")
                lbl_desc = ctk.CTkLabel(frame, text="", anchor="w")
                lbl_desc.pack(side="left", fill="x", expand=True)
                lbl_pontos = ctk.CTkLabel(
                    frame, text="", text_color=cor, width=80, anchor="e",
                    image=self.moeda(14), compound="right",
                )
                lbl_pontos.pack(side="right")
                linha = {
                    "frame": frame, "data": lbl_data, "descricao": lbl_desc,
                    "pontos": lbl_pontos, "assinatura": None,
                }
                self._historico_linhas[chave] = linha

            if linha["assinatura"] != assinatura:
                linha["data"].configure(text=quando)
                linha["descricao"].configure(text=h["descricao"])
                linha["pontos"].configure(text=f"{sinal}{pontos}", text_color=cor)
                linha["assinatura"] = assinatura
            # Reatribuir a posição mantém a ordem por data sem recriar o widget.
            linha["frame"].grid(row=posicao, column=0, sticky="ew", pady=1)
            posicao += 1

        # Linhas que já foram abertas em páginas anteriores permanecem em cache, mas não
        # ficam visíveis caso o limite atual seja menor ou os dados tenham sido reordenados.
        for chave, linha in self._historico_linhas.items():
            if chave not in ids_visiveis:
                linha["frame"].grid_remove()

        if len(filtrados) > len(itens):
            self._historico_contagem.configure(text=f"Mostrando {len(itens)} de {len(filtrados)} registros")
            self._historico_rodape.grid(row=posicao, column=0, sticky="ew")
        else:
            self._historico_rodape.grid_remove()

    TITULO_CONSTANCIA = "Constância: recorrentes feitas por dia (passe o mouse num dia)"

    def _desenhar_constancia(self, c, largura, altura):
        """Quadro de quadradinhos (um por dia, colunas = semanas): mais forte nos dias em que fez mais recorrentes."""
        self.lbl_titulo_grafico.configure(text=self.TITULO_CONSTANCIA)
        m_esq, m_cima, m_baixo = 34, 8, 30
        lado_max = 22
        semanas = max(6, min(30, int((largura - m_esq - 10) // (lado_max + 4))))
        colunas = self.dados.calendario_constancia(semanas)
        passo = min((largura - m_esq - 10) / semanas, (altura - m_cima - m_baixo) / 7)
        lado = max(6, passo - 4)
        fundo = self._cor(FUNDO_GRAFICO)
        cor = cor_destaque(self.dados.d["config"]["tema"])
        vazio = self._cor(("gray80", "gray28"))
        neutro = self._cor(("gray88", "gray21"))
        hexa = lambda nome: "#%02x%02x%02x" % tuple(v // 257 for v in c.winfo_rgb(nome))  # "gray17" -> "#2b2b2b"
        tons = [vazio] + [_misturar(hexa(cor), hexa(fundo), f) for f in (0.35, 0.6, 0.82)] + [cor]
        texto = self._cor(("gray30", "gray70"))
        fonte = ("TkDefaultFont", 9)
        from datetime import date as _date
        inicio_semana = self.dados._inicio_semana_de(_date.today())
        letras = "STQQSSD"
        for i in range(7):
            dia_semana = (inicio_semana.weekday() + i) % 7
            if i % 2 == 0:
                c.create_text(m_esq - 8, m_cima + i * passo + lado / 2, text=letras[dia_semana], fill=texto,
                              font=fonte, anchor="e")
        mes_anterior = None
        for k, coluna in enumerate(colunas):
            x0 = m_esq + k * passo
            for i, dia in enumerate(coluna):
                if dia is None:
                    continue
                y0 = m_cima + i * passo
                preenchimento = neutro if dia["nivel"] is None else tons[dia["nivel"]]
                c.create_rectangle(x0, y0, x0 + lado, y0 + lado, fill=preenchimento, outline="")
                self._celulas_constancia.append((x0, y0, x0 + lado, y0 + lado, dia["texto"]))
            primeiro = next((d for d in coluna if d), None)
            if primeiro and primeiro["dia"][5:7] != mes_anterior:
                mes_anterior = primeiro["dia"][5:7]
                nome = ("jan", "fev", "mar", "abr", "mai", "jun", "jul", "ago", "set", "out", "nov", "dez")[int(mes_anterior) - 1]
                c.create_text(x0, m_cima + 7 * passo + 4, text=nome, fill=texto, font=fonte, anchor="nw")
        # legenda
        x = largura - 10 - 5 * 14 - 70
        y = altura - 14
        c.create_text(x - 4, y, text="menos", fill=texto, font=fonte, anchor="e")
        for i, tom in enumerate(tons):
            c.create_rectangle(x + i * 14, y - 5, x + i * 14 + 10, y + 5, fill=tom, outline="")
        c.create_text(x + 5 * 14 + 2, y, text="mais", fill=texto, font=fonte, anchor="w")

    def _passou_no_calendario(self, evento):
        if self._stats_modo != "Constância":
            return
        for x0, y0, x1, y1, texto in self._celulas_constancia:
            if x0 <= evento.x <= x1 and y0 <= evento.y <= y1:
                self.lbl_titulo_grafico.configure(text=texto)
                return
        self.lbl_titulo_grafico.configure(text=self.TITULO_CONSTANCIA)


    def _exportar_csv(self, caminho=None):
        """Salva o histórico num .csv (separador ';' e vírgula decimal: o Excel em português abre direto)."""
        if caminho is None:
            from tkinter import filedialog
            caminho = filedialog.asksaveasfilename(
                title="Exportar histórico", defaultextension=".csv", filetypes=[("Planilha CSV", "*.csv")],
                initialfile=f"historico-tarefas-{datetime.now():%Y-%m-%d}.csv",
            )
            if not caminho:
                return None
        try:
            with open(caminho, "w", encoding="utf-8", newline="") as f:
                f.write(self.dados.exportar_csv())
        except OSError as erro:
            import ui_avisos as avisos
            avisos.aviso("Lista de tarefas", f"Não consegui salvar o arquivo: {erro}")
            return None
        if getattr(self, "_ui_construida", False):
            self._avisar(f"Histórico exportado: {os.path.basename(caminho)}")
        return caminho

def _quando(registro):
    """(dia, hora) de um lançamento do histórico, no fuso deste aparelho."""
    try:
        data = datetime.fromisoformat(registro["data"]).astimezone()
    except (ValueError, TypeError):
        return str(registro.get("data", "")), ""
    return data.strftime("%d/%m/%Y"), data.strftime("%H:%M")


def _misturar(cor, fundo, fracao):
    """Mistura duas cores #rrggbb (fracao = quanto de `cor`)."""
    try:
        a = [int(cor.lstrip("#")[i:i + 2], 16) for i in (0, 2, 4)]
        b = [int(fundo.lstrip("#")[i:i + 2], 16) for i in (0, 2, 4)]
    except (ValueError, AttributeError):
        return cor
    return "#%02x%02x%02x" % tuple(round(x * fracao + y * (1 - fracao)) for x, y in zip(a, b))
