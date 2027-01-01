"""SaudeTela: aba Saúde do celular (água e academia)."""
import flet as ft

from dados_saude import AGUA_METAS, TREINO_PONTOS, texto_exercicio
from tela_base import bloco, txt

DIAS = ("Seg", "Ter", "Qua", "Qui", "Sex", "Sáb", "Dom")


def litros(ml):
    return f"{ml / 1000:.2f}".rstrip("0").rstrip(".").replace(".", ",") + " L"


class SaudeTela:
    saude_parte = "agua"

    def _cartao_saude(self, controles):
        return bloco(margin=ft.Margin.symmetric(horizontal=12, vertical=4), padding=12, border_radius=12,
                     bgcolor=ft.Colors.SURFACE_CONTAINER_HIGH, content=ft.Column(controles, spacing=8))

    def v_saude(self):
        def parte(nome, rotulo):
            botao = ft.FilledButton if self.saude_parte == nome else ft.OutlinedButton
            return botao(rotulo, key=f"saude_{nome}", expand=True, on_click=lambda e: self._trocar_saude(nome))

        conteudo = self._v_agua() if self.saude_parte == "agua" else self._v_academia()
        return ft.Column([ft.Container(ft.Row([parte("agua", "Água"), parte("academia", "Academia")]), padding=12),
                          ft.ListView(controls=conteudo, expand=True)], expand=True, spacing=0)

    def _trocar_saude(self, nome):
        self.saude_parte = nome
        self.render()

    def _depois_de_saude(self, mensagem=""):
        self.render()
        if mensagem:
            self.aviso(mensagem)

    # ---- água ----
    def _v_agua(self):
        total, meta = self.dados.agua_do_dia(), self.dados.agua_meta

        def beber(ml):
            _ok, mensagem = self.dados.registrar_agua(ml)
            self._depois_de_saude(mensagem)

        def desfazer(e):
            self.dados.desfazer_agua()
            self._depois_de_saude()

        def outro(e):
            campo = ft.TextField(label="Quantidade em ml", keyboard_type=ft.KeyboardType.NUMBER, autofocus=True)

            def salvar():
                ok, mensagem = self.dados.registrar_agua(campo.value)
                self.aviso(mensagem)
                return ok

            self.dialogo("Outra quantidade", campo, salvar, "Somar")

        def meta_dialogo(e):
            grupo = ft.RadioGroup(value=str(meta), content=ft.Column(
                [ft.Radio(value=str(m), label=litros(m)) for m in AGUA_METAS], tight=True))

            def salvar():
                self.dados.definir_agua_meta(int(grupo.value))

            self.dialogo("Meta do dia", grupo, salvar)

        hoje = self._cartao_saude([
            txt(f"{litros(total)} de {litros(meta)}", 28, True),
            ft.ProgressBar(value=min(1, total / meta), height=10),
            ft.Row([ft.FilledButton(f"+{ml}", key=f"agua_{ml}", expand=True, on_click=lambda e, v=ml: beber(v))
                    for ml in (200, 300, 500)]),
            ft.Row([ft.TextButton("Outro", on_click=outro), ft.TextButton("Desfazer", on_click=desfazer, disabled=not total),
                    ft.TextButton("Meta", on_click=meta_dialogo)], wrap=True),
            txt("2 pontos a cada 500 ml (até 2 L) e mais 2 ao bater a meta: no máximo 10 por dia.", 11,
                cor=ft.Colors.ON_SURFACE_VARIANT),
        ])
        dias = self._cartao_saude([txt("Últimos 7 dias", 14, True)] + [
            ft.Row([ft.Container(txt(f"{DIAS[d.weekday()]} {d:%d/%m}", 12), width=80),
                    ft.ProgressBar(value=min(1, ml / meta), height=8, expand=True),
                    ft.Container(txt(litros(ml), 12), width=52)])
            for d, ml in self.dados.agua_ultimos_dias()])
        return [hoje, dias]

    # ---- academia ----
    def _v_academia(self):
        feito = self.dados.treino_feito_hoje()
        itens = []
        if feito:
            def desfazer(e):
                self.dados.desfazer_treino()
                self._depois_de_saude()

            itens.append(self._cartao_saude([ft.Row([
                ft.Container(txt(f"{feito['descricao']} concluído hoje (+{feito['pontos']})", 13, True), expand=True),
                ft.TextButton("Desfazer", on_click=desfazer)])]))
        treinos = self.dados.treinos()
        hoje = {t["id"] for t in self.dados.treinos_de_hoje()}
        for t in sorted(treinos, key=lambda t: t["id"] not in hoje):
            itens.append(self._cartao_treino(t, t["id"] in hoje, bool(feito)))
        if not treinos:
            itens.append(ft.Container(txt("Crie um treino, escolha os dias e adicione os exercícios.", 13,
                                          cor=ft.Colors.ON_SURFACE_VARIANT), padding=16))
        itens.append(ft.Container(ft.OutlinedButton("+ Novo treino", key="novo_treino",
                                                    on_click=lambda e: self.dialogo_treino(None)), padding=12))
        return itens

    def _cartao_treino(self, t, de_hoje, ja_feito):
        feitos = self.dados.exercicios_feitos(t["id"])
        dias = ", ".join(DIAS[d] for d in t.get("dias", [])) or "sem dia fixo"
        linhas = [ft.Row([
            ft.Column([txt(t["nome"], 15, True), txt(dias + (" · HOJE" if de_hoje else ""), 11)], spacing=0, expand=True),
            ft.IconButton(ft.Icons.EDIT_OUTLINED, on_click=lambda e: self.dialogo_treino(t))])]
        for ex in t["exercicios"]:
            linhas.append(ft.Row([
                ft.Checkbox(value=ex["id"] in feitos, disabled=ja_feito,
                            on_change=lambda e, i=ex["id"]: self.dados.marcar_exercicio(t["id"], i, bool(e.control.value))),
                ft.Column([txt(ex["nome"], 14), txt(texto_exercicio(ex), 12, cor=ft.Colors.ON_SURFACE_VARIANT)],
                          spacing=0, expand=True),
                ft.IconButton(ft.Icons.SHOW_CHART, on_click=lambda e, x=ex: self.dialogo_evolucao(x)),
                ft.IconButton(ft.Icons.EDIT_OUTLINED, on_click=lambda e, x=ex: self.dialogo_exercicio(t["id"], x))]))

        def concluir(e):
            _ok, mensagem = self.dados.concluir_treino(t["id"])
            self._depois_de_saude(mensagem)

        linhas.append(ft.Row([
            ft.FilledButton(f"Concluir (+{TREINO_PONTOS})", disabled=ja_feito, on_click=concluir,
                            key=f"concluir_treino_{t['nome']}"),
            ft.TextButton("+ Exercício", on_click=lambda e: self.dialogo_exercicio(t["id"], None))], wrap=True))
        return self._cartao_saude(linhas)

    def dialogo_treino(self, t):
        nome = ft.TextField(label="Nome (ex.: A: peito e tríceps)", value=t["nome"] if t else "")
        dias = [ft.Checkbox(label=r, value=bool(t) and i in t.get("dias", [])) for i, r in enumerate(DIAS)]
        apagar = ft.Checkbox(label="Apagar este treino e seus exercícios", value=False, visible=bool(t))

        def salvar():
            if apagar.value:
                self.dados.remover_treino(t["id"])
                return True
            if not self.dados.salvar_treino(t and t["id"], nome.value, [i for i, c in enumerate(dias) if c.value]):
                self.aviso("Informe o nome do treino.")
                return False
            return True

        self.dialogo("Editar treino" if t else "Novo treino",
                     ft.Column([nome, ft.Row(dias, wrap=True), apagar], tight=True), salvar)

    def dialogo_exercicio(self, treino_id, ex):
        def campo(chave, rotulo, numero=True):
            valor = (ex or {}).get(chave)
            return ft.TextField(label=rotulo, value="" if not valor else str(valor).replace(".", ",") if numero else valor,
                                keyboard_type=ft.KeyboardType.NUMBER if numero else None)

        campos = {"nome": campo("nome", "Exercício", False)}
        cardio = ft.Checkbox(label="É cardio (sem peso)", value=bool(ex) and ex["tipo"] == "cardio")
        for chave, rotulo in (("series", "Séries"), ("reps", "Repetições"), ("peso", "Peso (kg, opcional)"),
                              ("tempo", "Tempo (min, cardio)"), ("distancia", "Distância (km, opcional)")):
            campos[chave] = campo(chave, rotulo)
        apagar = ft.Checkbox(label="Apagar este exercício", value=False, visible=bool(ex))

        def salvar():
            if apagar.value:
                self.dados.remover_exercicio(treino_id, ex["id"])
                return True
            valores = {chave: c.value for chave, c in campos.items()}
            valores["tipo"] = "cardio" if cardio.value else "forca"
            ok, mensagem = self.dados.salvar_exercicio(treino_id, ex and ex["id"], valores)
            if not ok:
                self.aviso(mensagem)
            return ok

        self.dialogo("Editar exercício" if ex else "Novo exercício",
                     ft.Column([campos["nome"], cardio] + [campos[c] for c in
                               ("series", "reps", "peso", "tempo", "distancia")] + [apagar], tight=True), salvar)

    def dialogo_evolucao(self, ex):
        vezes = self.dados.evolucao_do_exercicio(ex["id"])
        linhas = [txt(f"{dia[8:]}/{dia[5:7]}   {texto_exercicio(x)}", 14) for dia, x in vezes] or [
            txt("Aparece depois do primeiro treino concluído com este exercício.", 13)]
        self.dialogo(ex["nome"], ft.Column(linhas, tight=True), lambda: True, "Fechar")
