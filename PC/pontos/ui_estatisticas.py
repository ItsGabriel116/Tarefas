"""EstatisticasMixin: métodos da interface separados por responsabilidade."""

import customtkinter as ctk
from ui_base import cor_destaque
import tkinter as tk
from dados import fmt_reais
from datetime import datetime
from ui_base import FUNDO_GRAFICO, medir_tempo_ui, plural_dias


class EstatisticasMixin:
    def _montar_aba_estatisticas(self, aba):
        aba.grid_columnconfigure(0, weight=1)
        aba.grid_rowconfigure(1, weight=1)
        self.frm_stats = aba

        self.frm_cards = ctk.CTkFrame(aba, fg_color="transparent")
        self.frm_cards.grid(row=0, column=0, sticky="ew")
        self.frm_cards.grid_columnconfigure((0, 1, 2), weight=1)

        caixa = ctk.CTkFrame(aba, fg_color=FUNDO_GRAFICO)
        caixa.grid(row=1, column=0, sticky="nsew", pady=(10, 0))
        caixa.grid_columnconfigure(0, weight=1)
        caixa.grid_rowconfigure(1, weight=1)
        topo = ctk.CTkFrame(caixa, fg_color="transparent")
        topo.grid(row=0, column=0, sticky="ew", padx=12, pady=(10, 0))
        self.lbl_titulo_grafico = ctk.CTkLabel(topo, text="", font=ctk.CTkFont(family="Roboto", size=14, weight="bold"))
        self.lbl_titulo_grafico.pack(side="left")
        seg = ctk.CTkSegmentedButton(topo, values=["Semanas", "Dias", "Semanais"], command=self._mudar_grafico)
        seg.set(self._stats_modo)
        seg.pack(side="right")
        self.canvas = tk.Canvas(caixa, highlightthickness=0, bg=self._cor(FUNDO_GRAFICO))
        self.canvas.grid(row=1, column=0, sticky="nsew", padx=10, pady=10)
        self.canvas.bind("<Configure>", lambda e: self._desenhar_grafico())

        # "Semanais": no lugar do gráfico, quantas vezes cada tarefa semanal foi feita nesta semana
        self.frm_semanais = ctk.CTkScrollableFrame(caixa, fg_color="transparent")
        self.frm_semanais.grid_columnconfigure(0, weight=1)

    def _montar_aba_historico(self, aba):
        self.lista_hist = ctk.CTkScrollableFrame(aba)
        self.lista_hist.pack(fill="both", expand=True)
        self.lista_hist.grid_columnconfigure(0, weight=1)
        # As linhas são preservadas por ID e atualizadas/reordenadas quando os dados mudam.
        self._historico_linhas = {}
        self._historico_msg_vazio = ctk.CTkLabel(
            self.lista_hist, text="Sem histórico ainda.", text_color="gray"
        )
        self._historico_rodape = ctk.CTkFrame(self.lista_hist, fg_color="transparent")
        self._historico_contagem = ctk.CTkLabel(self._historico_rodape, text="", text_color="gray")
        self._historico_contagem.pack(pady=(10, 4))
        self._historico_btn_mais = ctk.CTkButton(
            self._historico_rodape, text="Ver mais", command=self._mostrar_mais_historico, width=120,
        )
        self._historico_btn_mais.pack(pady=(0, 12))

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
            ("Total de pontos ganhos", str(info["total_ganho"]), True, None),
            ("Total de pontos gastos", str(info["total_gasto"]), True, None),
            ("Tarefas concluídas", str(info["tarefas"]), False, None),
            ("Sequência atual", plural_dias(info["sequencia_atual"]), False,
             f"Melhor sequência: {plural_dias(info['melhor_sequencia'])}"),
            ("Recompensas resgatadas", str(info["resgates"]), False, None),
        ]
        for i, (titulo, valor, com_moeda, sub) in enumerate(cartoes):
            lin, col = divmod(i, 3)
            cartao = ctk.CTkFrame(self.frm_cards, corner_radius=10, fg_color=FUNDO_GRAFICO)
            cartao.grid(row=lin, column=col, sticky="nsew", padx=4, pady=4)
            ctk.CTkLabel(cartao, text=titulo, text_color="gray", font=ctk.CTkFont(family="Roboto", size=12), anchor="w").pack(
                fill="x", padx=14, pady=(10, 0)
            )
            ctk.CTkLabel(
                cartao, text=valor, font=ctk.CTkFont(family="Roboto", size=22, weight="bold"), anchor="w",
                image=self.moeda(20) if com_moeda else None, compound="right",
            ).pack(anchor="w", padx=14)
            ctk.CTkLabel(cartao, text=sub or " ", text_color="gray", font=ctk.CTkFont(family="Roboto", size=11), anchor="w").pack(
                fill="x", padx=14, pady=(0, 10)
            )
        self._desenhar_grafico()
        self._render_frequencia_semanais()

    def _desenhar_grafico(self):
        if self.frm_stats is None or self._stats_modo == "Semanais":
            return
        c = self.canvas
        c.delete("all")
        c.configure(bg=self._cor(FUNDO_GRAFICO))
        largura, altura = c.winfo_width(), c.winfo_height()
        if largura < 80 or altura < 80:
            return
        if self._stats_modo == "Semanas":
            serie = self.dados.serie_semanas(8)
            self.lbl_titulo_grafico.configure(text="Pontos ganhos por semana (últimas 8, pelo dia de início)")
        else:
            serie = self.dados.serie_dias(14)
            self.lbl_titulo_grafico.configure(text="Pontos ganhos por dia (últimos 14)")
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
        c.create_text(m_esq - 6, m_cima, text=str(maximo), anchor="e", fill=cor_texto, font=fonte)
        c.create_line(m_esq, m_cima, largura - m_dir, m_cima, fill=cor_linha, dash=(2, 4))
        larg_barra = (largura - m_esq - m_dir) / len(serie)
        for i, (rotulo, valor) in enumerate(serie):
            valor = max(0, valor)
            x0 = m_esq + i * larg_barra + larg_barra * 0.18
            x1 = m_esq + (i + 1) * larg_barra - larg_barra * 0.18
            y0 = base - (valor / maximo) * area
            if valor > 0:
                c.create_rectangle(x0, y0, x1, base, fill=cor_barra, outline="")
                c.create_text((x0 + x1) / 2, y0 - 8, text=str(valor), fill=cor_texto, font=fonte)
            c.create_text((x0 + x1) / 2, base + 12, text=rotulo, fill=cor_texto, font=fonte)

    def _mostrar_mais_historico(self):
        self._historico_limite += 50
        self._render_historico()

    @medir_tempo_ui
    def _render_historico(self):
        """Atualiza as linhas visíveis sem destruir widgets que representam eventos existentes."""
        todos = self.dados.historico_exibicao()
        itens = todos[:self._historico_limite]
        ids_existentes = {h.get("_ui_id") for h in todos if h.get("_ui_id")}

        # Remova somente registros que realmente saíram do histórico (ex.: após sincronização).
        for chave in list(self._historico_linhas):
            if chave not in ids_existentes:
                self._historico_linhas.pop(chave)["frame"].destroy()

        if not itens:
            for linha in self._historico_linhas.values():
                linha["frame"].grid_remove()
            self._historico_msg_vazio.grid(row=0, column=0, pady=10)
            self._historico_rodape.grid_remove()
            return
        self._historico_msg_vazio.grid_remove()

        ids_visiveis = set()
        for indice, h in enumerate(itens):
            chave = h.get("_ui_id") or f"registro-sem-id:{indice}"
            ids_visiveis.add(chave)
            try:
                quando = datetime.fromisoformat(h["data"]).astimezone().strftime("%d/%m/%Y %H:%M")
            except (ValueError, TypeError):
                quando = str(h.get("data", ""))
            pontos = h["pontos"]
            sinal = "+" if pontos > 0 else ""
            cor = "#4caf50" if pontos > 0 else "#e57373"
            assinatura = (quando, h["descricao"], f"{sinal}{pontos}", cor)

            linha = self._historico_linhas.get(chave)
            if linha is None:
                frame = ctk.CTkFrame(self.lista_hist, fg_color="transparent")
                lbl_data = ctk.CTkLabel(frame, text="", text_color="gray", width=120, anchor="w")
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
            linha["frame"].grid(row=indice, column=0, sticky="ew", pady=1)

        # Linhas que já foram abertas em páginas anteriores permanecem em cache, mas não
        # ficam visíveis caso o limite atual seja menor ou os dados tenham sido reordenados.
        for chave, linha in self._historico_linhas.items():
            if chave not in ids_visiveis:
                linha["frame"].grid_remove()

        if len(todos) > len(itens):
            self._historico_contagem.configure(text=f"Mostrando {len(itens)} de {len(todos)} registros")
            self._historico_rodape.grid(row=len(itens), column=0, sticky="ew")
        else:
            self._historico_rodape.grid_remove()

