"""Parte da camada de dados: saúde (água e academia).

ARQUIVO COMPARTILHADO entre o PC e o celular (idêntico nos dois).

Água: cada gole registrado é um evento "agua" (0 ponto); os pontos saem à parte, um evento "agua_pontos" por degrau
do dia, para os dois aparelhos não pontuarem o mesmo degrau duas vezes. Treino: a ficha é uma lista sincronizada
("treinos"); concluir grava um evento "treino" com o que foi feito (vale um por dia)."""

from datetime import date, timedelta

from regras import reconstruir, uuid

AGUA_DEGRAU = 500  # ml
AGUA_DEGRAUS = 4  # no máximo 4 degraus (2 L) pontuam: beber além disso não rende pontos
AGUA_PONTOS = 2  # por degrau, e mais uma vez ao bater a meta
AGUA_METAS = (1500, 2000, 2500, 3000, 3500, 4000)
TREINO_PONTOS = 30
CAMPOS_EXERCICIO = ("nome", "tipo", "series", "reps", "peso", "tempo", "distancia")


def texto_exercicio(e):
    """"3 × 12 · 20 kg" (força) ou "20 min · 3 km" (cardio)."""
    def n(v):
        return f"{v:g}".replace(".", ",")
    if e.get("tipo") == "cardio":
        partes = [f"{n(e['tempo'])} min" if e.get("tempo") else "", f"{n(e['distancia'])} km" if e.get("distancia") else ""]
    else:
        series = f"{n(e['series'])} × {n(e['reps'])}" if e.get("series") and e.get("reps") else ""
        partes = [series, f"{n(e['peso'])} kg" if e.get("peso") else ""]
    return " · ".join(p for p in partes if p)


