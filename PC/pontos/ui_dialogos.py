"""Janelas de diálogo (repetição, tarefa, recompensa, ajuste de imagem) e os campos que só elas usam."""

import logging
import customtkinter as ctk
import tkinter as tk
import ui_avisos as avisos
from PIL import Image, ImageEnhance, ImageOps, ImageTk
from dados import (
    caixa_maxima, caixa_valida, custo_por_preco, DIAS_CURTOS, DIFICULDADES, fmt_data_br, fmt_num, hora_valida,
    FOTO_PROPORCAO, intervalo_valido, limite_semanal, limite_valido, parse_data_br, parse_reais,
    PERIODOS_LIMITE, TIPOS, UNIDADES, fmt_quantidade, quantidade_valida,
)
from datetime import date
from ui_base import caminho_icone, chave_por_rotulo, TEXTO, TITULO


class DialogoBase(ctk.CTkToplevel):
    """Base das janelinhas: modal, centralizada, com o ícone da moeda e Esc para fechar."""

    def __init__(self, pai, titulo):
        super().__init__(pai)
        self.pai = pai
        self.title(titulo)
        self.resizable(False, False)
        self.transient(pai)
        self.resultado = None
        self.confirmado = False
        self.bind("<Escape>", lambda e: self.destroy())
        self.corpo = ctk.CTkFrame(self, fg_color="transparent")
        self.corpo.pack(fill="both", expand=True, padx=18, pady=(16, 4))

    def botoes(self):
        barra = ctk.CTkFrame(self, fg_color="transparent")
        barra.pack(fill="x", padx=18, pady=(8, 16))
        ctk.CTkButton(barra, text="Salvar", width=100, command=self._ok).pack(side="right")
        ctk.CTkButton(
            barra, text="Cancelar", width=100, fg_color="transparent", border_width=1,
            text_color=TEXTO, command=self.destroy,
        ).pack(side="right", padx=(0, 8))

    def finalizar(self, foco=None):
        self.update_idletasks()
        x = self.pai.winfo_rootx() + (self.pai.winfo_width() - self.winfo_width()) // 2
        y = self.pai.winfo_rooty() + 120
        self.geometry(f"+{max(x, 0)}+{max(y, 0)}")
        self.after(120, lambda: self._foco(foco))
        self.after(260, self._icone)

    def _foco(self, alvo):
        try:
            self.grab_set()
            self.focus_force()
            if alvo is not None:
                alvo.focus()
                if isinstance(alvo, ctk.CTkEntry):
                    alvo.select_range(0, "end")
        except Exception:
            logging.debug("Ignorado em _foco (ui_dialogos.py)", exc_info=True)

    def _icone(self):
        try:
            self.iconbitmap(caminho_icone())
        except Exception:
            logging.debug("Ignorado em _icone (ui_dialogos.py)", exc_info=True)

    def _ok(self):
        raise NotImplementedError

class SeletorDias(ctk.CTkFrame):
    """Sete caixinhas (Seg a Dom). Nenhuma (ou todas) marcada = todos os dias."""

    def __init__(self, pai, dias=()):
        super().__init__(pai, fg_color="transparent")
        self.vars = []
        self.caixas = []
        for i, nome in enumerate(DIAS_CURTOS):
            var = ctk.BooleanVar(value=i in (dias or ()))
            caixa = ctk.CTkCheckBox(self, text=nome, variable=var, width=62, checkbox_width=20, checkbox_height=20)
            caixa.grid(row=0, column=i, padx=2)
            self.vars.append(var)
            self.caixas.append(caixa)

    def valor(self):
        dias = [i for i, v in enumerate(self.vars) if v.get()]
        return [] if len(dias) == 7 else dias

    def ativar(self, ativo):
        for caixa in self.caixas:
            caixa.configure(state="normal" if ativo else "disabled")

