"""Parte da camada de dados: nucleo.

ARQUIVO COMPARTILHADO entre o PC e o celular (idêntico nos dois)."""

from datetime import datetime, timedelta

from regras import (
    agora, duplicados_atuais, inicio_da_semana, instante, uuid,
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

    def _remover(self, lista, id_):
        self.d[lista] = [x for x in self.d[lista] if x["id"] != id_]
        self.d["removidos"][lista][id_] = agora()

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