class SaudeMixin:
    def _validos_do_dia(self, tipo, dia=None):
        dia = (dia or date.today()).isoformat()
        eventos = self.d["eventos"]
        cancelados = {e["ref"] for e in eventos if e["tipo"] == "desfazer"}
        return [e for e in eventos if e["tipo"] == tipo and e.get("dia") == dia and e["id"] not in cancelados]

    # ---- água ----
    @property
    def agua_meta(self):
        return self.d["config"]["agua_meta"]

    def definir_agua_meta(self, ml):
        if ml not in AGUA_METAS:
            return
        self.d["config"]["agua_meta"] = ml
        self._tocar_config("agua_meta")
        self._acertar_pontos_agua()
        self.salvar()

    def agua_do_dia(self, dia=None):
        return sum(e["ml"] for e in self._validos_do_dia("agua", dia))

    def agua_ultimos_dias(self, n=7):
        hoje = date.today()
        return [(d, self.agua_do_dia(d)) for d in (hoje - timedelta(days=i) for i in range(n - 1, -1, -1))]

    def _acertar_pontos_agua(self):
        """Dá os degraus que faltam e desfaz os que deixaram de valer (água desfeita ou meta mudada)."""
        total, meta, dia = self.agua_do_dia(), self.agua_meta, date.today().isoformat()
        devidos = {str(i) for i in range(1, min(AGUA_DEGRAUS, min(total, meta) // AGUA_DEGRAU) + 1)}
        if total >= meta:
            devidos.add("meta")
        dados = self._validos_do_dia("agua_pontos")
        for e in dados:
            if e["passo"] not in devidos:
                self._evento("desfazer", "Desfez pontos de água", -e["pontos"], ref=e["id"])
        for passo in sorted(devidos - {e["passo"] for e in dados}):
            texto = "Água: meta do dia batida" if passo == "meta" else f"Água: {int(passo) * AGUA_DEGRAU} ml no dia"
            self._evento("agua_pontos", texto, AGUA_PONTOS, dia=dia, passo=passo)
        reconstruir(self.d)

    def registrar_agua(self, ml):
        try:
            ml = int(ml)
        except (TypeError, ValueError):
            return False, "Informe a quantidade em ml."
        if not 1 <= ml <= 2000:
            return False, "Informe de 1 a 2000 ml por vez."
        self._evento("agua", f"Água: +{ml} ml", 0, ml=ml, dia=date.today().isoformat())
        antes = self.d["pontos"]
        self._acertar_pontos_agua()
        self.salvar()
        ganho = self.d["pontos"] - antes
        return True, f"+{ml} ml" + (f" · +{ganho} pontos" if ganho > 0 else "")

    def desfazer_agua(self):
        hoje = self._validos_do_dia("agua")
        if not hoje:
            return False
        self._evento("desfazer", "Desfez água", 0, ref=hoje[-1]["id"], oculto=True)
        self._acertar_pontos_agua()
        self.salvar()
        return True

    # ---- ficha de treino ----
    def treinos(self):
        return sorted(self.d["treinos"], key=lambda t: t["nome"].lower())

    def treinos_de_hoje(self):
        return [t for t in self.treinos() if date.today().weekday() in t.get("dias", [])]

    def salvar_treino(self, id_, nome, dias):
        nome = (nome or "").strip()
        if not nome:
            return None
        t = self._achar("treinos", id_) if id_ else None
        if t is None:
            t = {"id": uuid.uuid4().hex[:8], "exercicios": [], "arquivada": False}
            self.d["treinos"].append(t)
        t["nome"], t["dias"] = nome, sorted(set(dias))
        self._tocar(t)
        self.salvar()
        return t["id"]

    def remover_treino(self, id_):
        self._remover("treinos", id_)
        self.salvar()

    def salvar_exercicio(self, treino_id, ex_id, campos):
        """Cria (ex_id None) ou altera um exercício. Números aceitam vírgula; vazio = sem (ex.: sem peso)."""
        t = self._achar("treinos", treino_id)
        nome = str(campos.get("nome") or "").strip()
        if not t or not nome:
            return False, "Informe o nome do exercício."
        novo = {"nome": nome, "tipo": "cardio" if campos.get("tipo") == "cardio" else "forca"}
        for chave in ("series", "reps", "peso", "tempo", "distancia"):
            bruto = str(campos.get(chave) or "").strip().replace(",", ".")
            try:
                valor = float(bruto) if bruto else None
            except ValueError:
                return False, f"Valor inválido: {bruto}"
            if valor is not None and not 0 <= valor <= 10000:
                return False, f"Valor fora do limite: {bruto}"
            novo[chave] = None if not valor else (int(valor) if valor.is_integer() else valor)
        lista = [dict(e) for e in t["exercicios"]]
        atual = next((e for e in lista if e["id"] == ex_id), None)
        if atual is None:
            lista.append(dict(novo, id=uuid.uuid4().hex[:8]))
        else:
            atual.update(novo)
        t["exercicios"] = lista
        self._tocar(t)
        self.salvar()
        return True, ""

    def remover_exercicio(self, treino_id, ex_id):
        t = self._achar("treinos", treino_id)
        if t:
            t["exercicios"] = [e for e in t["exercicios"] if e["id"] != ex_id]
            self._tocar(t)
            self.salvar()

    # ---- o treino do dia ----
    def exercicios_feitos(self, treino_id):
        """Marcados hoje neste aparelho (ficam gravados: o celular pode fechar o app entre uma série e outra)."""
        a = self.d.get("treino_andamento") or {}
        return set(a.get(treino_id, [])) if a.get("dia") == date.today().isoformat() else set()

    def marcar_exercicio(self, treino_id, ex_id, feito):
        hoje = date.today().isoformat()
        a = self.d.get("treino_andamento") or {}
        if a.get("dia") != hoje:
            a = {"dia": hoje}
        ids = set(a.get(treino_id, []))
        ids.add(ex_id) if feito else ids.discard(ex_id)
        a[treino_id] = sorted(ids)
        self.d["treino_andamento"] = a
        self.salvar()

    def treino_feito_hoje(self):
        hoje = self._validos_do_dia("treino")
        return hoje[0] if hoje else None

    def concluir_treino(self, treino_id):
        t = self._achar("treinos", treino_id)
        if not t:
            return False, "Treino não encontrado."
        if self.treino_feito_hoje():
            return False, "Já há um treino concluído hoje."
        feitos = self.exercicios_feitos(treino_id)
        lista = [{k: e.get(k) for k in ("id",) + CAMPOS_EXERCICIO} for e in t["exercicios"] if e["id"] in feitos]
        if not lista:
            return False, "Marque ao menos um exercício feito."
        self._evento("treino", f"Treino: {t['nome']}", TREINO_PONTOS, treino=treino_id, exercicios=lista,
                     dia=date.today().isoformat())
        reconstruir(self.d)
        self.salvar()
        return True, f"Treino concluído: +{TREINO_PONTOS} pontos"

    def desfazer_treino(self):
        hoje = self._validos_do_dia("treino")
        for e in hoje:
            self._evento("desfazer", f"Desfez {e['descricao']}", -e["pontos"], ref=e["id"])
        if hoje:
            reconstruir(self.d)
            self.salvar()
        return bool(hoje)

    def evolucao_do_exercicio(self, ex_id, n=8):
        """[(dia, exercício como foi feito)] das últimas n vezes, da mais antiga à mais nova."""
        cancelados = {e["ref"] for e in self.d["eventos"] if e["tipo"] == "desfazer"}
        vezes = [(e["dia"], x) for e in self.d["eventos"] if e["tipo"] == "treino" and e["id"] not in cancelados
                 for x in e["exercicios"] if x["id"] == ex_id]
        return sorted(vezes, key=lambda v: v[0])[-n:]