class PainelRepeticao(ctk.CTkFrame):
    """Como uma recorrente se repete: em dias da semana (Seg a Dom), 'a cada N dias/semanas/meses'
    (ex.: trocar a toalha de 3 em 3 dias, a escova de 3 em 3 meses) ou 'até N vezes por dia/semana/mês'
    (em qualquer dia, até mais de uma vez no mesmo dia)."""

    MODOS = ("Dias da semana", "A cada N dias/meses", "Até N vezes")
    _ROTULO_POR = {"dia": "dia", "semana": "semana", "mes": "mês"}

    def __init__(self, pai, dias=(), intervalo=None, limite=None):
        super().__init__(pai, fg_color="transparent")
        iv = intervalo_valido(intervalo)
        lim = limite_valido(limite)
        self.modo = ctk.CTkSegmentedButton(self, values=list(self.MODOS), command=self._modo_mudou)
        self.modo.pack(anchor="w", pady=(0, 8))
        self.area = ctk.CTkFrame(self, fg_color="transparent")
        self.area.pack(fill="x")

        self.quadro_dias = ctk.CTkFrame(self.area, fg_color="transparent")
        self.seletor = SeletorDias(self.quadro_dias, dias)
        self.seletor.pack(anchor="w")
        ctk.CTkLabel(
            self.quadro_dias, text="Sem nenhum dia marcado, a tarefa aparece todos os dias.",
            text_color="gray", anchor="w",
        ).pack(fill="x", pady=(6, 0))

        self.quadro_iv = ctk.CTkFrame(self.area, fg_color="transparent")
        linha = ctk.CTkFrame(self.quadro_iv, fg_color="transparent")
        linha.pack(anchor="w")
        ctk.CTkLabel(linha, text="A cada").pack(side="left", padx=(0, 6))
        self.ent_cada = ctk.CTkEntry(linha, width=56, justify="center")
        self.ent_cada.insert(0, str(iv["cada"]) if iv else "3")
        self.ent_cada.pack(side="left")
        self.menu_unidade = ctk.CTkOptionMenu(linha, values=list(UNIDADES), width=100)
        self.menu_unidade.set(iv["unidade"] if iv else "dias")
        self.menu_unidade.pack(side="left", padx=6)
        linha2 = ctk.CTkFrame(self.quadro_iv, fg_color="transparent")
        linha2.pack(anchor="w", pady=(8, 0))
        ctk.CTkLabel(linha2, text="Primeira vez em").pack(side="left", padx=(0, 6))
        self.ent_inicio = ctk.CTkEntry(linha2, width=110, justify="center", placeholder_text="dd/mm/aaaa")
        self.ent_inicio.insert(0, fmt_data_br(date.fromisoformat(iv["inicio"]) if iv else date.today()))
        self.ent_inicio.pack(side="left")
        ctk.CTkLabel(
            self.quadro_iv, anchor="w", justify="left", text_color="gray", wraplength=430,
            text="A tarefa aparece a partir dessa data e, depois de feita, só volta passado o intervalo "
                 "(se você atrasar, conta a partir de quando fez). Ela não entra na sequência diária.",
        ).pack(fill="x", pady=(8, 0))

        self.quadro_lim = ctk.CTkFrame(self.area, fg_color="transparent")
        linha3 = ctk.CTkFrame(self.quadro_lim, fg_color="transparent")
        linha3.pack(anchor="w")
        ctk.CTkLabel(linha3, text="No máximo").pack(side="left", padx=(0, 6))
        self.ent_vezes = ctk.CTkEntry(linha3, width=56, justify="center")
        self.ent_vezes.insert(0, str(lim["vezes"]) if lim else "5")
        self.ent_vezes.pack(side="left")
        ctk.CTkLabel(linha3, text="vezes por").pack(side="left", padx=6)
        self.menu_por = ctk.CTkOptionMenu(linha3, values=[self._ROTULO_POR[p] for p in PERIODOS_LIMITE], width=100)
        self.menu_por.set(self._ROTULO_POR[lim["por"]] if lim else "semana")
        self.menu_por.pack(side="left")
        ctk.CTkLabel(
            self.quadro_lim, anchor="w", justify="left", text_color="gray", wraplength=430,
            text="Vale em qualquer dia e dá para fazer mais de uma vez no mesmo dia, até o limite do período. "
                 "Cada vez vale os pontos da tarefa. Ela não entra na sequência diária.",
        ).pack(fill="x", pady=(8, 0))
        self.modo.set(self.MODOS[2] if lim else (self.MODOS[1] if iv else self.MODOS[0]))
        self._modo_mudou(self.modo.get())

    def _modo_mudou(self, rotulo):
        for quadro in (self.quadro_dias, self.quadro_iv, self.quadro_lim):
            quadro.pack_forget()
        quadro = {self.MODOS[1]: self.quadro_iv, self.MODOS[2]: self.quadro_lim}.get(rotulo, self.quadro_dias)
        quadro.pack(fill="x")

    def ativar(self, ativo):
        estado = "normal" if ativo else "disabled"
        self.modo.configure(state=estado)
        self.seletor.ativar(ativo)
        for w in (self.ent_cada, self.ent_inicio, self.menu_unidade, self.ent_vezes, self.menu_por):
            w.configure(state=estado)

    def valor(self):
        """{'dias': [...], 'intervalo': None | {...}, 'limite': None | {...}} ou None se algum campo estiver inválido."""
        if self.modo.get() == self.MODOS[2]:
            try:
                vezes = int(self.ent_vezes.get().strip())
                if not 1 <= vezes <= 99:
                    raise ValueError
            except ValueError:
                avisos.aviso(TITULO, "Em “No máximo”, informe um número inteiro de 1 a 99.", parent=self.winfo_toplevel())
                return None
            por = next(k for k, v in self._ROTULO_POR.items() if v == self.menu_por.get())
            return {"dias": [], "intervalo": None, "limite": {"vezes": vezes, "por": por}}
        if self.modo.get() != self.MODOS[1]:
            return {"dias": self.seletor.valor(), "intervalo": None, "limite": None}
        try:
            cada = int(self.ent_cada.get().strip())
            if not 1 <= cada <= 999:
                raise ValueError
        except ValueError:
            avisos.aviso(TITULO, "Em “A cada”, informe um número inteiro de 1 a 999.", parent=self.winfo_toplevel())
            return None
        inicio = parse_data_br(self.ent_inicio.get())
        if inicio is None:
            avisos.aviso(TITULO, "Informe a data da primeira vez como dd/mm/aaaa.", parent=self.winfo_toplevel())
            return None
        return {"dias": [], "intervalo": {"cada": cada, "unidade": self.menu_unidade.get(), "inicio": inicio.isoformat()}, "limite": None}

