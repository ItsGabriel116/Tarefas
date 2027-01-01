"""Parte da camada de dados: nucleo.

ARQUIVO COMPARTILHADO entre o PC e o celular (idêntico nos dois)."""

import copy
from datetime import date, datetime, timedelta

from regras import (gatilho_feitas,
    agora, duplicados_atuais, inicio_da_semana, instante, reconstruir, uuid,
)


class NucleoMixin:
    @property
    def pontos(self):
        return self.d["pontos"]

    @property
    def taxa(self):
        return self.d["config"]["taxa_ponto"]

    def _evento(self, tipo, descricao, pontos, **extra):
        ts = agora()
        anterior = getattr(self, "_ts_ultimo_evento", None)
        if anterior is not None and ts <= anterior[0]:
            # no mesmo milissegundo do anterior (ex.: a conclusão e o bônus): 1 ms depois, para a ordem dos eventos
            # deste aparelho ser a ordem em que foram feitos ("o último registro" é mesmo o último)
            ts = (anterior[1] + timedelta(milliseconds=1)).isoformat(timespec="milliseconds")
        self._ts_ultimo_evento = (ts, datetime.fromisoformat(ts))
        e = {
            "id": uuid.uuid4().hex, "ts": ts, "dispositivo": self.d["dispositivo_id"],
            "tipo": tipo, "descricao": descricao, "pontos": pontos,
        }
        e.update(extra)
        if tipo == "concluir":
            t = next((x for x in self.d["tarefas"] if x["id"] == e.get("tarefa")), None)
            if t and t.get("gatilho"):
                marcado = t.pop("gatilho_marcado", None)
                e["consumiu"] = gatilho_feitas(self.d, t) if marcado is None else marcado
        self.d["eventos"].append(e)
        return e

    def _tocar(self, item):
        """Marca o item como alterado agora (na sincronização, vence a alteração mais recente)."""
        novo = agora()
        antigo = item.get("modificado_em")
        if antigo and instante(novo) <= instante(antigo):
            # relógio no mesmo milissegundo (ou atrasado): garante carimbo estritamente mais novo, senão a
            # sincronização trataria a alteração como empate e a descartaria
            momento = datetime.fromisoformat(antigo) if "T" in antigo else None
            if momento is not None:
                if momento.tzinfo is None:
                    momento = momento.astimezone()
                novo = (momento + timedelta(milliseconds=1)).isoformat(timespec="milliseconds")
        item["modificado_em"] = novo
        item["modificado_por"] = self.d["dispositivo_id"]

    def _tocar_config(self, *chaves):
        for chave in chaves:
            self.d["config_mod"][chave] = agora()

    DIAS_LIXEIRA = 30

    def _remover(self, lista, id_):
        """Remove (a remoção sincroniza) e guarda uma cópia na lixeira deste aparelho por DIAS_LIXEIRA dias."""
        item = self._achar(lista, id_)
        momento = agora()
        self.d[lista] = [x for x in self.d[lista] if x["id"] != id_]
        self.d["removidos"].setdefault(lista, {})[id_] = momento
        if item is not None and lista in ("tarefas", "recompensas"):
            self.d.setdefault("lixeira", []).append({"lista": lista, "item": copy.deepcopy(item), "removida_em": momento})
            self._limpar_lixeira()

    def lixeira(self):
        """Itens removidos que ainda dá para recuperar, do mais recente ao mais antigo (sem repetir o mesmo item)."""
        self._limpar_lixeira()
        vistos, saida = set(), []
        for entrada in reversed(self.d.get("lixeira", [])):
            chave = (entrada["lista"], entrada["item"]["id"])
            if chave in vistos or self._achar(entrada["lista"], entrada["item"]["id"]):
                continue
            vistos.add(chave)
            saida.append(entrada)
        return saida

    def _limpar_lixeira(self, hoje=None):
        """Tira da lixeira o que passou de DIAS_LIXEIRA dias (e apaga as fotos que só aquelas recompensas usavam)."""
        lixo = self.d.get("lixeira")
        if not lixo:
            return
        limite = (hoje or date.today()) - timedelta(days=self.DIAS_LIXEIRA)
        ficam = [e for e in lixo if str(e.get("removida_em", ""))[:10] >= limite.isoformat()]
        if len(ficam) == len(lixo):
            return
        em_uso = {r.get(c) for r in self.d["recompensas"] for c in ("imagem", "imagem_original")}
        em_uso |= {e["item"].get(c) for e in ficam if e["lista"] == "recompensas" for c in ("imagem", "imagem_original")}
        for e in lixo:
            if e not in ficam and e["lista"] == "recompensas" and hasattr(self, "_apagar_imagem"):
                for campo in ("imagem", "imagem_original"):
                    if e["item"].get(campo) and e["item"][campo] not in em_uso:
                        self._apagar_imagem(e["item"][campo])
        self.d["lixeira"] = ficam

    def restaurar_da_lixeira(self, lista, id_):
        """Devolve um item removido. Volta com carimbo novo: na sincronização, "alterado depois de removido" vence
        a remoção e ele reaparece nos outros aparelhos também. Retorna (ok, mensagem)."""
        entrada = next((e for e in self.lixeira() if e["lista"] == lista and e["item"]["id"] == id_), None)
        if entrada is None:
            return False, "Não está mais na lixeira."
        item = copy.deepcopy(entrada["item"])
        removida_em = self.d["removidos"].get(lista, {}).pop(id_, None)
        if removida_em and instante(removida_em) > instante(item.get("modificado_em", "")):
            item["modificado_em"] = removida_em  # o carimbo novo (abaixo) fica estritamente depois da remoção
        self.d[lista].append(item)
        self._tocar(item)
        self._tirar_da_lixeira(lista, id_)
        reconstruir(self.d)
        self.salvar()
        return True, f"“{item.get('nome', '')}” voltou."

    def _tirar_da_lixeira(self, lista, id_):
        self.d["lixeira"] = [e for e in self.d.get("lixeira", []) if not (e["lista"] == lista and e["item"]["id"] == id_)]

    def esvaziar_lixeira(self):
        n = len(self.lixeira())
        self._limpar_lixeira(hoje=date.today() + timedelta(days=self.DIAS_LIXEIRA + 1))
        self.d["lixeira"] = []
        self.salvar()
        return n

    def _achar(self, lista, id_):
        for item in self.d[lista]:
            if item["id"] == id_:
                return item
        return None

    def _inicio_semana_de(self, dia):
        return inicio_da_semana(self.d, dia)

    def historico_exibicao(self):
        """Histórico em cache por revisão dos dados (mais recente primeiro)."""
        chave_cache = self.alteracoes
        if self._historico_cache_key == chave_cache and self._historico_cache_value is not None:
            return self._historico_cache_value
        import time, logging
        inicio = time.perf_counter()
        duplicados = duplicados_atuais(self.d)  # reaproveita a análise da última reconstrução
        # O histórico antigo não tinha IDs próprios. O índice original fornece uma chave
        # estável para esses registros legados, que não são alterados depois da migração.
        itens = [
            {"_ui_id": f"legado:{indice}", "data": h["data"], "tipo": h["tipo"],
             "descricao": h["descricao"], "pontos": h["pontos"]}
            for indice, h in enumerate(self.d["historico"])
        ]
        for e in self.d["eventos"]:
            if e.get("oculto") or (e["pontos"] == 0 and e["tipo"] in ("bonus", "desfazer", "agua")):
                continue
            dup = e["id"] in duplicados
            itens.append({
                "_ui_id": f"evento:{e['id']}", "data": e["ts"], "tipo": e["tipo"],
                "pontos": 0 if dup else e["pontos"],
                "descricao": e["descricao"] + (" (duplicada, ignorada)" if dup else ""),
            })
        itens.sort(key=lambda h: instante(h["data"]), reverse=True)
        self._historico_cache_key = chave_cache
        self._historico_cache_value = itens
        duracao = time.perf_counter() - inicio
        if duracao >= 0.15:
            logging.info("Desempenho: calcular histórico de %d registros levou %.0f ms", len(itens), duracao * 1000)
        return itens


