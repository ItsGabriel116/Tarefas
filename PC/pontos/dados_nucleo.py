"""Parte da camada de dados: nucleo.

ARQUIVO COMPARTILHADO entre o PC e o celular (idêntico nos dois)."""

import copy
from datetime import date, datetime, timedelta

from regras import (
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
        e = {
            "id": uuid.uuid4().hex, "ts": agora(), "dispositivo": self.d["dispositivo_id"],
            "tipo": tipo, "descricao": descricao, "pontos": pontos,
        }
        e.update(extra)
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
            if e.get("oculto") or (e["pontos"] == 0 and e["tipo"] in ("bonus", "desfazer")):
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