class DialogoDias(DialogoBase):
    """Escolha da repetição de uma tarefa recorrente (usada ao criar uma tarefa)."""

    def __init__(self, pai, dias, intervalo=None, limite=None):
        super().__init__(pai, "Repetição da tarefa")
        ctk.CTkLabel(self.corpo, text="Quando esta tarefa aparece?", anchor="w").pack(fill="x", pady=(0, 8))
        self.painel = PainelRepeticao(self.corpo, dias, intervalo, limite)
        self.painel.pack(fill="x")
        self.botoes()
        self.finalizar()

    def _ok(self):
        valor = self.painel.valor()
        if valor is None:
            return
        self.resultado = valor
        self.confirmado = True
        self.destroy()

class CampoVezesSemana(ctk.CTkFrame):
    """'Até [N] vezes por semana' de uma tarefa semanal (1 = semanal comum, feita uma vez)."""

    def __init__(self, pai, limite=None):
        super().__init__(pai, fg_color="transparent")
        lim = limite_semanal(limite)
        ctk.CTkLabel(self, text="Até").pack(side="left", padx=(0, 6))
        self.ent_vezes = ctk.CTkEntry(self, width=56, justify="center")
        self.ent_vezes.insert(0, str(lim["vezes"]) if lim else "1")
        self.ent_vezes.pack(side="left")
        ctk.CTkLabel(self, text="vez(es) por semana").pack(side="left", padx=6)

    def ativar(self, ativo):
        self.ent_vezes.configure(state="normal" if ativo else "disabled")

    def valor(self):
        """{'vezes': N, 'por': 'semana'} (N >= 2), None para 1 vez, ou False se o número for inválido."""
        try:
            vezes = int(self.ent_vezes.get().strip())
            if not 1 <= vezes <= 99:
                raise ValueError
        except ValueError:
            avisos.aviso(TITULO, "Informe quantas vezes por semana: um número inteiro de 1 a 99.",
                                   parent=self.winfo_toplevel())
            return False
        return limite_semanal({"vezes": vezes, "por": "semana"})


class DialogoVezesSemana(DialogoBase):
    """Quantas vezes por semana uma tarefa semanal pode ser feita (usada ao criar uma tarefa)."""

    def __init__(self, pai, limite=None):
        super().__init__(pai, "Vezes por semana")
        ctk.CTkLabel(self.corpo, text="Quantas vezes esta tarefa pode ser feita por semana?", anchor="w").pack(
            fill="x", pady=(0, 8))
        self.campo = CampoVezesSemana(self.corpo, limite)
        self.campo.pack(anchor="w")
        ctk.CTkLabel(
            self.corpo, anchor="w", justify="left", text_color="gray", wraplength=400,
            text="Com 1, é uma semanal comum (concluída, ela pode ser reativada se você quiser fazer de novo). "
                 "Com 2 ou mais, cada vez vale os pontos da tarefa, até o limite da semana.",
        ).pack(fill="x", pady=(8, 0))
        self.campo.ent_vezes.bind("<Return>", lambda e: self._ok())
        self.botoes()
        self.finalizar(self.campo.ent_vezes)

    def _ok(self):
        valor = self.campo.valor()
        if valor is False:
            return
        self.resultado = valor
        self.confirmado = True
        self.destroy()


