"""Parte da camada de dados: estatisticas.

ARQUIVO COMPARTILHADO entre o PC e o celular (idêntico nos dois)."""

import csv
import io

from regras import (
    bonus_efetivos, chave_nome, conclusoes_por_tarefa, conta_na_sequencia, efetivos_atuais, date, datetime, instante, timedelta,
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

    MESES_CURTOS = ("jan", "fev", "mar", "abr", "mai", "jun", "jul", "ago", "set", "out", "nov", "dez")

    def serie_meses(self, n=12, hoje=None):
        """[(rótulo "nov/26", pontos ganhos)] dos últimos n meses (o atual por último)."""
        hoje = hoje or date.today()
        por_mes = {}
        for dia, b in self.d["estatisticas"]["dias"].items():
            por_mes[dia[:7]] = por_mes.get(dia[:7], 0) + (b.get("ganhos", 0) or 0)
        saida = []
        ano, mes = hoje.year, hoje.month
        for _ in range(n):
            saida.append((f"{self.MESES_CURTOS[mes - 1]}/{ano % 100:02d}", por_mes.get(f"{ano:04d}-{mes:02d}", 0)))
            ano, mes = (ano, mes - 1) if mes > 1 else (ano - 1, 12)
        return saida[::-1]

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
        for e in efetivos_atuais(self.d):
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
        # só os bônus e as conclusões das recorrentes (índices já montados), não o histórico inteiro
        de = inicio.isoformat()
        folga = (inicio - timedelta(days=7)).isoformat()  # eventos em ordem de data; o dia de que falam pode vir antes
        bonus = bonus_efetivos(self.d)
        for e in reversed(bonus):
            if e["dia"] < folga:
                break
            if e["dia"] >= de:
                dias_bonus.add(e["dia"])
        if bonus:
            primeiro = min(primeiro, bonus[0]["dia"])
        indice = conclusoes_por_tarefa(self.d)
        for id_ in ids_seq:
            lista = indice.get(id_, ())
            for e in lista:  # a mais antiga (em ordem de data): a primeira com período de dia
                periodo = str(e.get("periodo", ""))
                if periodo.startswith("d:"):
                    primeiro = min(primeiro, periodo[2:])
                    break
            for e in reversed(lista):  # só a janela do quadro: do fim para trás, até antes do início
                periodo = str(e.get("periodo", ""))
                if periodo.startswith("d:"):
                    if periodo[2:] < folga:
                        break
                    if periodo[2:] >= de:
                        feitas.setdefault(periodo[2:], set()).add(id_)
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
        feitas = conclusoes_por_tarefa(self.d).get(id_, [])  # já em ordem de data
        mes = hoje.strftime("%Y-%m")
        desde = (hoje - timedelta(days=29)).isoformat()
        dias = {e["ts"][:10] for e in feitas}
        t = self._achar("tarefas", id_)
        if t and conta_na_sequencia(t):  # recorrentes: os dias em que ela não estava agendada não quebram
            seq = self.sequencia_da_tarefa(t, hoje, dias)
        else:
            seq, dia = 0, hoje if hoje.isoformat() in dias else hoje - timedelta(days=1)
            while dia.isoformat() in dias:
                seq += 1
                dia -= timedelta(days=1)
        vezes = [(f"{e['ts'][8:10]}/{e['ts'][5:7]}/{e['ts'][:4]}", e["ts"][11:16], e["pontos"]) for e in feitas[-n:]]
        return {"vezes": vezes[::-1], "total": len(feitas), "no_mes": sum(1 for e in feitas if e["ts"][:7] == mes),
                "nos_30_dias": sum(1 for e in feitas if e["ts"][:10] >= desde), "sequencia": seq}

    def semana_do_resumo(self, agora=None):
        """O início da semana que o resumo mostra: a semana atual a partir das 18h do último dia dela; antes disso,
        a semana anterior (já fechada)."""
        agora = agora or datetime.now()
        inicio = self._inicio_semana_de(agora.date())
        if agora.date() == inicio + timedelta(days=6) and agora.hour >= 18:
            return inicio
        return inicio - timedelta(days=7)

    def resumo_da_semana(self, inicio=None):
        """Resumo de uma semana (começando em `inicio`): pontos ganhos e tarefas feitas (e os da semana anterior),
        o melhor dia, a recorrente mais esquecida e a sequência. Datas em date."""
        inicio = inicio or self.semana_do_resumo()
        fim = inicio + timedelta(days=6)
        por_dia = self.d["estatisticas"]["dias"]

        def somar(ini):
            ganhos = tarefas = 0
            for i in range(7):
                b = por_dia.get((ini + timedelta(days=i)).isoformat()) or {}
                ganhos += b.get("ganhos", 0)
                tarefas += b.get("tarefas", 0)
            return ganhos, tarefas

        pontos, tarefas = somar(inicio)
        pontos_ant, tarefas_ant = somar(inicio - timedelta(days=7))
        melhor = None
        for i in range(7):
            dia = inicio + timedelta(days=i)
            g = (por_dia.get(dia.isoformat()) or {}).get("ganhos", 0)
            if g > 0 and (melhor is None or g > melhor[1]):
                melhor = (dia, g)
        feitas = {}
        de, ate = inicio.isoformat(), fim.isoformat()
        for e in efetivos_atuais(self.d):
            if e["tipo"] == "concluir" and de <= e["ts"][:10] <= ate:
                feitas.setdefault(e.get("tarefa"), set()).add(e["ts"][:10])
        esquecida = None
        for t in self.d["tarefas"]:
            if not conta_na_sequencia(t) or (t.get("criada_em") or "")[:10] > de:
                continue
            programados = sum(1 for i in range(7)
                              if any(x is t for x in self._diarias_do_dia(inicio + timedelta(days=i))))
            if not programados:
                continue
            fez = len(feitas.get(t["id"], ()))
            falta = programados - fez
            if falta > 0 and (esquecida is None or falta > esquecida["faltou"]):
                esquecida = {"nome": t["nome"], "feitas": fez, "programadas": programados, "faltou": falta}
        variacao = None if not pontos_ant else round((pontos - pontos_ant) * 100 / pontos_ant)
        return {"inicio": inicio, "fim": fim, "pontos": pontos, "tarefas": tarefas, "pontos_anterior": pontos_ant,
                "tarefas_anterior": tarefas_ant, "variacao": variacao, "melhor_dia": melhor, "esquecida": esquecida,
                "sequencia": self.sequencia_atual()}

    DIAS_DA_SEMANA = ("segunda", "terça", "quarta", "quinta", "sexta", "sábado", "domingo")

    def texto_resumo_da_semana(self, r=None):
        """O resumo em linhas de texto (igual no PC e no celular)."""
        r = r or self.resumo_da_semana()
        def fmt_num(v):
            return str(int(v)) if float(v).is_integer() else f"{v:.1f}".replace(".", ",")
        linhas = [f"Semana de {r['inicio'].strftime('%d/%m')} a {r['fim'].strftime('%d/%m')}",
                  f"{fmt_num(r['pontos'])} pontos · {r['tarefas']} tarefa{'s' if r['tarefas'] != 1 else ''} feita{'s' if r['tarefas'] != 1 else ''}"]
        if r["variacao"] is not None:
            sinal = "+" if r["variacao"] >= 0 else "−"
            linhas.append(f"{sinal}{abs(r['variacao'])}% de pontos em relação à semana anterior ({fmt_num(r['pontos_anterior'])})")
        elif r["pontos"]:
            linhas.append("Na semana anterior não houve pontos.")
        if r["melhor_dia"]:
            dia, g = r["melhor_dia"]
            linhas.append(f"Melhor dia: {self.DIAS_DA_SEMANA[dia.weekday()]} {dia.strftime('%d/%m')} (+{fmt_num(g)})")
        if r["esquecida"]:
            e = r["esquecida"]
            linhas.append(f"Mais esquecida: {e['nome']} ({e['feitas']} de {e['programadas']} dias)")
        elif r["tarefas"]:
            linhas.append("Nenhuma recorrente esquecida. Muito bem!")
        if r["sequencia"] > 1:
            linhas.append(f"Sequência atual: {r['sequencia']} dias")
        return linhas

    def horario_produtivo(self, dias=60, hoje=None):
        """Em que hora você mais marca tarefas (últimos `dias` dias): {"por_hora": [24 contagens], "hora", "parte"}
        (parte = fração das tarefas naquela hora) ou None sem tarefas no período."""
        hoje = hoje or date.today()
        desde = (hoje - timedelta(days=dias - 1)).isoformat()
        por_hora = [0] * 24
        for e in efetivos_atuais(self.d):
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
