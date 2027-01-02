"""Parte da camada de dados: migração e normalização dos dados lidos do disco.

ARQUIVO COMPARTILHADO entre o PC e o celular (idêntico nos dois).
"""

from regras import (
    ABAS, ABAS_ORDEM_ANTIGA, MUITO_ANTIGO, ORDENACOES, TAXA_PADRAO, chave_nome, copy, date, datetime, periodo_da_tarefa, timedelta,
)


class MigracaoMixin:
    @staticmethod
    def _normalizar(d):
        cfg = d["config"]
        # abas: sem repetição; abas novas entram antes de "Configurações"
        ordem = []
        for nome in cfg.get("ordem_abas", []):
            if nome in ABAS and nome not in ordem:
                ordem.append(nome)
        for nome in ABAS:
            if nome not in ordem:
                ordem.insert(ordem.index("Configurações") if "Configurações" in ordem else len(ordem), nome)
        # quem nunca mudou a ordem passa para a do celular (só uma vez: depois a escolha da pessoa vale)
        if not cfg.get("ordem_abas_alinhada"):
            if ordem == ABAS_ORDEM_ANTIGA:
                ordem = list(ABAS)
            cfg["ordem_abas_alinhada"] = True
        cfg["ordem_abas"] = ordem
        # Configurações nunca pode ficar oculta (senão não haveria como reexibir as outras)
        ocultas = []
        for nome in cfg.get("abas_ocultas", []):
            if nome in ABAS and nome != "Configurações" and nome not in ocultas:
                ocultas.append(nome)
        cfg["abas_ocultas"] = ocultas
        if cfg.get("ordenacao_recompensas") not in ORDENACOES:
            cfg["ordenacao_recompensas"] = "personalizada"
        if cfg.get("visao_recompensas") not in ("lista", "cartoes"):
            cfg["visao_recompensas"] = "lista"
        try:
            taxa = float(cfg.get("taxa_ponto"))
        except (TypeError, ValueError):
            taxa = 0
        cfg["taxa_ponto"] = taxa if taxa > 0 else TAXA_PADRAO

        dispositivo = d["dispositivo_id"]
        for t in d.get("tarefas", []):
            t.setdefault("dias", [])
            t.setdefault("intervalo", None)
            t.setdefault("limite", None)
            t.setdefault("subtarefas", [])
            t.setdefault("lembrete", None)
            t.setdefault("evitar", False)
            t.setdefault("notas", "")
            t.setdefault("ultima_conclusao", None)
            t.setdefault("concluida", False)
            t.setdefault("concluida_em", None)
            t.setdefault("arquivada", False)
            t.setdefault("pontos_ganhos", 0)
            t.setdefault("criada_em", MUITO_ANTIGO)
            t.setdefault("modificado_em", MUITO_ANTIGO)
            t.setdefault("modificado_por", dispositivo)
        recs = d.get("recompensas", [])
        if any(not r.get("criada_em") for r in recs):  # recompensas antigas: usa a ordem atual da lista
            base = datetime.now() - timedelta(seconds=len(recs))
            for i, r in enumerate(recs):
                if not r.get("criada_em"):
                    r["criada_em"] = (base + timedelta(seconds=i)).isoformat()
        for i, r in enumerate(recs, start=1):
            r.setdefault("repetivel", True)  # como era antes: podia resgatar várias vezes
            r.setdefault("preco_reais", None)
            r.setdefault("imagem", None)
            r.setdefault("imagem_original", None)
            r.setdefault("recorte", None)
            r.setdefault("limite", None)
            r.setdefault("resgates", 0)
            r.setdefault("ultimo_resgate", None)
            r.setdefault("finalizada", False)
            r.setdefault("custo_pago", 0)
            r.setdefault("posicao", 1000.0 * i)  # posição na ordem personalizada (ordem atual da lista)
            r.setdefault("modificado_em", MUITO_ANTIGO)
            r.setdefault("modificado_por", dispositivo)
        sem_posicao = [t for t in d["tarefas"] if not isinstance(t.get("posicao"), (int, float))]
        if sem_posicao:  # "Minha ordem": as antigas entram pela ordem do nome, depois das que já têm posição
            ultima = max([t["posicao"] for t in d["tarefas"] if isinstance(t.get("posicao"), (int, float))] or [0.0])
            sem_posicao.sort(key=lambda t: (chave_nome(t.get("nome", "")), t.get("id", "")))
            for k, t in enumerate(sem_posicao, start=1):
                t["posicao"] = ultima + 1000.0 * k
        if not d["estatisticas"].get("iniciada") and not d["eventos"]:
            MigracaoMixin._backfill_estatisticas(d)

    @staticmethod
    def _backfill_estatisticas(d):
        """Monta as estatísticas a partir do histórico antigo (arquivos de versões bem antigas)."""
        e = d["estatisticas"]
        for h in d.get("historico", []):
            pts, tipo, dia = h.get("pontos", 0), h.get("tipo"), str(h.get("data", ""))[:10]
            if tipo in ("tarefa", "bonus", "desfazer"):
                e["total_ganho"] += pts
                desfez_tarefa = tipo == "desfazer" and str(h.get("descricao", "")).startswith("Desfez:")
                if tipo == "tarefa":
                    e["tarefas"] += 1
                elif desfez_tarefa:
                    e["tarefas"] -= 1
                if len(dia) == 10:
                    b = e["dias"].setdefault(dia, {"ganhos": 0, "tarefas": 0})
                    b["ganhos"] += pts
                    b["tarefas"] += 1 if tipo == "tarefa" else (-1 if desfez_tarefa else 0)
            elif tipo == "resgate":
                e["total_gasto"] += -pts
                e["resgates"] += 1
        for chave in ("total_ganho", "total_gasto", "tarefas", "resgates"):
            e[chave] = max(0, e[chave])
        e["iniciada"] = True

    @staticmethod
    def _migrar_v2(d):
        """Converte o modelo antigo (saldo e marcas guardados) para o de eventos, sem mudar nada do que
        você vê: o saldo, as tarefas marcadas, as recompensas resgatadas, a sequência e as estatísticas
        continuam exatamente iguais."""
        est = d["estatisticas"]
        base = {
            "total_ganho": est["total_ganho"], "total_gasto": est["total_gasto"],
            "tarefas": est["tarefas"], "resgates": est["resgates"], "dias": copy.deepcopy(est["dias"]),
        }
        d["estatisticas_base"] = base
        d["sequencia_base_melhor"] = d["sequencia"].get("melhor", 0)
        eventos, saldo = [], d["pontos"]
        disp = d["dispositivo_id"]

        def evento(id_, ts, tipo, descricao, pontos, **extra):
            e = {"id": id_, "ts": ts, "dispositivo": disp, "tipo": tipo, "descricao": descricao,
                 "pontos": pontos, "oculto": True}
            e.update(extra)
            eventos.append(e)

        def ajustar_base(dia, ganho=0, tarefas=0):
            base["total_ganho"] -= ganho
            base["tarefas"] -= tarefas
            b = base["dias"].setdefault(dia, {"ganhos": 0, "tarefas": 0})
            b["ganhos"] -= ganho
            b["tarefas"] -= tarefas

        s = d["sequencia"]
        if s.get("ultimo_dia") and s.get("atual"):  # sequência em andamento
            bh = s.get("bonus_hoje")
            pts = bh["pontos"] if bh and bh.get("dia") == s["ultimo_dia"] else 0
            evento("sequencia-inicial", s["ultimo_dia"] + "T12:00:00.000", "bonus", "Bônus de sequência", pts,
                   dia=s["ultimo_dia"], dias=s["atual"])
            saldo -= pts
            ajustar_base(s["ultimo_dia"], ganho=pts)
        for t in d["tarefas"]:  # tarefas marcadas no período atual
            if t.get("concluida"):
                pts = t.get("pontos_ganhos", 0)
                dia = t.get("concluida_em") or date.today().isoformat()
                evento(f"migrado-c-{t['id']}", dia + "T12:00:00.000", "concluir", f"Concluiu: {t['nome']}", pts,
                       tarefa=t["id"], periodo=periodo_da_tarefa(d, t))
                saldo -= pts
                ajustar_base(dia, ganho=pts, tarefas=1)
        for r in d["recompensas"]:  # recompensas já resgatadas
            n = max(r.get("resgates", 0), 1 if r.get("finalizada") else 0)
            custo = r.get("custo_pago") or r["custo"]
            try:
                ultimo = datetime.fromisoformat(r["ultimo_resgate"]) if r.get("ultimo_resgate") else datetime.now()
            except ValueError:
                ultimo = datetime.now()
            for i in range(n):
                ts = (ultimo - timedelta(seconds=n - 1 - i)).isoformat(timespec="milliseconds")
                evento(f"migrado-r-{r['id']}-{i}", ts, "resgate", f"Resgatou: {r['nome']}", -custo,
                       recompensa=r["id"], custo_pago=custo, unica=bool(r.get("finalizada")))
                saldo += custo
                base["total_gasto"] -= custo
                base["resgates"] -= 1
        evento("saldo-inicial", MUITO_ANTIGO, "saldo_inicial", "Saldo inicial", saldo)
        for chave in ("total_ganho", "total_gasto", "tarefas", "resgates"):
            base[chave] = max(0, base[chave])
        for b in base["dias"].values():
            b["ganhos"], b["tarefas"] = max(0, b["ganhos"]), max(0, b["tarefas"])
        d["eventos"] = eventos