class DialogoTarefa(DialogoBase):
    """Edita nome, tipo, dificuldade e (para recorrentes) a repetição: dias da semana ou intervalo."""

    def __init__(self, pai, tarefa):
        super().__init__(pai, "Editar tarefa")
        c = self.corpo
        ctk.CTkLabel(c, text="Nome", anchor="w").pack(fill="x")
        self.ent_nome = ctk.CTkEntry(c, width=440)
        self.ent_nome.insert(0, tarefa["nome"])
        self.ent_nome.pack(pady=(2, 10))
        self.ent_nome.bind("<Return>", lambda e: self._ok())

        linha = ctk.CTkFrame(c, fg_color="transparent")
        linha.pack(fill="x", pady=(0, 10))
        ctk.CTkLabel(linha, text="Tipo").pack(side="left", padx=(0, 6))
        self.menu_tipo = ctk.CTkOptionMenu(linha, values=list(TIPOS.values()), width=110, command=self._tipo_mudou)
        self.menu_tipo.set(TIPOS[tarefa["tipo"]])
        self.menu_tipo.pack(side="left")
        ctk.CTkLabel(linha, text="Dificuldade").pack(side="left", padx=(18, 6))
        self.menu_dif = ctk.CTkOptionMenu(linha, values=list(DIFICULDADES.values()), width=110)
        self.menu_dif.set(DIFICULDADES[tarefa["dificuldade"]])
        self.menu_dif.pack(side="left")

        ctk.CTkLabel(c, text="Repetição (só recorrentes)", anchor="w").pack(fill="x")
        self.painel = PainelRepeticao(c, tarefa.get("dias", []), tarefa.get("intervalo"), tarefa.get("limite"))
        self.painel.pack(fill="x", pady=(4, 0))
        ctk.CTkLabel(c, text="Vezes por semana (só semanais)", anchor="w").pack(fill="x", pady=(10, 0))
        self.vezes_semana = CampoVezesSemana(c, tarefa.get("limite") if tarefa["tipo"] == "semanal" else None)
        self.vezes_semana.pack(anchor="w", pady=(4, 0))
        extras = ctk.CTkFrame(c, fg_color="transparent")
        extras.pack(fill="x", pady=(10, 0))
        ctk.CTkLabel(extras, text="Lembrete às").pack(side="left", padx=(0, 6))
        self.ent_lembrete = ctk.CTkEntry(extras, width=70, placeholder_text="08:00")
        if tarefa.get("lembrete"):
            self.ent_lembrete.insert(0, tarefa["lembrete"])
        self.ent_lembrete.pack(side="left")
        self.var_evitar = ctk.BooleanVar(value=bool(tarefa.get("evitar")))
        ctk.CTkCheckBox(extras, text="Hábito a evitar (marcar tira pontos)", variable=self.var_evitar,
                        command=lambda: self._tipo_mudou(self.menu_tipo.get())).pack(side="left", padx=(18, 0))
        qtd = quantidade_valida(tarefa.get("quantidade"))
        linha_qtd = ctk.CTkFrame(c, fg_color="transparent")
        linha_qtd.pack(fill="x", pady=(8, 0))
        ctk.CTkLabel(linha_qtd, text="Quantidade: meta").pack(side="left", padx=(0, 6))
        self.ent_meta = ctk.CTkEntry(linha_qtd, width=80, placeholder_text="2000")
        if qtd:
            self.ent_meta.insert(0, fmt_quantidade(qtd["meta"]))
        self.ent_meta.pack(side="left")
        ctk.CTkLabel(linha_qtd, text="unidade").pack(side="left", padx=(10, 6))
        self.ent_unidade = ctk.CTkEntry(linha_qtd, width=80, placeholder_text="ml")
        if qtd and qtd["unidade"]:
            self.ent_unidade.insert(0, qtd["unidade"])
        self.ent_unidade.pack(side="left")
        ctk.CTkLabel(c, text="Opcional: você registra quanto fez (+500 ml, +5 páginas) e ela conclui ao chegar na meta "
                             "(no dia, na semana ou no total, conforme o tipo). Não vale com “até N vezes”.",
                     anchor="w", justify="left", wraplength=440, text_color="gray", font=ctk.CTkFont(size=11)).pack(fill="x")
        self.lbl_erro_extras = ctk.CTkLabel(c, text="", text_color=("#a33", "#e88"), anchor="w")
        self.lbl_erro_extras.pack(fill="x")
        ctk.CTkLabel(c, text="Subtarefas (opcional, uma por linha)", anchor="w").pack(fill="x", pady=(4, 0))
        self.txt_subtarefas = ctk.CTkTextbox(c, width=440, height=96)
        self.txt_subtarefas.insert("1.0", "\n".join(s["nome"] for s in tarefa.get("subtarefas") or []))
        self.txt_subtarefas.pack(pady=(2, 0))
        ctk.CTkLabel(c, text="Marcar a última conclui a tarefa. Elas recomeçam a cada dia/semana.", anchor="w",
                     text_color="gray", font=ctk.CTkFont(size=11)).pack(fill="x")
        ctk.CTkLabel(c, text="Anotações (opcional: detalhes, links, endereço…)", anchor="w").pack(fill="x", pady=(10, 0))
        self.txt_notas = ctk.CTkTextbox(c, width=440, height=80, wrap="word")
        self.txt_notas.insert("1.0", tarefa.get("notas") or "")
        self.txt_notas.pack(pady=(2, 0))
        ctk.CTkLabel(c, text="Complementar: abrir depois de concluir outra tarefa", anchor="w").pack(fill="x", pady=(10, 0))
        linha_gatilho = ctk.CTkFrame(c, fg_color="transparent")
        linha_gatilho.pack(anchor="w", pady=(2, 0))
        self.origens = {"Nenhuma": None}
        for o in pai.dados.origens_de_gatilho(tarefa["id"]):
            self.origens[o["nome"] if o["nome"] not in self.origens else f"{o['nome']} ({o['id']})"] = o["id"]
        gatilho = tarefa.get("gatilho") or {}
        self.menu_origem = ctk.CTkOptionMenu(linha_gatilho, values=list(self.origens), width=240)
        self.menu_origem.set(next((n for n, i in self.origens.items() if i == gatilho.get("tarefa")), "Nenhuma"))
        self.menu_origem.pack(side="left")
        ctk.CTkLabel(linha_gatilho, text="feita").pack(side="left", padx=8)
        self.ent_vezes_gatilho = ctk.CTkEntry(linha_gatilho, width=50)
        self.ent_vezes_gatilho.insert(0, str(gatilho.get("vezes", 1)))
        self.ent_vezes_gatilho.pack(side="left")
        ctk.CTkLabel(linha_gatilho, text="vez(es)").pack(side="left", padx=8)
        self._tipo_mudou(self.menu_tipo.get())
        self.botoes()
        self.finalizar(self.ent_nome)

    def _tipo_mudou(self, rotulo):
        evitar = bool(getattr(self, "var_evitar", None) and self.var_evitar.get())
        self.painel.ativar(rotulo == TIPOS["diaria"] and not evitar)
        self.vezes_semana.ativar(rotulo == TIPOS["semanal"] and not evitar)
        self.menu_tipo.configure(state="disabled" if evitar else "normal")

    def _ok(self):
        nome = self.ent_nome.get().strip()
        if not nome:
            return
        texto_hora = self.ent_lembrete.get().strip()
        lembrete = hora_valida(texto_hora)
        if texto_hora and not lembrete:
            self.lbl_erro_extras.configure(text="Hora do lembrete inválida (use, por exemplo, 08:00 ou 21h30).")
            return
        texto_meta = self.ent_meta.get().strip()
        quantidade = quantidade_valida({"meta": texto_meta, "unidade": self.ent_unidade.get()}) if texto_meta else None
        if texto_meta and not quantidade:
            self.lbl_erro_extras.configure(text="Meta da quantidade: um número maior que zero (ex.: 2000 ou 1,5).")
            return
        if self.var_evitar.get():
            self.resultado = {"nome": nome, "tipo": "outra", "dificuldade": chave_por_rotulo(DIFICULDADES, self.menu_dif.get()),
                              "dias": [], "intervalo": None, "limite": None, "subtarefas": [], "lembrete": lembrete,
                              "evitar": True, "notas": self.txt_notas.get("1.0", "end"), "quantidade": None}
            self.confirmado = True
            self.destroy()
            return
        tipo = chave_por_rotulo(TIPOS, self.menu_tipo.get())
        repeticao = {"dias": [], "intervalo": None, "limite": None}
        if tipo == "diaria":
            repeticao = self.painel.valor()
            if repeticao is None:
                return
        elif tipo == "semanal":
            limite = self.vezes_semana.valor()
            if limite is False:
                return
            repeticao["limite"] = limite
        self.resultado = {
            "nome": nome,
            "tipo": tipo,
            "dificuldade": chave_por_rotulo(DIFICULDADES, self.menu_dif.get()),
            "subtarefas": self.txt_subtarefas.get("1.0", "end").splitlines(),
            "lembrete": lembrete,
            "evitar": False,
            "notas": self.txt_notas.get("1.0", "end"),
            "quantidade": quantidade,
            **repeticao,
        }
        self.gatilho = (self.origens.get(self.menu_origem.get()), self.ent_vezes_gatilho.get())  # salvo à parte
        self.confirmado = True
        self.destroy()