# ---- desfazer qualquer ação (Ctrl+Z no PC, "Desfazer" no celular) ----

LISTAS_DESFAZER = ("tarefas", "recompensas", "modelos")
# campos que o reconstruir recalcula (e o carimbo): não contam como "a ação mudou este item"
_CALCULADOS = frozenset((
    "concluida", "concluida_em", "evento_conclusao", "pontos_ganhos", "ultima_conclusao", "contagem", "feitas_hoje",
    "deslizes_hoje", "evento_deslize", "rodadas", "feita_as", "progresso", "evento_progresso", "resgates",
    "ultimo_resgate", "custo_pago", "evento_resgate", "finalizada", "resgates_periodo", "modificado_em",
    "modificado_por",
))


def _essencial(item):
    return None if item is None else {k: v for k, v in item.items() if k not in _CALCULADOS}


class DesfazerMixin:
    """Guarda, só neste aparelho e enquanto o programa está aberto, como desfazer as últimas ações. Cada ação
    registrada (ver ACOES_DESFAZIVEIS em dados.py) guarda o estado anterior dos itens que ela mudou e os eventos que
    criou. Desfazer devolve os itens (com carimbo novo, para a sincronização levar a volta) e anula os eventos com
    "desfazer" (ou refaz, com um id novo, o que a ação tinha anulado)."""

    MAX_DESFAZER = 20

    def _pilha_desfazer(self):
        if not hasattr(self, "_desfazer_pilha"):
            self._desfazer_pilha, self._acao_nivel = [], 0
        return self._desfazer_pilha

    def _foto_para_desfazer(self):
        self._pilha_desfazer()
        return {
            "d": id(self.d),
            "eventos": {e["id"] for e in self.d["eventos"]},
            "itens": {lista: {x["id"]: copy.deepcopy(x) for x in self.d.get(lista, [])} for lista in LISTAS_DESFAZER},
            "removidos": copy.deepcopy(self.d.get("removidos", {})),
            "meta": self.d["config"].get("meta_recompensa"),
        }

    def _registrar_desfazer(self, rotulo, antes):
        if antes["d"] != id(self.d):  # os dados foram trocados no meio (sincronização): não dá para desfazer
            self._desfazer_pilha.clear()
            return
        novos = [e["id"] for e in self.d["eventos"] if e["id"] not in antes["eventos"]]
        mudou = {}
        for lista in LISTAS_DESFAZER:
            agora_ = {x["id"]: x for x in self.d.get(lista, [])}
            velhos = antes["itens"][lista]
            for id_ in set(velhos) | set(agora_):
                if _essencial(velhos.get(id_)) != _essencial(agora_.get(id_)):
                    mudou.setdefault(lista, {})[id_] = velhos.get(id_)  # None: o item foi criado pela ação
        meta = antes["meta"] if antes["meta"] != self.d["config"].get("meta_recompensa") else False
        if not novos and not mudou and meta is False:
            return
        self._desfazer_pilha.append({"rotulo": rotulo, "d": id(self.d), "eventos": novos, "itens": mudou,
                                     "removidos": antes["removidos"], "meta": meta})
        del self._desfazer_pilha[:-self.MAX_DESFAZER]

    def pode_desfazer(self):
        """O rótulo da última ação que dá para desfazer ("a marcação de “Ler”") ou None."""
        pilha = self._pilha_desfazer()
        if pilha and pilha[-1]["d"] != id(self.d):
            pilha.clear()
        return pilha[-1]["rotulo"] if pilha else None

    def desfazer_acao(self):
        """Desfaz a última ação registrada. Retorna (ok, mensagem)."""
        pilha = self._pilha_desfazer()
        if not pilha:
            return False, "Nada para desfazer."
        entrada = pilha.pop()
        if entrada["d"] != id(self.d):
            pilha.clear()
            return False, "Os dados mudaram (sincronização); não dá mais para desfazer."
        reserva = copy.deepcopy(self.d)
        pontos_antes = self.d["pontos"]
        por_id = {e["id"]: e for e in self.d["eventos"]}
        for id_ in reversed(entrada["eventos"]):
            e = por_id.get(id_)
            if e is None:
                continue
            if e["tipo"] == "desfazer":  # a ação anulou um evento: refaz (cópia com id novo; o original segue anulado)
                orig = por_id.get(e.get("ref"))
                if orig is not None:
                    copia = copy.deepcopy(orig)
                    copia["id"] = uuid.uuid4().hex
                    self.d["eventos"].append(copia)
            else:
                self._evento("desfazer", f"Desfez: {e.get('descricao', '')}", -e.get("pontos", 0), ref=e["id"],
                             oculto=bool(e.get("oculto")) or not e.get("pontos"))
        for lista, itens in entrada["itens"].items():
            for id_, anterior in itens.items():
                atual = self._achar(lista, id_)
                if anterior is None:  # criado pela ação: sai de novo (sem ir para a lixeira)
                    if atual is not None:
                        self.d[lista] = [x for x in self.d[lista] if x["id"] != id_]
                        self.d["removidos"].setdefault(lista, {})[id_] = agora()
                        if lista == "recompensas" and hasattr(self, "_apagar_imagem"):
                            for campo in ("imagem", "imagem_original"):
                                if atual.get(campo):
                                    self._apagar_imagem(atual[campo])
                    continue
                item = copy.deepcopy(anterior)
                removida_em = self.d["removidos"].get(lista, {}).pop(id_, None)
                if id_ in entrada["removidos"].get(lista, {}):  # já estava removido antes: continua
                    self.d["removidos"][lista][id_] = entrada["removidos"][lista][id_]
                carimbos = [x for x in (removida_em, (atual or {}).get("modificado_em")) if x]
                if carimbos:
                    item["modificado_em"] = max(carimbos + [item.get("modificado_em", "")], key=instante)
                self._tocar(item)  # carimbo novo: a volta vence na sincronização
                if atual is not None:
                    self.d[lista] = [item if x["id"] == id_ else x for x in self.d[lista]]
                else:
                    self.d[lista].append(item)
                    if lista in ("tarefas", "recompensas"):
                        self._tirar_da_lixeira(lista, id_)
        if entrada["meta"] is not False:
            self.d["config"]["meta_recompensa"] = entrada["meta"]
            self._tocar_config("meta_recompensa")
        reconstruir(self.d)
        if self.d["pontos"] < 0 <= pontos_antes:
            self.d = reserva
            pilha.clear()  # a reserva é outro objeto: o resto da pilha não vale mais
            return False, "Não dá para desfazer: os pontos já foram gastos em recompensas."
        self.salvar()
        return True, f"Desfeito: {entrada['rotulo']}."


def desfazivel(rotulo):
    """Decorador: a ação passa a poder ser desfeita (só a mais externa, quando uma chama a outra). `rotulo` pode ter
    {nome}: o nome da tarefa ou recompensa do primeiro argumento (id), ou o próprio primeiro argumento (texto)."""
    import functools

    def decorar(funcao):
        @functools.wraps(funcao)
        def envolvida(self, *args, **kwargs):
            self._pilha_desfazer()
            if self._acao_nivel:
                return funcao(self, *args, **kwargs)
            nome = ""
            if args:
                item = None
                if isinstance(args[0], str):
                    item = self._achar("tarefas", args[0]) or self._achar("recompensas", args[0])
                nome = item.get("nome", "") if item else (str(args[0])[:40] if isinstance(args[0], str) else "")
            antes = self._foto_para_desfazer()
            self._acao_nivel += 1
            try:
                resultado = funcao(self, *args, **kwargs)
            finally:
                self._acao_nivel -= 1
            falhou = (isinstance(resultado, tuple) and resultado and resultado[0] is False) or resultado is False
            if not falhou:
                self._registrar_desfazer(rotulo.format(nome=nome), antes)
            return resultado
        return envolvida
    return decorar
