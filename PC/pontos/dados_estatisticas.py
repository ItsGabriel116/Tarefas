"""Parte da camada de dados: estatisticas.

ARQUIVO COMPARTILHADO entre o PC e o celular (idêntico nos dois)."""

import csv
import io

from regras import (
    _analisar, chave_nome, conta_na_sequencia, date, datetime, instante, timedelta,
)

NIVEIS_CONSTANCIA = 5  # 0 = nada feito ... 4 = todas as recorrentes do dia (fechou a sequência)


class EstatisticasMixin:
    def info_estatisticas(self):
        e = self.d["estatisticas"]
        return {
            "saldo": self.d["pontos"],
            "equivalente_reais": self.d["pontos"] * self.taxa,
            "total_ganho": e["total_ganho"],
            "total_gasto": e["total_gasto"],
            "tarefas": e["tarefas"],
            "resgates": e["resgates"],
            "sequencia_atual": self.sequencia_atual(),
            "melhor_sequencia": max(self.d["sequencia"]["melhor"], self.sequencia_atual()),
        }

    def serie_dias(self, n=14):
        """[(rótulo, pontos ganhos)] dos últimos n dias, do mais antigo ao mais novo."""
        hoje = date.today()
        dias = self.d["estatisticas"]["dias"]
        saida = []
        for k in range(n - 1, -1, -1):
            dia = hoje - timedelta(days=k)
            saida.append((dia.strftime("%d/%m"), dias.get(dia.isoformat(), {}).get("ganhos", 0)))
        return saida

    def serie_semanas(self, n=8):
        """[(rótulo, pontos ganhos)] das últimas n semanas (a atual por último)."""
        dias = self.d["estatisticas"]["dias"]
        atual = self._inicio_semana_de(date.today())
        saida = []
        for k in range(n - 1, -1, -1):
            inicio = atual - timedelta(days=7 * k)
            total = sum(
                dias.get((inicio + timedelta(days=i)).isoformat(), {}).get("ganhos", 0) for i in range(7)
            )
            saida.append((inicio.strftime("%d/%m"), total))
        return saida

    def frequencia_semanais(self, anteriores=4):
        """Quantas vezes cada tarefa semanal foi feita nesta semana e a média das `anteriores` semanas antes dela
        (conta reativações e semanais com limite). [{'nome', 'esta_semana', 'media'}], em ordem de nome."""
        semanais = [t for t in self.d["tarefas"] if t.get("tipo") == "semanal"]
        if not semanais:
            return []
        atual = self._inicio_semana_de(date.today())
        semanas = [(atual - timedelta(days=7 * k)).isoformat() for k in range(anteriores + 1)]
        ids = {t["id"] for t in semanais}
        cont = {}
        for e in _analisar(self.d)[0]:
            if e["tipo"] != "concluir" or e.get("tarefa") not in ids:
                continue
            per = e.get("periodo", "")
            semana = per[4:14] if per.startswith("l:s:") else (per[2:12] if per.startswith("s:") else None)
            if semana in semanas:
                k = (e["tarefa"], semana)
                cont[k] = cont.get(k, 0) + 1
        saida = []
        for t in sorted(semanais, key=lambda t: chave_nome(t["nome"])):
            antes = [cont.get((t["id"], s), 0) for s in semanas[1:]]
            saida.append({"nome": t["nome"], "esta_semana": cont.get((t["id"], semanas[0]), 0),
                          "media": sum(antes) / len(antes) if antes else 0.0})
        return saida

    def calendario_constancia(self, semanas=17, hoje=None):
        """Quadro de constância (como o de contribuições do GitHub): uma coluna por semana, da mais antiga à atual,
        cada uma com 7 dias (começando no dia em que a semana começa). Cada dia: {"dia", "nivel", "texto"} ou None
        (dia futuro). Nível: None = sem recorrentes agendadas (neutro), 0 = nenhuma feita, 1-3 = parte delas,
        4 = todas (dia que contou na sequência). Usa as recorrentes de hoje para saber quais eram de cada dia."""
        hoje = hoje or date.today()
        inicio = self._inicio_semana_de(hoje) - timedelta(days=7 * (semanas - 1))
        feitas = {}  # dia -> ids das recorrentes concluídas nele
        ids_seq = {t["id"] for t in self.d["tarefas"] if conta_na_sequencia(t)}
        dias_bonus = set()
        criadas = [t.get("criada_em", "")[:10] for t in self.d["tarefas"] if t.get("criada_em")]
        primeiro = min([c for c in criadas if c and c[:4].isdigit() and c[:4] > "2000"] or [hoje.isoformat()])
        for e in _analisar(self.d)[0]:
            if e["tipo"] == "bonus":
                dias_bonus.add(e["dia"])
                primeiro = min(primeiro, e["dia"])
            elif e["tipo"] == "concluir" and e.get("tarefa") in ids_seq and str(e.get("periodo", "")).startswith("d:"):
                feitas.setdefault(e["periodo"][2:], set()).add(e["tarefa"])
                primeiro = min(primeiro, e["periodo"][2:])
        colunas = []
        for k in range(semanas):
            coluna = []
            for i in range(7):
                dia = inicio + timedelta(days=7 * k + i)
                iso = dia.isoformat()
                if dia > hoje:
                    coluna.append(None)
                    continue
                total = len(self._diarias_do_dia(dia))
                n = len(feitas.get(iso, ()))
                rotulo = dia.strftime("%d/%m")
                if iso in dias_bonus:
                    nivel, texto = 4, f"{rotulo}: todas as recorrentes"
                elif iso < primeiro or (total == 0 and not n):
                    nivel, texto = None, f"{rotulo}: sem recorrentes"
                else:
                    total = max(total, n)
                    frac = n / total if total else 0
                    nivel = 0 if n == 0 else (4 if frac >= 1 else 1 + int(frac * 3 - 1e-9))
                    texto = f"{rotulo}: {n} de {total} recorrente{'s' if total != 1 else ''}"
                coluna.append({"dia": iso, "nivel": nivel, "texto": texto})
            colunas.append(coluna)
        return colunas

    def exportar_csv(self):
        """Histórico em CSV para planilhas (Excel em português: separador ';', vírgula decimal, UTF-8 com BOM).
        Colunas: Data, Hora, Tipo, Descrição, Pontos, Saldo (saldo depois de cada linha, do mais antigo ao mais novo)."""
        nomes = {"concluir": "Tarefa", "bonus": "Bônus de sequência", "resgate": "Recompensa", "desfazer": "Desfeito",
                 "deslize": "Hábito a evitar", "reativar": "Reativação", "ajuste": "Ajuste"}
        itens = sorted(self.historico_exibicao(), key=lambda h: instante(h["data"]))
        saida = io.StringIO()
        w = csv.writer(saida, delimiter=";", lineterminator="\r\n")
        w.writerow(["Data", "Hora", "Tipo", "Descrição", "Pontos", "Saldo"])
        saldo = 0
        for h in itens:
            try:
                momento = datetime.fromisoformat(h["data"])
                data, hora = momento.strftime("%d/%m/%Y"), momento.strftime("%H:%M")
            except (TypeError, ValueError):
                data, hora = str(h["data"])[:10], ""
            pontos = h["pontos"] or 0
            saldo += pontos
            num = lambda v: (str(int(v)) if float(v).is_integer() else f"{v:.2f}").replace(".", ",")
            w.writerow([data, hora, nomes.get(h["tipo"], h["tipo"]), h["descricao"], num(pontos), num(saldo)])
        return "\ufeff" + saida.getvalue()

    def historico_da_tarefa(self, id_, n=15, hoje=None):
        """O histórico de uma tarefa: {"vezes": [(data dd/mm/aaaa, hora hh:mm, pontos)] das n mais recentes,
        "total", "no_mes", "nos_30_dias", "sequencia"} (sequência: dias seguidos, até hoje ou ontem, em que ela foi
        feita; para as recorrentes)."""
        hoje = hoje or date.today()
        feitas = [e for e in _analisar(self.d)[0] if e["tipo"] == "concluir" and e.get("tarefa") == id_]
        feitas.sort(key=lambda e: instante(e["ts"]))
        mes = hoje.strftime("%Y-%m")
        desde = (hoje - timedelta(days=29)).isoformat()
        dias = {e["ts"][:10] for e in feitas}
        seq, dia = 0, hoje if hoje.isoformat() in dias else hoje - timedelta(days=1)
        while dia.isoformat() in dias:
            seq += 1
            dia -= timedelta(days=1)
        vezes = [(f"{e['ts'][8:10]}/{e['ts'][5:7]}/{e['ts'][:4]}", e["ts"][11:16], e["pontos"]) for e in feitas[-n:]]
        return {"vezes": vezes[::-1], "total": len(feitas), "no_mes": sum(1 for e in feitas if e["ts"][:7] == mes),
                "nos_30_dias": sum(1 for e in feitas if e["ts"][:10] >= desde), "sequencia": seq}

    def horario_produtivo(self, dias=60, hoje=None):
        """Em que hora você mais marca tarefas (últimos `dias` dias): {"por_hora": [24 contagens], "hora", "parte"}
        (parte = fração das tarefas naquela hora) ou None sem tarefas no período."""
        hoje = hoje or date.today()
        desde = (hoje - timedelta(days=dias - 1)).isoformat()
        por_hora = [0] * 24
        for e in _analisar(self.d)[0]:
            if e["tipo"] == "concluir" and e["ts"][:10] >= desde:
                try:
                    por_hora[int(e["ts"][11:13])] += 1
                except (ValueError, IndexError):
                    continue
        total = sum(por_hora)
        if not total:
            return None
        hora = max(range(24), key=lambda h: por_hora[h])
        return {"por_hora": por_hora, "hora": hora, "parte": por_hora[hora] / total, "total": total}