class CampoCusto(ctk.CTkFrame):
    """Dois campos ligados: custo em pontos e preço em R$ (digitar em um preenche o outro).
    Se o último a ser digitado foi o R$, o preço fica 'ancorado': os pontos acompanham a taxa."""

    def __init__(self, pai, taxa, moeda, custo=None, preco=None):
        super().__init__(pai, fg_color="transparent")
        self.taxa = taxa
        self.ancora = "reais" if preco else "pontos"
        self._ult = {"custo": "", "reais": ""}
        ctk.CTkLabel(self, text="", image=moeda).pack(side="left", padx=(0, 4))
        self.ent_custo = ctk.CTkEntry(self, placeholder_text="Pontos", width=80)
        self.ent_custo.pack(side="left", padx=3)
        ctk.CTkLabel(self, text="=", text_color="gray").pack(side="left", padx=3)
        self.ent_reais = ctk.CTkEntry(self, placeholder_text="R$ 0,00", width=100)
        self.ent_reais.pack(side="left", padx=3)
        if custo:
            self._escrever(self.ent_custo, "custo", str(custo))
            self._escrever(self.ent_reais, "reais", fmt_num(preco if preco else custo * taxa))
        self.ent_custo.bind("<KeyRelease>", self._custo_digitado)
        self.ent_reais.bind("<KeyRelease>", self._reais_digitado)

    def _escrever(self, entrada, chave, texto):
        entrada.delete(0, "end")
        if texto:
            entrada.insert(0, texto)
        self._ult[chave] = texto

    def _ler_custo(self):
        try:
            valor = int(self.ent_custo.get().strip())
        except ValueError:
            return None
        return valor if valor > 0 else None

    def _custo_digitado(self, _evento=None):
        texto = self.ent_custo.get().strip()
        if texto == self._ult["custo"]:  # Tab, setas etc. não contam
            return
        self._ult["custo"] = texto
        self.ancora = "pontos"
        custo = self._ler_custo()
        self._escrever(self.ent_reais, "reais", fmt_num(custo * self.taxa) if custo else "")

    def _reais_digitado(self, _evento=None):
        texto = self.ent_reais.get().strip()
        if texto == self._ult["reais"]:
            return
        self._ult["reais"] = texto
        self.ancora = "reais"
        preco = parse_reais(texto)
        self._escrever(self.ent_custo, "custo", str(custo_por_preco(preco, self.taxa)) if preco else "")

    def valores(self):
        """(custo em pontos ou None, preço em R$ se ancorado ou None)."""
        custo = self._ler_custo()
        preco = parse_reais(self.ent_reais.get()) if self.ancora == "reais" else None
        if preco:
            custo = custo_por_preco(preco, self.taxa)
        return custo, preco

    def limpar(self):
        self.ent_custo.delete(0, "end")
        self.ent_reais.delete(0, "end")
        self._ult = {"custo": "", "reais": ""}
        self.ancora = "pontos"

