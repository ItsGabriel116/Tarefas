"""Parte da camada de dados: recompensas.

ARQUIVO COMPARTILHADO entre o PC e o celular (idêntico nos dois)."""

from regras import (
    ORDENACOES, _NO_PERIODO, _POR, agora, chave_nome, custo_por_preco, fmt_data_br, inicio_do_periodo, instante,
    limite_da_recompensa, limite_valido, reconstruir, timedelta, uuid,
)


class RecompensasMixin:
    def adicionar_recompensa(self, nome, custo, imagem=None, preco_reais=None, repetivel=False,
                             imagem_original=None, recorte=None, limite=None):
        """`limite`: {"vezes", "por": dia|semana|mes} — quantas vezes uma repetível pode ser resgatada no período."""
        """Se preco_reais vier preenchido, o custo em pontos é calculado pela taxa (e acompanha a taxa)."""
        if preco_reais:
            custo = custo_por_preco(preco_reais, self.taxa)
        ultima = max([r["posicao"] for r in self.d["recompensas"]] or [0.0])
        r = {
            "id": uuid.uuid4().hex[:8],
            "nome": nome,
            "custo": custo,
            "imagem": imagem,
            "imagem_original": imagem_original,
            "recorte": list(recorte) if recorte else None,
            "criada_em": agora(),
            "repetivel": bool(repetivel),
            "preco_reais": preco_reais or None,
            "posicao": ultima + 1000.0,
            "resgates": 0,
            "ultimo_resgate": None,
            "finalizada": False,
            "custo_pago": 0,
            "limite": limite_valido(limite) if repetivel else None,
        }
        self._tocar(r)
        self.d["recompensas"].append(r)
        reconstruir(self.d)
        self.salvar()

    def editar_recompensa(self, id_, nome, custo, preco_reais, repetivel, limite=False):
        """limite=False (não informado) mantém o limite atual; None tira; um dict troca."""
        r = self._achar("recompensas", id_)
        nome = nome.strip()
        if not r or not nome or not custo:
            return
        if limite is not False:
            r["limite"] = limite_valido(limite)
        if not repetivel:
            r["limite"] = None
        r["nome"] = nome
        r["preco_reais"] = preco_reais or None
        r["custo"] = custo_por_preco(preco_reais, self.taxa) if preco_reais else int(custo)
        r["repetivel"] = bool(repetivel)
        self._tocar(r)
        reconstruir(self.d)
        self.salvar()

    def definir_imagem_recompensa(self, id_, imagem, original=None, recorte=None):
        r = self._achar("recompensas", id_)
        if r:
            self._apagar_imagem(r.get("imagem"))
            self._apagar_imagem(r.get("imagem_original"))
            r["imagem"] = imagem
            r["imagem_original"] = original
            r["recorte"] = list(recorte) if recorte else None
            self._tocar(r)
            self.salvar()

    def remover_recompensa(self, id_):
        # a foto fica: a recompensa vai para a lixeira e pode voltar (a foto sai junto quando a lixeira a esquece)
        self._remover("recompensas", id_)
        if self.d["config"]["meta_recompensa"] == id_:
            self.d["config"]["meta_recompensa"] = None
            self._tocar_config("meta_recompensa")
        self.salvar()

    def recompensas_ativas(self):
        """Recompensas que aparecem na lista (as únicas já resgatadas ficam em 'Resgatadas'),
        na ordem personalizada."""
        ativas = [r for r in self.d["recompensas"] if not r["finalizada"]]
        return sorted(ativas, key=lambda r: (r["posicao"], instante(r["criada_em"]), r["id"]))

    def recompensas_resgatadas(self):
        recs = [r for r in self.d["recompensas"] if r["finalizada"]]
        return sorted(recs, key=lambda r: instante(r.get("ultimo_resgate") or ""), reverse=True)

    def recompensas_ordenadas(self):
        """Recompensas ordenadas em cache até a próxima gravação de dados."""
        chave_cache = self.alteracoes
        if self._recompensas_cache_key == chave_cache and self._recompensas_cache_value is not None:
            return self._recompensas_cache_value
        import time, logging
        inicio = time.perf_counter()
        recs = self.recompensas_ativas()
        modo = self.d["config"]["ordenacao_recompensas"]
        pontos = self.d["pontos"]
        if modo == "nome":
            recs.sort(key=lambda r: chave_nome(r["nome"]))
        elif modo == "preco_asc":
            recs.sort(key=lambda r: r["custo"])
        elif modo == "preco_desc":
            recs.sort(key=lambda r: r["custo"], reverse=True)
        elif modo == "data_desc":
            recs.sort(key=lambda r: instante(r.get("criada_em", "")), reverse=True)
        elif modo == "data_asc":
            recs.sort(key=lambda r: instante(r.get("criada_em", "")))
        elif modo == "progresso":
            recs.sort(key=lambda r: (-min(1.0, max(0, pontos) / r["custo"]), r["custo"]))
        self._recompensas_cache_key = chave_cache
        self._recompensas_cache_value = recs
        duracao = time.perf_counter() - inicio
        if duracao >= 0.15:
            logging.info("Desempenho: ordenar %d recompensas levou %.0f ms", len(recs), duracao * 1000)
        return recs

    def definir_ordenacao(self, modo):
        if modo in ORDENACOES:
            self.d["config"]["ordenacao_recompensas"] = modo
            self.salvar()

    def definir_visao(self, visao):
        if visao in ("lista", "cartoes"):
            self.d["config"]["visao_recompensas"] = visao
            self.salvar()

    def mover_recompensa(self, id_, nova_pos):
        """Move a recompensa para a posição nova_pos (0 = primeira) entre as ativas. Só o item movido
        muda de posição (assim duas ordenações feitas em aparelhos diferentes se combinam melhor)."""
        ativas = self.recompensas_ativas()
        item = next((r for r in ativas if r["id"] == id_), None)
        if item is None:
            return
        i = ativas.index(item)
        nova_pos = max(0, min(nova_pos, len(ativas) - 1))
        if nova_pos == i:
            return
        ativas.pop(i)
        antes = ativas[nova_pos - 1]["posicao"] if nova_pos > 0 else None
        depois = ativas[nova_pos]["posicao"] if nova_pos < len(ativas) else None
        if antes is None and depois is None:
            nova = 1000.0
        elif antes is None:
            nova = depois - 1000.0
        elif depois is None:
            nova = antes + 1000.0
        else:
            nova = (antes + depois) / 2
        item["posicao"] = nova
        self._tocar(item)
        if antes is not None and depois is not None and abs(depois - antes) < 1e-6:  # posições coladas: reorganiza
            ativas.insert(nova_pos, item)
            for k, r in enumerate(ativas, start=1):
                r["posicao"] = 1000.0 * k
                self._tocar(r)
        self.salvar()

    def resgatar(self, id_):
        r = self._achar("recompensas", id_)
        if not r:
            return False, "Recompensa não encontrada."
        if r["finalizada"]:
            return False, "Essa recompensa já foi resgatada."
        if self.d["pontos"] < r["custo"]:
            return False, "Pontos insuficientes."
        lim = limite_da_recompensa(r)
        if lim and r.get("resgates_periodo", 0) >= lim["vezes"]:
            return False, f"Limite de {lim['vezes']}x {_POR[lim['por']]} já usado. Libera {self._liberacao(lim)}."
        self._evento("resgate", f"Resgatou: {r['nome']}", -r["custo"], recompensa=id_, custo_pago=r["custo"],
                     unica=not r["repetivel"])
        reconstruir(self.d)
        if r["finalizada"] and self.d["config"]["meta_recompensa"] == id_:
            self.d["config"]["meta_recompensa"] = None
            self._tocar_config("meta_recompensa")
        self.salvar()
        return True, ""

    def _liberacao(self, lim):
        """Quando o limite de uma recompensa volta a valer: 'amanhã', 'na segunda (24/11)', 'em 01/12'."""
        from datetime import date
        hoje = date.today()
        inicio = inicio_do_periodo(self.d, lim["por"], hoje)
        if lim["por"] == "dia":
            return "amanhã"
        if lim["por"] == "semana":
            return f"em {fmt_data_br(inicio + timedelta(days=7))}"
        proximo = (inicio.replace(day=28) + timedelta(days=4)).replace(day=1)
        return f"em {fmt_data_br(proximo)}"

    def limite_esgotado(self, r):
        """True se o limite do período já foi usado (a tela mostra "Resgatado" até o período virar)."""
        lim = limite_da_recompensa(r)
        return bool(lim) and r.get("resgates_periodo", 0) >= lim["vezes"]

    def texto_limite_recompensa(self, r):
        """'1/2 nesta semana' para recompensas com limite; None nas outras."""
        lim = limite_da_recompensa(r)
        if not lim:
            return None
        return f"{r.get('resgates_periodo', 0)}/{lim['vezes']} {_NO_PERIODO[lim['por']]}"

    def desfazer_resgate(self, id_):
        """Devolve os pontos e traz de volta uma recompensa única resgatada. Retorna (ok, mensagem)."""
        r = self._achar("recompensas", id_)
        if not r or not r["finalizada"]:
            return False, "Recompensa não encontrada entre as resgatadas."
        self._evento("desfazer", f"Desfez resgate: {r['nome']}", r["custo_pago"], ref=r["evento_resgate"])
        reconstruir(self.d)
        self.salvar()
        return True, ""

    def definir_meta(self, id_):
        """Marca a recompensa como meta atual (ou tira a marca se ela já era a meta)."""
        cfg = self.d["config"]
        if cfg["meta_recompensa"] == id_:
            cfg["meta_recompensa"] = None
        elif any(r["id"] == id_ for r in self.recompensas_ativas()):
            cfg["meta_recompensa"] = id_
        self._tocar_config("meta_recompensa")
        self.salvar()

    def meta(self):
        id_ = self.d["config"]["meta_recompensa"]
        return next((r for r in self.recompensas_ativas() if r["id"] == id_), None)
