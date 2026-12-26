"""SaudeUIMixin: aba Saúde do PC (água e academia)."""
import customtkinter as ctk

import ui_avisos as avisos

from dados_saude import AGUA_METAS, TREINO_PONTOS, texto_exercicio
from ui_base import TEXTO, TITULO

DIAS = ("Seg", "Ter", "Qua", "Qui", "Sex", "Sáb", "Dom")


def litros(ml):
    return f"{ml / 1000:.2f}".rstrip("0").rstrip(".").replace(".", ",") + " L"


class SaudeUIMixin:
    def _montar_aba_saude(self, aba):
        self._saude_parte = getattr(self, "_saude_parte", "Água")
        self.seletor_saude = ctk.CTkSegmentedButton(aba, values=["Água", "Academia"], command=self._trocar_parte_saude)
        self.seletor_saude.set(self._saude_parte)
        self.seletor_saude.pack(anchor="w", padx=6, pady=(6, 8))
        self.frm_saude = ctk.CTkScrollableFrame(aba, fg_color="transparent")
        self.frm_saude.pack(fill="both", expand=True)
        self._render_saude()

    def _trocar_parte_saude(self, parte):
        self._saude_parte = parte
        self._render_saude()

    def _render_saude(self):
        for filho in self.frm_saude.winfo_children():
            filho.destroy()
        self._render_agua() if self._saude_parte == "Água" else self._render_academia()

    def _depois_de_saude(self, mensagem=""):
        """Depois de registrar algo: saldo e outras abas atualizam, e esta é redesenhada."""
        self.atualizar()
        self._render_saude()
        if mensagem:
            self._avisar(mensagem)

    def _contorno(self, pai, texto, comando, largura=110, **extra):
        return ctk.CTkButton(pai, text=texto, width=largura, fg_color="transparent", border_width=1,
                             text_color=TEXTO, command=comando, **extra)

    def _linha_saude(self, pai, pady=4):
        linha = ctk.CTkFrame(pai, fg_color="transparent")
        linha.pack(anchor="w", pady=pady)
        return linha

    # ---- água ----
    def _render_agua(self):
        total, meta = self.dados.agua_do_dia(), self.dados.agua_meta
        cartao = self._quadro_config(self.frm_saude, "Água de hoje", (
            "Vale 2 pontos a cada 500 ml (até 2 L) e mais 2 ao bater a meta: no máximo 10 por dia. Beber além disso "
            "fica registrado, mas não rende pontos."))
        ctk.CTkLabel(cartao, text=f"{litros(total)} de {litros(meta)}",
                     font=ctk.CTkFont(family="Roboto", size=28, weight="bold")).pack(anchor="w")
        barra = ctk.CTkProgressBar(cartao, width=420)
        barra.set(min(1, total / meta))
        barra.pack(anchor="w", pady=(4, 10))
        botoes = self._linha_saude(cartao)
        for ml in (200, 300, 500):
            ctk.CTkButton(botoes, text=f"+{ml} ml", width=100,
                          command=lambda v=ml: self._beber(v)).pack(side="left", padx=(0, 6))
        self.ent_agua = ctk.CTkEntry(botoes, width=90, placeholder_text="outro (ml)")
        self.ent_agua.pack(side="left", padx=(6, 4))
        self.ent_agua.bind("<Return>", lambda e: self._beber(self.ent_agua.get()))
        self._contorno(botoes, "Somar", lambda: self._beber(self.ent_agua.get()), 70).pack(side="left")
        self._contorno(botoes, "Desfazer", self._desfazer_agua, 90,
                       state="normal" if total else "disabled").pack(side="left", padx=6)
        escolha = self._linha_saude(cartao, (8, 0))
        ctk.CTkLabel(escolha, text="Meta do dia").pack(side="left", padx=(0, 8))
        opcoes = {litros(m): m for m in AGUA_METAS}
        menu = ctk.CTkOptionMenu(escolha, values=list(opcoes), width=90, command=lambda v: self._mudar_meta(opcoes[v]))
        menu.set(litros(meta))
        menu.pack(side="left")

        cartao = self._quadro_config(self.frm_saude, "Últimos 7 dias")
        for dia, ml in self.dados.agua_ultimos_dias():
            linha = self._linha_saude(cartao, 1)
            ctk.CTkLabel(linha, text=f"{DIAS[dia.weekday()]} {dia:%d/%m}", width=90, anchor="w").pack(side="left")
            barra = ctk.CTkProgressBar(linha, width=300)
            barra.set(min(1, ml / meta))
            barra.pack(side="left", padx=8)
            ctk.CTkLabel(linha, text=litros(ml), width=60, anchor="e").pack(side="left")

    def _beber(self, ml):
        ok, mensagem = self.dados.registrar_agua(ml)
        self._depois_de_saude(mensagem)

    def _desfazer_agua(self):
        self.dados.desfazer_agua()
        self._depois_de_saude()

    def _mudar_meta(self, ml):
        self.dados.definir_agua_meta(ml)
        self._depois_de_saude()

    # ---- academia ----
    def _render_academia(self):
        feito = self.dados.treino_feito_hoje()
        if feito:
            linha = self._linha_saude(self.frm_saude, (0, 8))
            ctk.CTkLabel(linha, text=f"✓ {feito['descricao']} concluído hoje (+{feito['pontos']})").pack(side="left")
            self._contorno(linha, "Desfazer", self._desfazer_treino, 90).pack(side="left", padx=10)
        topo = self._linha_saude(self.frm_saude, (0, 8))
        ctk.CTkButton(topo, text="+ Novo treino", command=lambda: self._janela_treino(None)).pack(side="left")
        treinos = self.dados.treinos()
        if not treinos:
            ctk.CTkLabel(self.frm_saude, text_color="gray", anchor="w", justify="left",
                         text="Crie um treino (ex.: \"A: peito e tríceps\"), escolha os dias e adicione os exercícios."
                         ).pack(fill="x")
        hoje = {t["id"] for t in self.dados.treinos_de_hoje()}
        for t in sorted(treinos, key=lambda t: t["id"] not in hoje):
            self._cartao_treino(t, t["id"] in hoje, bool(feito))

    def _cartao_treino(self, t, de_hoje, ja_feito):
        dias = ", ".join(DIAS[d] for d in t.get("dias", [])) or "sem dia fixo"
        cartao = self._quadro_config(self.frm_saude, f"{t['nome']}  ·  {dias}" + ("  ·  HOJE" if de_hoje else ""))
        feitos = self.dados.exercicios_feitos(t["id"])
        for e in t["exercicios"]:
            linha = self._linha_saude(cartao, 2)
            marca = ctk.CTkCheckBox(linha, text=e["nome"], width=280)
            marca.configure(command=lambda m=marca, x=e["id"]: self.dados.marcar_exercicio(t["id"], x, bool(m.get())),
                            state="disabled" if ja_feito else "normal")
            if e["id"] in feitos:
                marca.select()
            marca.pack(side="left")
            ctk.CTkLabel(linha, text=texto_exercicio(e), width=180, anchor="w").pack(side="left", padx=8)
            self._contorno(linha, "Editar", lambda x=e: self._janela_exercicio(t["id"], x), 60).pack(side="left")
            self._contorno(linha, "Evolução", lambda x=e: self._janela_evolucao(x), 75).pack(side="left", padx=4)
        botoes = self._linha_saude(cartao, (8, 0))
        ctk.CTkButton(botoes, text=f"Concluir treino (+{TREINO_PONTOS})", state="disabled" if ja_feito else "normal",
                      command=lambda: self._concluir_treino(t["id"])).pack(side="left")
        self._contorno(botoes, "+ Exercício", lambda: self._janela_exercicio(t["id"], None)).pack(side="left", padx=6)
        self._contorno(botoes, "Editar treino", lambda: self._janela_treino(t)).pack(side="left")

    def _concluir_treino(self, treino_id):
        ok, mensagem = self.dados.concluir_treino(treino_id)
        self._depois_de_saude(mensagem)

    def _desfazer_treino(self):
        self.dados.desfazer_treino()
        self._depois_de_saude()

    def _janela_treino(self, t):
        janela, corpo = self._janela_simples("Editar treino" if t else "Novo treino")
        nome = ctk.CTkEntry(corpo, width=360, placeholder_text="Nome (ex.: A: peito e tríceps)")
        if t:
            nome.insert(0, t["nome"])
        nome.pack(anchor="w")
        linha = self._linha_saude(corpo, 10)
        dias = [ctk.BooleanVar(value=bool(t) and i in t.get("dias", [])) for i in range(7)]
        for rotulo, var in zip(DIAS, dias):
            ctk.CTkCheckBox(linha, text=rotulo, variable=var, width=58).pack(side="left")

        def salvar():
            if self.dados.salvar_treino(t and t["id"], nome.get(), [i for i, v in enumerate(dias) if v.get()]):
                janela.destroy()
                self._depois_de_saude()

        def apagar():
            if avisos.confirmar(TITULO, f"Apagar o treino \"{t['nome']}\" e seus exercícios?"):
                self.dados.remover_treino(t["id"])
                janela.destroy()
                self._depois_de_saude()

        botoes = self._linha_saude(corpo)
        ctk.CTkButton(botoes, text="Salvar", command=salvar).pack(side="left")
        if t:
            self._contorno(botoes, "Apagar treino", apagar).pack(side="left", padx=8)
        return janela

    def _janela_exercicio(self, treino_id, e):
        janela, corpo = self._janela_simples("Editar exercício" if e else "Novo exercício")
        campos = {}

        def campo(chave, rotulo):
            linha = self._linha_saude(corpo, 2)
            ctk.CTkLabel(linha, text=rotulo, width=150, anchor="w").pack(side="left")
            entrada = ctk.CTkEntry(linha, width=220)
            valor = e.get(chave) if e else None
            if valor:
                entrada.insert(0, str(valor).replace(".", ",") if chave != "nome" else valor)
            entrada.pack(side="left")
            campos[chave] = entrada

        campo("nome", "Exercício")
        cardio = ctk.BooleanVar(value=bool(e) and e["tipo"] == "cardio")
        ctk.CTkCheckBox(corpo, text="É cardio (sem peso)", variable=cardio).pack(anchor="w", pady=6)
        ctk.CTkLabel(corpo, text="Força: séries, repetições e peso. Cardio: tempo e distância.",
                     text_color="gray").pack(anchor="w")
        for chave, rotulo in (("series", "Séries"), ("reps", "Repetições"), ("peso", "Peso (kg, opcional)"),
                              ("tempo", "Tempo (min)"), ("distancia", "Distância (km, opcional)")):
            campo(chave, rotulo)

        def salvar():
            dados = {chave: entrada.get() for chave, entrada in campos.items()}
            dados["tipo"] = "cardio" if cardio.get() else "forca"
            ok, mensagem = self.dados.salvar_exercicio(treino_id, e and e["id"], dados)
            if ok:
                janela.destroy()
                self._depois_de_saude()
            else:
                self._avisar(mensagem)

        def apagar():
            self.dados.remover_exercicio(treino_id, e["id"])
            janela.destroy()
            self._depois_de_saude()

        botoes = self._linha_saude(corpo, (10, 0))
        ctk.CTkButton(botoes, text="Salvar", command=salvar).pack(side="left")
        if e:
            self._contorno(botoes, "Apagar", apagar, 80).pack(side="left", padx=8)
        return janela

    def _janela_evolucao(self, e):
        janela, corpo = self._janela_simples(f"Evolução: {e['nome']}")
        vezes = self.dados.evolucao_do_exercicio(e["id"])
        if not vezes:
            ctk.CTkLabel(corpo, text="Aparece depois do primeiro treino concluído com este exercício.").pack()
        for dia, x in vezes:
            ctk.CTkLabel(corpo, text=f"{dia[8:]}/{dia[5:7]}   {texto_exercicio(x)}", anchor="w", width=260).pack(anchor="w")
        return janela