class DialogoAjusteImagem(DialogoBase):
    """Ajuste da foto da recompensa (como na Steam): uma caixa 3:4 sobre a imagem inteira. Arraste a caixa para
    mover, os cantos para redimensionar; a roda do mouse e o controle de zoom também mudam o tamanho."""

    AREA = (560, 440)  # área de desenho (largura, altura)
    ALCA = 7  # metade do lado do quadradinho dos cantos
    MARGEM = 10  # folga em volta da imagem para os cantos não ficarem cortados
    PREVIA = (156, 208)

    def __init__(self, pai, caminho, caixa=None, titulo="Ajustar imagem"):
        super().__init__(pai, titulo)
        with Image.open(caminho) as im:
            im = ImageOps.exif_transpose(im)
            self.img = im.convert("RGB")
        self.iw, self.ih = self.img.size
        self.esc = min(self.AREA[0] / self.iw, self.AREA[1] / self.ih, 1.0)
        self.vw, self.vh = max(1, round(self.iw * self.esc)), max(1, round(self.ih * self.esc))
        self.vista = self.img.resize((self.vw, self.vh), Image.Resampling.LANCZOS)
        self.escura = ImageEnhance.Brightness(self.vista).enhance(0.35)
        self.wmax = min(self.iw, self.ih * FOTO_PROPORCAO)
        self.wmin = max(self.wmax * 0.1, 8.0)
        # caixa em pixels da imagem original: centro (cx, cy) e largura w (a altura é w / proporção)
        if not caixa_valida(caixa):
            caixa = caixa_maxima(self.iw, self.ih)
        w = max(self.wmin, min(self.wmax, (caixa[2] - caixa[0]) * self.iw))
        self.w = w
        self.cx = (caixa[0] + caixa[2]) / 2 * self.iw
        self.cy = (caixa[1] + caixa[3]) / 2 * self.ih
        self._limitar()
        self._acao = None  # ("mover", dx, dy) ou ("canto", ancora_x, ancora_y, sx, sy)

        c = self.corpo
        c.grid_columnconfigure(0, weight=1)
        self.tela = tk.Canvas(
            c, width=self.AREA[0] + 2 * self.MARGEM, height=self.AREA[1] + 2 * self.MARGEM,
            highlightthickness=0, bd=0, bg="#16181c",
        )
        self.tela.grid(row=0, column=0, rowspan=3, sticky="n")
        lateral = ctk.CTkFrame(c, fg_color="transparent")
        lateral.grid(row=0, column=1, sticky="n", padx=(16, 0))
        ctk.CTkLabel(lateral, text="Como vai ficar", anchor="w", text_color="gray").pack(fill="x")
        self.lbl_previa = ctk.CTkLabel(lateral, text="", width=self.PREVIA[0], height=self.PREVIA[1])
        self.lbl_previa.pack(pady=(4, 12))
        ctk.CTkLabel(lateral, text="Zoom", anchor="w", text_color="gray").pack(fill="x")
        self.zoom = ctk.CTkSlider(lateral, from_=0, to=1, width=self.PREVIA[0], command=self._zoom_slider)
        self.zoom.pack(pady=(2, 12))
        ctk.CTkButton(
            lateral, text="Maior área", width=self.PREVIA[0], fg_color="transparent", border_width=1,
            text_color=TEXTO, command=self._maior_area,
        ).pack()
        ctk.CTkLabel(
            lateral, anchor="w", justify="left", text_color="gray", wraplength=self.PREVIA[0],
            text="Arraste a caixa para mover. Arraste um canto ou use a roda do mouse para dar zoom.",
        ).pack(fill="x", pady=(12, 0))

        barra = ctk.CTkFrame(self, fg_color="transparent")
        barra.pack(fill="x", padx=18, pady=(8, 16))
        ctk.CTkButton(barra, text="Aplicar", width=100, command=self._ok).pack(side="right")
        ctk.CTkButton(
            barra, text="Cancelar", width=100, fg_color="transparent", border_width=1,
            text_color=TEXTO, command=self.destroy,
        ).pack(side="right", padx=(0, 8))

        self.tela.bind("<Button-1>", self._clique)
        self.tela.bind("<B1-Motion>", self._arrasto)
        self.tela.bind("<ButtonRelease-1>", lambda e: setattr(self, "_acao", None))
        self.tela.bind("<Motion>", self._cursor)
        self.tela.bind("<MouseWheel>", self._roda)
        self.tela.bind("<Button-4>", lambda e: self._zoom_em(1.06))
        self.tela.bind("<Button-5>", lambda e: self._zoom_em(1 / 1.06))
        self.bind("<Return>", lambda e: self._ok())
        self._desenhar()
        self.finalizar()

    # ----- geometria (em pixels da imagem original) -----
    @property
    def h(self):
        return self.w / FOTO_PROPORCAO

    def _limitar(self):
        self.w = max(self.wmin, min(self.wmax, self.w))
        self.cx = min(max(self.cx, self.w / 2), self.iw - self.w / 2)
        self.cy = min(max(self.cy, self.h / 2), self.ih - self.h / 2)

    def _caixa_px(self):
        return (self.cx - self.w / 2, self.cy - self.h / 2, self.cx + self.w / 2, self.cy + self.h / 2)

    def _caixa_tela(self):
        e, t, d, b = (v * self.esc for v in self._caixa_px())
        return e, t, d, b

    def _cantos(self):
        e, t, d, b = self._caixa_tela()
        return {"nw": (e, t), "ne": (d, t), "sw": (e, b), "se": (d, b)}

    def caixa(self):
        """Caixa final em frações da imagem (esq, topo, dir, base)."""
        e, t, d, b = self._caixa_px()
        return (e / self.iw, t / self.ih, d / self.iw, b / self.ih)

    # ----- desenho -----
    def _desenhar(self):
        e, t, d, b = (round(v) for v in self._caixa_tela())
        quadro = self.escura.copy()
        quadro.paste(self.vista.crop((e, t, d, b)), (e, t))
        self._foto_tk = ImageTk.PhotoImage(quadro)
        self.tela.delete("all")
        m = self.MARGEM
        self.tela.create_image(m, m, image=self._foto_tk, anchor="nw")
        self.tela.create_rectangle(e + m, t + m, d + m, b + m, outline="white", width=2)
        for x in (e + (d - e) / 3, e + 2 * (d - e) / 3):
            self.tela.create_line(x + m, t + m, x + m, b + m, fill="white", dash=(2, 4))
        for y in (t + (b - t) / 3, t + 2 * (b - t) / 3):
            self.tela.create_line(e + m, y + m, d + m, y + m, fill="white", dash=(2, 4))
        for x, y in self._cantos().values():
            self.tela.create_rectangle(
                x + m - self.ALCA, y + m - self.ALCA, x + m + self.ALCA, y + m + self.ALCA,
                fill="#1f6aa5", outline="white", width=1,
            )
        self.tela.configure(width=self.vw + 2 * m, height=self.vh + 2 * m)
        ce, ct, cd, cb = self._caixa_px()
        previa = self.img.crop((round(ce), round(ct), round(cd), round(cb))).resize(
            (self.PREVIA[0] * 2, self.PREVIA[1] * 2), Image.Resampling.LANCZOS
        )
        self._previa_ctk = ctk.CTkImage(light_image=previa, dark_image=previa, size=self.PREVIA)
        self.lbl_previa.configure(image=self._previa_ctk)
        faixa = self.wmax - self.wmin
        self.zoom.set(0 if faixa <= 0 else 1 - (self.w - self.wmin) / faixa)  # direita = mais zoom (caixa menor)

    # ----- mouse -----
    def _canto_em(self, x, y):
        x, y = x - self.MARGEM, y - self.MARGEM
        for nome, (cx, cy) in self._cantos().items():
            if abs(x - cx) <= self.ALCA + 3 and abs(y - cy) <= self.ALCA + 3:
                return nome
        return None

    def _cursor(self, ev):
        canto = self._canto_em(ev.x, ev.y)
        if canto:
            forma = "size_nw_se" if canto in ("nw", "se") else "size_ne_sw"
        else:
            e, t, d, b = self._caixa_tela()
            x, y = ev.x - self.MARGEM, ev.y - self.MARGEM
            forma = "fleur" if e <= x <= d and t <= y <= b else "arrow"
        try:
            self.tela.configure(cursor=forma)
        except tk.TclError:
            self.tela.configure(cursor="arrow")

    def _clique(self, ev):
        canto = self._canto_em(ev.x, ev.y)
        if canto:
            ex, ey = {"nw": (1, 1), "ne": (0, 1), "sw": (1, 0), "se": (0, 0)}[canto]  # canto oposto fica parado
            e, t, d, b = self._caixa_px()
            self._acao = ("canto", d if ex else e, b if ey else t, -1 if ex else 1, -1 if ey else 1)
            return
        e, t, d, b = self._caixa_tela()
        x, y = ev.x - self.MARGEM, ev.y - self.MARGEM
        if e <= x <= d and t <= y <= b:
            self._acao = ("mover", x / self.esc - self.cx, y / self.esc - self.cy)
        else:  # clicou fora: leva a caixa para lá
            self.cx, self.cy = x / self.esc, y / self.esc
            self._limitar()
            self._acao = ("mover", 0.0, 0.0)
            self._desenhar()

    def _arrasto(self, ev):
        if not self._acao:
            return
        mx, my = (ev.x - self.MARGEM) / self.esc, (ev.y - self.MARGEM) / self.esc
        if self._acao[0] == "mover":
            self.cx, self.cy = mx - self._acao[1], my - self._acao[2]
            self._limitar()
        else:
            _, ax, ay, sx, sy = self._acao
            folga_w = (self.iw - ax) if sx > 0 else ax
            folga_h = (self.ih - ay) if sy > 0 else ay
            w = max(abs(mx - ax), abs(my - ay) * FOTO_PROPORCAO)
            w = max(self.wmin, min(w, folga_w, folga_h * FOTO_PROPORCAO, self.wmax))
            self.w = w
            self.cx = ax + sx * w / 2
            self.cy = ay + sy * self.h / 2
        self._desenhar()

    def _roda(self, ev):
        self._zoom_em(1.06 if ev.delta > 0 else 1 / 1.06)

    def _zoom_em(self, fator):
        self.w = self.w / fator  # fator > 1 aproxima (caixa menor)
        self._limitar()
        self._desenhar()

    def _zoom_slider(self, valor):
        self.w = self.wmax - float(valor) * (self.wmax - self.wmin)
        self._limitar()
        self._desenhar()

    def _maior_area(self):
        self.w = self.wmax
        self.cx, self.cy = self.iw / 2, self.ih / 2
        self._limitar()
        self._desenhar()

    def _ok(self):
        self.resultado = tuple(round(v, 5) for v in self.caixa())
        self.confirmado = True
        self.destroy()

class DialogoRecompensa(DialogoBase):
    """Edita nome, custo (em pontos ou em R$) e se a recompensa é única ou repetível."""

    def __init__(self, pai, rec, taxa, moeda, ao_ajustar=None):
        super().__init__(pai, "Editar recompensa")
        c = self.corpo
        ctk.CTkLabel(c, text="Nome", anchor="w").pack(fill="x")
        self.ent_nome = ctk.CTkEntry(c, width=440)
        self.ent_nome.insert(0, rec["nome"])
        self.ent_nome.pack(pady=(2, 10))
        ctk.CTkLabel(c, text="Custo em pontos = preço em R$ (preencha um dos dois)", anchor="w").pack(fill="x")
        self.campo = CampoCusto(c, taxa, moeda, custo=rec["custo"], preco=rec.get("preco_reais"))
        self.campo.pack(anchor="w", pady=(2, 10))
        linha = ctk.CTkFrame(c, fg_color="transparent")
        linha.pack(fill="x")
        ctk.CTkLabel(linha, text="Resgate").pack(side="left", padx=(0, 6))
        self.menu_tipo = ctk.CTkOptionMenu(linha, values=["Única", "Repetível"], width=120,
                                           command=lambda _r: self._tipo_rec_mudou())
        self.menu_tipo.set("Repetível" if rec.get("repetivel") else "Única")
        self.menu_tipo.pack(side="left")
        lim = limite_valido(rec.get("limite")) or {}
        self.ent_limite = ctk.CTkEntry(linha, width=44, placeholder_text="—")
        if lim:
            self.ent_limite.insert(0, str(lim["vezes"]))
        ctk.CTkLabel(linha, text="  Limite: até").pack(side="left", padx=(12, 4))
        self.ent_limite.pack(side="left")
        ctk.CTkLabel(linha, text="vez(es)").pack(side="left", padx=4)
        self._por_limite = {"por dia": "dia", "por semana": "semana", "por mês": "mes"}
        self.menu_por = ctk.CTkOptionMenu(linha, values=list(self._por_limite), width=110)
        self.menu_por.set(next((k for k, v in self._por_limite.items() if v == lim.get("por")), "por semana"))
        self.menu_por.pack(side="left")
        ctk.CTkLabel(
            c, anchor="w", justify="left", text_color="gray", wraplength=440,
            text="Única: vai para “Resgatadas” depois de resgatar. Repetível: continua na lista. "
                 "Limite (só repetível; vazio = sem limite): por exemplo, até 1 vez por semana.",
        ).pack(fill="x", pady=(8, 0))
        self._tipo_rec_mudou()
        if ao_ajustar and rec.get("imagem"):
            linha_img = ctk.CTkFrame(c, fg_color="transparent")
            linha_img.pack(fill="x", pady=(10, 0))
            ctk.CTkLabel(linha_img, text="Imagem").pack(side="left", padx=(0, 6))
            ctk.CTkButton(
                linha_img, text="Ajustar recorte…", width=130, fg_color="transparent", border_width=1,
                text_color=TEXTO, command=lambda: ao_ajustar(rec["id"], self),
            ).pack(side="left")
            ctk.CTkLabel(
                linha_img, text="(aplica na hora)", text_color="gray", font=ctk.CTkFont(family="Roboto", size=11),
            ).pack(side="left", padx=8)
        self.botoes()
        self.finalizar(self.ent_nome)

    def _ok(self):
        nome = self.ent_nome.get().strip()
        custo, preco = self.campo.valores()
        if not nome or not custo:
            avisos.aviso(TITULO, "Informe o nome e o custo (em pontos ou em R$).", parent=self)
            return
        repetivel = self.menu_tipo.get() == "Repetível"
        texto = self.ent_limite.get().strip()
        limite = None
        if repetivel and texto:
            limite = limite_valido({"vezes": texto, "por": self._por_limite[self.menu_por.get()]})
            if not limite:
                avisos.aviso(TITULO, "O limite precisa ser um número de 1 a 99 (ou vazio, para não ter limite).",
                             parent=self)
                return
        self.resultado = {
            "nome": nome, "custo": custo, "preco": preco,
            "repetivel": repetivel,
            "limite": limite,
        }
        self.confirmado = True
        self.destroy()

    def _tipo_rec_mudou(self):
        estado = "normal" if self.menu_tipo.get() == "Repetível" else "disabled"
        self.ent_limite.configure(state=estado)
        self.menu_por.configure(state=estado)
