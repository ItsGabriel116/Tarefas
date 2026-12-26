"""Parte da camada de dados: tarefas.

ARQUIVO COMPARTILHADO entre o PC e o celular (idêntico nos dois)."""

import copy

from regras import (gatilho_de, gatilho_feitas,
    ORDENS_TAREFAS, _NO_PERIODO, _POR, agora, bonus_da_sequencia_da_tarefa, chave_nome, conclusoes_por_tarefa,
    conta_na_sequencia, data_proxima, fim_do_dia, fmt_quantidade, numero_valido, pausada_em, quantidade_valida,
    texto_quantidade,
    date, hora_valida, instante, intervalo_valido, limite_da_tarefa, limite_semanal, limite_valido, ordenar_tarefas, periodo_da_tarefa, subtarefas_feitas, reconstruir,
    timedelta, uuid,
)


_MANTER = object()  # editar_tarefa: argumento não informado = mantém o valor atual
MAX_NOTAS = 2000  # anotações de uma tarefa (texto livre: detalhes, links, endereços)


def notas_validas(texto):
    """Anotações: texto livre sem espaços sobrando nas pontas, até MAX_NOTAS caracteres ("" = sem anotação)."""
    return str(texto or "").replace("\r\n", "\n").strip()[:MAX_NOTAS]


class TarefasMixin:
    def verificar_resets(self):
        """Detecta virada de dia/semana (as marcas de concluída são recalculadas dos eventos).
        Retorna True se algo mudou."""
        hoje = date.today()
        r = self.d["ultimo_reset"]
        mudou = False
        # Resgata automaticamente pendências de dias anteriores, inclusive depois do programa ficar fechado.
        if self.resgatar_pendentes(salvar=False):
            mudou = True
        if r["dia"] != hoje.isoformat():
            r["dia"] = hoje.isoformat()
            if self.d["sequencia"]["atual"] and not self._continua(hoje):
                # a sequência quebrou: fica registrado (não depende de como as tarefas estiverem depois)
                self._evento("quebra", "Sequência zerada", 0, dia=hoje.isoformat(), oculto=True)
            mudou = True
        semana = self._inicio_semana_de(hoje).isoformat()
        if r["semana"] != semana:
            r["semana"] = semana
            mudou = True
        if mudou:
            reconstruir(self.d)
            self.salvar()
        return mudou

    def pontos_da_tarefa(self, tarefa):
        return self.d["config"]["pontos"][tarefa["tipo"]][tarefa["dificuldade"]]

    @staticmethod
    def _visivel_em(tarefa, dia_semana):
        """Recorrentes podem ter dias específicos (lista vazia = todos os dias). Outros tipos sempre aparecem."""
        if tarefa["tipo"] != "diaria":
            return True
        dias = tarefa.get("dias") or []
        return not dias or dia_semana in dias

    def tarefa_visivel_hoje(self, tarefa):
        if pausada_em(tarefa) and not tarefa.get("concluida"):
            return False  # pausada: fica em "Futuras" até a pausa acabar
        if tarefa["tipo"] == "diaria" and limite_valido(tarefa.get("limite")):
            return True  # com limite: pode ser feita em qualquer dia
        g = gatilho_de(self.d, tarefa)
        if g:  # complementar: aparece quando a outra chega às N vezes
            return bool(tarefa.get("concluida") or tarefa.get("resgate_pendente")) or gatilho_feitas(self.d, tarefa) >= g[1]
        prox = data_proxima(tarefa)
        if prox is not None:  # por intervalo: aparece quando vence (e fica, atrasada, até ser feita) ou se foi feita hoje
            return bool(tarefa.get("concluida")) or date.today() >= prox
        return self._visivel_em(tarefa, date.today().weekday())

    def texto_gatilho(self, t):
        """"Após 3× Banho (2/3)" de uma complementar, ou None."""
        g = gatilho_de(self.d, t)
        if not g:
            return None
        return f"Após {g[1]}× {g[0]['nome']} ({min(gatilho_feitas(self.d, t), g[1])}/{g[1]})"

    def definir_gatilho(self, id_, origem_id, vezes=1):
        """Faz a tarefa abrir depois de `vezes` conclusões de outra (origem_id None desliga)."""
        t = self._achar("tarefas", id_)
        if not t:
            return False, "Tarefa não encontrada."
        atual = t.get("gatilho")
        if not origem_id:
            if atual:
                t["gatilho"] = None
                self._tocar(t)
                reconstruir(self.d)
                self.salvar()
            return True, ""
        origem = self._achar("tarefas", origem_id)
        try:
            vezes = int(vezes)
        except (TypeError, ValueError):
            vezes = 0
        if not origem or origem is t or origem.get("gatilho") or origem.get("evitar"):
            return False, "Escolha outra tarefa (que não seja complementar)."
        if not 1 <= vezes <= 99:
            return False, "Em \"vezes\", use um número de 1 a 99."
        if atual and (atual["tarefa"], atual["vezes"]) == (origem_id, vezes):
            return True, ""
        desde = atual["desde"] if atual and atual["tarefa"] == origem_id else agora()
        t.update(tipo="diaria", dias=[], intervalo=None, limite=None,
                 gatilho={"tarefa": origem_id, "vezes": vezes, "desde": desde})
        self._tocar(t)
        reconstruir(self.d)
        self.salvar()
        return True, ""

    def origens_de_gatilho(self, id_=None):
        """Tarefas que podem disparar uma complementar."""
        return [t for t in self.d["tarefas"] if t["id"] != id_ and not t.get("gatilho") and not t.get("evitar")]

    @staticmethod
    def _limite_para(tipo, limite):
        """Recorrente: até N vezes por dia/semana/mês. Semanal: até N (2+) vezes por semana. Outra: sem limite."""
        if tipo == "diaria":
            return limite_valido(limite)
        if tipo == "semanal":
            return limite_semanal(limite)
        return None

    MAX_SUBTAREFAS = 30

    @classmethod
    def _subtarefas_de(cls, nomes, atuais=()):
        """Lista de subtarefas a partir dos nomes (um por item, na ordem). Uma que já existia com o mesmo nome
        mantém o id e o estado."""
        por_nome = {s["nome"]: s for s in atuais or ()}
        saida, vistos = [], set()
        for nome in nomes or ():
            nome = " ".join(str(nome).split())[:80]
            if not nome or nome in vistos:
                continue
            vistos.add(nome)
            antiga = por_nome.get(nome)
            saida.append(dict(antiga) if antiga else {"id": uuid.uuid4().hex[:6], "nome": nome, "feita": None})
            if len(saida) >= cls.MAX_SUBTAREFAS:
                break
        return saida

    def adicionar_tarefa(self, nome, tipo, dificuldade, dias=None, intervalo=None, limite=None, subtarefas=None,
                         lembrete=None, evitar=False, notas="", salvar=True, quantidade=None):
        """`evitar`: hábito a evitar (marcar tira os pontos da dificuldade; vira "Outra", sem repetição).
        `lembrete`: hora ("HH:MM") de um lembrete só desta tarefa, ou None."""
        if evitar:
            tipo, dias, intervalo, limite, subtarefas = "outra", None, None, None, None
        limite = self._limite_para(tipo, limite)
        intervalo = intervalo_valido(intervalo) if (tipo == "diaria" and not limite) else None
        quantidade = None if (evitar or limite) else quantidade_valida(quantidade)
        ultima = max([x.get("posicao") or 0.0 for x in self.d["tarefas"]] or [0.0])
        t = {
            "id": uuid.uuid4().hex[:8],
            "nome": nome,
            "tipo": tipo,
            "dificuldade": dificuldade,
            "dias": sorted(set(dias)) if (tipo == "diaria" and dias and not intervalo and not limite) else [],
            "intervalo": intervalo,
            "limite": limite,
            "criada_em": agora(),
            "subtarefas": self._subtarefas_de(subtarefas),
            "posicao": ultima + 1000.0,  # "Minha ordem": as novas vão para o fim
            "lembrete": hora_valida(lembrete),
            "evitar": bool(evitar),
            "notas": notas_validas(notas),
            "quantidade": quantidade,
            "concluida": False,
            "concluida_em": None,
            "arquivada": False,
            "pontos_ganhos": 0,
        }
        self._tocar(t)
        self.d["tarefas"].append(t)
        if salvar:
            reconstruir(self.d)
            self.salvar()
        return t

    def editar_tarefa(self, id_, nome, tipo, dificuldade, dias=None, intervalo=None, limite=None, subtarefas=None,
                      lembrete=_MANTER, evitar=_MANTER, notas=_MANTER, quantidade=_MANTER):
        """subtarefas=None mantém as que existem; uma lista substitui. lembrete/evitar não informados: mantêm."""
        t = self._achar("tarefas", id_)
        nome = nome.strip()
        if not t or not nome:
            return
        if lembrete is not _MANTER:
            t["lembrete"] = hora_valida(lembrete)
        if evitar is not _MANTER:
            t["evitar"] = bool(evitar)
        if notas is not _MANTER:
            t["notas"] = notas_validas(notas)
        if t.get("evitar"):
            tipo, dias, intervalo, limite = "outra", None, None, None
            subtarefas = []
        t["nome"] = nome
        t["tipo"] = tipo
        t["dificuldade"] = dificuldade
        limite = self._limite_para(tipo, limite)
        intervalo = intervalo_valido(intervalo) if (tipo == "diaria" and not limite) else None
        t["limite"] = limite
        t["intervalo"] = intervalo
        t["dias"] = sorted(set(dias)) if (tipo == "diaria" and dias and not intervalo and not limite) else []
        if quantidade is not _MANTER:
            t["quantidade"] = quantidade_valida(quantidade)
        if t.get("evitar") or limite:
            t["quantidade"] = None
        if subtarefas is not None:
            t["subtarefas"] = self._subtarefas_de(subtarefas, t.get("subtarefas"))
        self._tocar(t)
        reconstruir(self.d)  # mudou de tipo: o período muda e ela volta como tarefa em aberto
        self.salvar()

    def alternar_subtarefa(self, id_, sub_id):
        """Marca ou desmarca uma subtarefa no período atual. Marcar a última conclui a tarefa (como tocar na caixa
        dela): os pontos seguem a regra de sempre. Retorna (ok, mensagem); mensagem vazia se não há o que avisar."""
        t = self._achar("tarefas", id_)
        sub = next((s for s in (t or {}).get("subtarefas") or [] if s["id"] == sub_id), None)
        if not t or not sub:
            return False, "Subtarefa não encontrada."
        if t.get("concluida") or t.get("resgate_pendente"):
            return False, "Desmarque a tarefa para mexer nas subtarefas."
        periodo = periodo_da_tarefa(self.d, t)
        sub["feita"] = None if sub.get("feita") == periodo else periodo
        self._tocar(t)
        feitas, total = subtarefas_feitas(self.d, t)
        if feitas < total:
            self.salvar()
            return True, ""
        ok, msg = (self.registrar_tarefa if limite_da_tarefa(t) else self.alternar_tarefa)(id_)
        if ok and limite_da_tarefa(t):
            for s in t["subtarefas"]:  # tarefa de várias vezes no período: a lista recomeça para a próxima vez
                s["feita"] = None
            self._tocar(t)
            self.salvar()
        return ok, msg or "Todas as subtarefas feitas: tarefa marcada."

    def remover_tarefa(self, id_):
        t = self._achar("tarefas", id_)
        self._ultima_removida = dict(t) if t else None  # para "Desfazer" (só nesta execução do programa)
        self._remover("tarefas", id_)
        self.salvar()

    def restaurar_tarefa(self, id_=None):
        """Desfaz a última remoção de tarefa. Volta com um carimbo novo: na sincronização, "alterada depois de
        removida" vence a remoção, mesmo que o outro aparelho já a tenha recebido. Retorna (ok, mensagem)."""
        t = getattr(self, "_ultima_removida", None)
        if not t or (id_ is not None and t["id"] != id_):
            return False, "Não há remoção para desfazer."
        if self._achar("tarefas", t["id"]):
            self._ultima_removida = None
            return False, "A tarefa já está na lista."
        self.d["tarefas"].append(t)
        self._tirar_da_lixeira("tarefas", t["id"])
        removida_em = self.d["removidos"]["tarefas"].pop(t["id"], None)
        if removida_em and instante(removida_em) > instante(t.get("modificado_em", "")):
            t["modificado_em"] = removida_em  # o carimbo novo (abaixo) fica estritamente depois da remoção
        self._tocar(t)
        self._ultima_removida = None
        reconstruir(self.d)
        self.salvar()
        return True, f"“{t['nome']}” voltou para a lista."

    def mover_tarefa(self, id_, anterior_id=None, proximo_id=None):
        """"Minha ordem": põe a tarefa entre `anterior_id` e `proximo_id` (as vizinhas na lista que a pessoa vê, que
        pode estar filtrada). Só a tarefa movida muda (duas ordenações em aparelhos diferentes se combinam melhor)."""
        t = self._achar("tarefas", id_)
        if t is None:
            return False
        def pos(outro_id):
            o = self._achar("tarefas", outro_id) if outro_id else None
            return o.get("posicao") if o is not None and isinstance(o.get("posicao"), (int, float)) else None
        antes, depois = pos(anterior_id), pos(proximo_id)
        if antes is None and depois is None:
            nova = 1000.0
        elif antes is None:
            nova = depois - 1000.0
        elif depois is None:
            nova = antes + 1000.0
        else:
            nova = (antes + depois) / 2
        if antes is not None and depois is not None and abs(depois - antes) < 1e-6:  # posições coladas: reorganiza
            ordem = ordenar_tarefas([x for x in self.d["tarefas"] if x["id"] != id_], "manual", self.pontos_da_tarefa)
            i = next((k for k, x in enumerate(ordem) if x["id"] == proximo_id), len(ordem))
            ordem.insert(i, t)
            for k, x in enumerate(ordem, start=1):
                x["posicao"] = 1000.0 * k
                self._tocar(x)
        else:
            t["posicao"] = nova
            self._tocar(t)
        self.salvar()
        return True

    def definir_ordenacao_tarefas(self, ordem):
        if ordem in ORDENS_TAREFAS and self.d["config"].get("ordenacao_tarefas") != ordem:
            self.d["config"]["ordenacao_tarefas"] = ordem
            self.salvar()

    def tarefas_em_ordem(self, tarefas):
        """Na ordem escolhida, com as fixadas (estrela) sempre em cima."""
        ordem = ordenar_tarefas(tarefas, self.d["config"].get("ordenacao_tarefas", "nome"), self.pontos_da_tarefa)
        return sorted(ordem, key=lambda t: not t.get("fixada"))

    def fixar_tarefa(self, id_, fixada=None):
        """Fixa (ou solta) a tarefa no topo da lista. `fixada=None` alterna. Retorna o novo estado ou None."""
        t = self._achar("tarefas", id_)
        if not t:
            return None
        t["fixada"] = (not t.get("fixada")) if fixada is None else bool(fixada)
        self._tocar(t)
        self.salvar()
        return t["fixada"]

    MAX_DIAS_PAUSA = 366

    def pausar_tarefa(self, id_, ate):
        """Pausa a tarefa até a data `ate` (inclusive; date ou None para tirar a pausa). Pausada, ela sai de "Em
        aberto" (fica em "Futuras"), não avisa nem conta na sequência. Retorna (ok, mensagem)."""
        t = self._achar("tarefas", id_)
        if not t:
            return False, "Tarefa não encontrada."
        if ate is None:
            if not t.get("pausada_ate"):
                return True, ""
            t["pausada_ate"] = None
            msg = f"“{t['nome']}” voltou."
        else:
            hoje = date.today()
            if ate < hoje:
                return False, "A data da pausa já passou."
            if (ate - hoje).days > self.MAX_DIAS_PAUSA:
                return False, "A pausa pode ter no máximo um ano."
            t["pausada_ate"] = ate.isoformat()
            msg = f"“{t['nome']}” pausada até {ate.strftime('%d/%m')}. Volta sozinha em {(ate + timedelta(days=1)).strftime('%d/%m')}."
        self._tocar(t)
        reconstruir(self.d)
        self.salvar()
        return True, msg

    MAX_VARIAS = 50

    def adicionar_varias(self, texto, tipo, dificuldade, dias=None):
        """Cria uma tarefa por linha de `texto` (linhas vazias e nomes repetidos ou já existentes são pulados).
        Retorna (criadas, puladas)."""
        existentes = {" ".join(t["nome"].split()).casefold() for t in self.d["tarefas"]}
        criadas = puladas = 0
        for linha in str(texto or "").replace("\r", "\n").split("\n"):
            nome = " ".join(linha.strip().lstrip("-•*·").split())[:80]
            if not nome:
                continue
            chave = nome.casefold()
            if chave in existentes or criadas >= self.MAX_VARIAS:
                puladas += 1
                continue
            existentes.add(chave)
            self.adicionar_tarefa(nome, tipo, dificuldade, dias=dias, salvar=False)
            criadas += 1
        if criadas:
            reconstruir(self.d)
            self.salvar()
        return criadas, puladas

    @staticmethod
    def linhas_de_tarefas(texto):
        """Quantas tarefas um texto colado criaria (linhas com conteúdo)."""
        return sum(1 for x in str(texto or "").replace("\r", "\n").split("\n") if x.strip().lstrip("-•*·").strip())

    def sequencia_da_tarefa(self, t, ate=None, dias_feitos=None):
        """Dias seguidos (até `ate`, inclusive se feita nele) em que a recorrente foi feita. Os dias em que ela não
        estava agendada (dias da semana, pausa) não contam nem quebram. Só para as que entram na sequência."""
        ate = ate or date.today()
        if dias_feitos is None:
            dias_feitos = {e["ts"][:10] for e in conclusoes_por_tarefa(self.d).get(t["id"], ())}
        dia = ate if ate.isoformat() in dias_feitos else ate - timedelta(days=1)
        seq = neutros = 0
        while neutros <= 14 and seq < 1000:
            if dia.isoformat() in dias_feitos:
                seq += 1
                neutros = 0
            elif not self._visivel_em(t, dia.weekday()) or pausada_em(t, dia):
                neutros += 1
            else:
                break
            dia -= timedelta(days=1)
        return seq

    def _bonus_sequencia(self, t, dia):
        """(% a mais, dias seguidos contando `dia`) para a conclusão de uma recorrente, ou (0, n)."""
        if not conta_na_sequencia(t) or not self.d["config"]["sequencia"].get("bonus_tarefa", True):
            return 0, 0
        n = self.sequencia_da_tarefa(t, dia - timedelta(days=1)) + 1
        return bonus_da_sequencia_da_tarefa(n), n

    def limpar_concluidas(self):
        """'Outras' concluídas são removidas; recorrentes/semanais concluídas são só arquivadas
        (somem da lista e voltam para 'Em aberto' no próximo reset). O histórico é mantido.
        Retorna (removidas, arquivadas)."""
        removidas = arquivadas = 0
        for t in list(self.d["tarefas"]):
            if t["concluida"] and not t.get("arquivada"):
                if t["tipo"] == "outra":
                    self._remover("tarefas", t["id"])
                    removidas += 1
                else:
                    t["arquivada"] = True
                    arquivadas += 1
        if removidas or arquivadas:
            self.salvar()
        return removidas, arquivadas

    # ---- modelos de rotina ----
    CAMPOS_MODELO = ("nome", "tipo", "dificuldade", "dias", "intervalo", "limite", "lembrete", "evitar", "notas")

    def salvar_modelo(self, nome, ids):
        """Guarda as tarefas `ids` como um modelo ("Rotina da manhã") para criar todas de novo depois."""
        nome = str(nome or "").strip()[:60]
        tarefas = []
        for id_ in ids:
            t = self._achar("tarefas", id_)
            if t:
                copia = {c: copy.deepcopy(t.get(c)) for c in self.CAMPOS_MODELO}
                copia["subtarefas"] = [s["nome"] for s in t.get("subtarefas") or []]
                tarefas.append(copia)
        if not nome or not tarefas:
            return False, "Dê um nome e escolha pelo menos uma tarefa."
        m = {"id": uuid.uuid4().hex, "nome": nome, "tarefas": tarefas, "criada_em": agora()}
        self.d.setdefault("modelos", []).append(m)
        self._tocar(m)
        self.salvar()
        return True, f"Modelo “{nome}” salvo com {len(tarefas)} tarefa{'s' if len(tarefas) != 1 else ''}."

    def aplicar_modelo(self, id_):
        """Cria as tarefas do modelo. Pula as que já existem com o mesmo nome (e não arquivadas). (ok, mensagem)"""
        m = self._achar("modelos", id_)
        if not m:
            return False, "Modelo não encontrado."
        mesmo = lambda nome: " ".join(str(nome).split()).casefold()  # noqa: E731
        existentes = {mesmo(t["nome"]) for t in self.d["tarefas"] if not t.get("arquivada")}
        criadas = puladas = 0
        for x in m["tarefas"]:
            if mesmo(x.get("nome", "")) in existentes:
                puladas += 1
                continue
            self.adicionar_tarefa(x["nome"], x.get("tipo") or "outra", x.get("dificuldade") or "facil", x.get("dias"),
                                  x.get("intervalo"), x.get("limite"), subtarefas=x.get("subtarefas"),
                                  lembrete=x.get("lembrete"), evitar=bool(x.get("evitar")), notas=x.get("notas") or "",
                                  salvar=False)
            existentes.add(mesmo(x["nome"]))
            criadas += 1
        if criadas:  # grava uma vez só, no fim
            reconstruir(self.d)
            self.salvar()
        msg = f"{criadas} tarefa{'s' if criadas != 1 else ''} criada{'s' if criadas != 1 else ''}"
        if puladas:
            msg += f"; {puladas} já existia{'m' if puladas != 1 else ''}"
        return True, msg + "."

    def remover_modelo(self, id_):
        self._remover("modelos", id_)
        self.salvar()

    def modelos(self):
        return sorted(self.d.get("modelos", []), key=lambda m: chave_nome(m["nome"]))

    def lembretes_do_dia(self, dia, hoje=None):
        """Tarefas com lembrete ("lembrete": "HH:MM") que devem avisar em `dia` (hoje ou num dos próximos dias).
        Hoje: só as que ainda não foram feitas. Dias seguintes: as que estarão em aberto (recorrentes nos dias delas;
        semanais feitas nesta semana voltam na semana que vem; "outras" já feitas não avisam mais)."""
        hoje = hoje or date.today()
        saida = []
        for t in self.d["tarefas"]:
            if not t.get("lembrete") or t.get("arquivada") or pausada_em(t, dia):
                continue
            if t.get("evitar"):
                saida.append(t)
                continue
            feita = bool(t.get("concluida") or t.get("resgate_pendente"))
            if t["tipo"] == "diaria":
                if gatilho_de(self.d, t):  # não dá para prever o dia: só hoje, se já abriu
                    vale = dia == hoje and not feita and self.tarefa_visivel_hoje(t)
                elif limite_valido(t.get("limite")):
                    vale = dia > hoje or not feita
                else:
                    prox = data_proxima(t)
                    if prox is not None:
                        vale = dia >= prox and (dia > hoje or not feita)
                    else:
                        vale = self._visivel_em(t, dia.weekday()) and (dia > hoje or not feita)
            elif t["tipo"] == "semanal":
                vale = (self._inicio_semana_de(dia) > self._inicio_semana_de(hoje)) or not feita
            else:
                vale = not feita
            if vale:
                saida.append(t)
        return saida

    def _diarias_do_dia(self, dia):
        return [
            t for t in self.d["tarefas"]
            if conta_na_sequencia(t) and self._visivel_em(t, dia.weekday()) and not pausada_em(t, dia)
        ]

    def _continua(self, hoje):
        """A sequência segue valendo se nenhum dia 'com recorrentes' ficou em branco desde o último dia contado.
        Dias sem nenhuma recorrente agendada são neutros: não quebram nem contam."""
        ultimo = self.d["sequencia"]["ultimo_dia"]
        if not ultimo:
            return False
        u = date.fromisoformat(ultimo)
        intervalo = (hoje - u).days - 1  # dias entre o último contado e hoje (sem contar hoje)
        d_ = u + timedelta(days=1)
        for _ in range(min(max(intervalo, 0), 7)):
            if self._diarias_do_dia(d_):
                return False
            d_ += timedelta(days=1)
        return True

    def sequencia_atual(self):
        return self.d["sequencia"]["atual"] if self._continua(date.today()) else 0

    def info_sequencia(self):
        cfg = self.d["config"]["sequencia"]
        hoje_lista = self._diarias_do_dia(date.today())
        dias = self.sequencia_atual()
        return {
            "ativa": cfg["ativa"],
            "dias": dias,
            "hoje_ok": self.d["sequencia"]["ultimo_dia"] == date.today().isoformat(),
            "tem_diarias": bool(hoje_lista),
            "ha_diarias": any(conta_na_sequencia(t) for t in self.d["tarefas"]),
            "faltam": sum(1 for t in hoje_lista if not t["concluida"]),
            "total": len(hoje_lista),
            "proximo_bonus": cfg["bonus_por_dia"] * min(dias + 1, cfg["teto_dias"]),
        }

    def _verificar_sequencia(self):
        """Chamado ao concluir uma recorrente. Se todas as de hoje estão feitas e o dia ainda não foi
        contado, avança a sequência e paga o bônus. Retorna (dias, bônus) ou None."""
        cfg = self.d["config"]["sequencia"]
        if not cfg["ativa"]:
            return None
        hoje = date.today()
        diarias = self._diarias_do_dia(hoje)
        if not diarias or not all(t["concluida"] for t in diarias):
            return None
        s = self.d["sequencia"]
        if s["ultimo_dia"] == hoje.isoformat():
            return None
        novo = (s["atual"] if self._continua(hoje) else 0) + 1
        bonus = cfg["bonus_por_dia"] * min(novo, cfg["teto_dias"])
        self._evento("bonus", f"Bônus de sequência ({novo} dia{'s' if novo != 1 else ''})", bonus,
                     dia=hoje.isoformat(), dias=novo)
        reconstruir(self.d)
        return novo, bonus

    def alternar_tarefa(self, id_):
        """Marca ou desmarca uma tarefa. Retorna (ok, mensagem).

        Tarefas comuns não pontuam ao marcar: ficam "aguardando resgate" (campo local `resgate_pendente`) e os
        pontos só entram em `resgatar_tarefa`. Desmarcar uma pendente só tira a marca; desmarcar uma já resgatada
        desfaz os pontos (e o bônus de sequência que ela tenha fechado). Tarefas com limite registram direto."""
        t = self._achar("tarefas", id_)
        if not t:
            return False, "Tarefa não encontrada."
        if t.get("evitar"):
            return self.registrar_deslize(id_)
        if limite_da_tarefa(t):
            return self.desfazer_ultima(id_) if t["concluida"] else self.registrar_tarefa(id_)
        if t.get("resgate_pendente"):
            t["resgate_pendente"] = False
            t.pop("resgate_pendente_em", None)
            t.pop("marcada_as", None)
            t.pop("gatilho_marcado", None)
            self._tocar(t)
            self.salvar()
            return True, "Conclusão desmarcada."
        if not t["concluida"]:
            t["resgate_pendente"] = True
            t["resgate_pendente_em"] = date.today().isoformat()
            if t.get("gatilho"):
                t["gatilho_marcado"] = gatilho_feitas(self.d, t)
            t["marcada_as"] = agora()[11:16]  # só para mostrar "feita às" enquanto espera o resgate
            self._tocar(t)
            self.salvar()
            return True, "Tarefa concluída. Resgate os pontos para finalizar."
        aviso = ""
        pts = t["pontos_ganhos"]
        bh = self.d["sequencia"]["bonus_hoje"]
        reverter = bool(conta_na_sequencia(t) and bh)
        if self.d["pontos"] - pts - (bh["pontos"] if reverter else 0) < 0:
            return False, "Não dá para desfazer: os pontos já foram gastos em recompensas."
        self._evento("desfazer", f"Desfez: {t['nome']}", -pts, ref=t["evento_conclusao"])
        if reverter:  # a recorrente desfeita invalida o dia da sequência que ela fechou
            self._evento("desfazer", "Desfez bônus de sequência", -bh["pontos"], ref=bh["evento"])
            aviso = "Bônus de sequência de hoje desfeito"
        reconstruir(self.d)
        self.salvar()
        return True, aviso

    def _pontos_com_bonus(self, t, dia):
        """(pontos, extras do evento, texto) da conclusão, com o bônus por sequência da própria tarefa."""
        pts = self.pontos_da_tarefa(t)
        pct, n = self._bonus_sequencia(t, dia)
        if not pct or pts <= 0:
            return pts, {}, ""
        extra = max(1, round(pts * pct / 100))
        return pts + extra, {"bonus_seq": pct, "seq_tarefa": n}, f" (+{pct}% por {n} dias seguidos)"

    def _creditar_pendente(self, t):
        """Credita uma tarefa pendente (sem salvar nem checar a sequência). Retorna os pontos."""
        pts, extras, texto = self._pontos_com_bonus(t, date.today())
        self._ultimo_bonus_texto = texto  # o resgate de uma tarefa mostra o bônus na mensagem
        self._evento("concluir", f"Concluiu: {t['nome']}", pts, tarefa=t["id"],
                     periodo=periodo_da_tarefa(self.d, t), resgate_manual=True, **extras)
        t["resgate_pendente"] = False
        t.pop("resgate_pendente_em", None)
        t.pop("marcada_as", None)
        self._tocar(t)
        return pts

    def _aviso_sequencia(self):
        res = self._verificar_sequencia()
        if not res:
            return ""
        dias, bonus = res
        aviso = f" Sequência de {dias} dia{'s' if dias != 1 else ''}!"
        if bonus:
            aviso += f" Bônus: +{bonus}."
        return aviso

    def resgatar_tarefa(self, id_):
        """Credita uma tarefa pendente uma única vez e verifica a sequência das recorrentes."""
        t = self._achar("tarefas", id_)
        if not t:
            return False, "Tarefa não encontrada."
        if not t.get("resgate_pendente"):
            return False, "Esta tarefa não está aguardando resgate."
        # A verificação do estado e o evento são gravados juntos; repetir a ação não duplica pontos.
        pts = self._creditar_pendente(t)
        bonus = self._ultimo_bonus_texto
        reconstruir(self.d)
        aviso = self._aviso_sequencia() if conta_na_sequencia(t) else ""
        self.salvar()
        return True, f"+{pts} pontos resgatados{bonus}.{aviso}"

    def quantas_aguardando_resgate(self):
        """Quantas tarefas estão marcadas e aguardando resgate (para o botão "Resgatar todas")."""
        return sum(1 for t in self.d["tarefas"] if t.get("resgate_pendente") and not t.get("arquivada"))

    def resgatar_todas(self):
        """Resgata de uma vez todas as tarefas aguardando resgate, com uma só gravação. As de dias anteriores
        entram como resgate automático (do dia em que foram marcadas); as de hoje valem hoje, e a sequência
        das recorrentes é conferida uma única vez no fim. Retorna (ok, mensagem)."""
        automaticas = self.resgatar_pendentes(salvar=False)
        pendentes = [t for t in self.d["tarefas"] if t.get("resgate_pendente") and not t.get("arquivada")]
        if not pendentes and not automaticas:
            return False, "Não há tarefas aguardando resgate."
        total = 0
        sequencia = False
        for t in pendentes:
            total += self._creditar_pendente(t)
            sequencia = sequencia or bool(conta_na_sequencia(t))
        reconstruir(self.d)
        aviso = self._aviso_sequencia() if sequencia else ""
        self.salvar()
        n = len(pendentes)
        if not n:
            return True, "Resgate automático dos dias anteriores concluído."
        return True, f"{n} tarefa{'s' if n != 1 else ''} resgatada{'s' if n != 1 else ''}: +{total} pontos.{aviso}"

    def resgatar_pendentes(self, salvar=True):
        """Resgata sozinho as pendências de dias anteriores (seguro para chamadas repetidas). O resgate vale
        para o dia em que a tarefa foi marcada: o período e a hora do evento são os desse dia, para não
        marcar como feita a ocorrência de hoje nem jogar os pontos nas estatísticas de hoje."""
        hoje = date.today().isoformat()
        pendentes = [t for t in self.d["tarefas"]
                     if t.get("resgate_pendente")
                     and t.get("resgate_pendente_em") and t["resgate_pendente_em"] < hoje]
        if not pendentes:
            return False
        for t in pendentes:
            dia = t["resgate_pendente_em"]
            pts, extras, _ = self._pontos_com_bonus(t, date.fromisoformat(dia))
            e = self._evento("concluir", f"Concluiu: {t['nome']} (resgate automático)", pts,
                             tarefa=t["id"], periodo=periodo_da_tarefa(self.d, t, date.fromisoformat(dia)),
                             resgate_automatico=True, **extras)
            e["ts"] = fim_do_dia(date.fromisoformat(dia))
            # mesmo id nos dois aparelhos: se os dois resgatam sozinhos, o evento é um só depois da sincronização
            id_fixo = f"auto-{t['id']}-{dia}"
            if all(x["id"] != id_fixo for x in self.d["eventos"]):
                e["id"] = id_fixo
            t["resgate_pendente"] = False
            t.pop("resgate_pendente_em", None)
            t.pop("marcada_as", None)
            self._tocar(t)
        reconstruir(self.d)
        if salvar:
            self.salvar()
        return True

    def reativar_tarefa(self, id_):
        """Semanal já concluída nesta semana: abre mais uma rodada para fazer de novo (e ganhar os pontos de novo)
        sem esperar a semana virar. Os pontos já ganhos ficam. Retorna (ok, mensagem)."""
        t = self._achar("tarefas", id_)
        if not t:
            return False, "Tarefa não encontrada."
        if t["tipo"] != "semanal":
            return False, "Só tarefas semanais podem ser reativadas."
        if limite_da_tarefa(t):
            return False, "Esta semanal já pode ser feita várias vezes na semana (use o +1)."
        if t.get("resgate_pendente"):
            return False, "Resgate os pontos desta tarefa antes de reativá-la."
        if not t["concluida"]:
            return False, "Esta tarefa já está em aberto."
        base = periodo_da_tarefa(self.d, t).split("#")[0]
        rodada = (t.get("rodadas") or {}).get(base, 1) + 1
        self._evento("reativar", f"Reativou: {t['nome']}", 0, tarefa=t["id"], periodo=base, rodada=rodada,
                     oculto=True)
        reconstruir(self.d)
        self.salvar()
        return True, f"Tarefa reativada: pode ser concluída de novo nesta semana ({rodada}ª vez)."

    def _reativacoes_atuais(self, t):
        """Eventos de reativação que abriram a rodada atual da semana (mais de um se feita nos dois aparelhos)."""
        base, _, n = periodo_da_tarefa(self.d, t).partition("#")
        if not n:
            return []
        cancelados = {e["ref"] for e in self.d["eventos"] if e["tipo"] == "desfazer"}
        return [e for e in self.d["eventos"]
                if e["tipo"] == "reativar" and e.get("tarefa") == t["id"] and e.get("periodo") == base
                and e.get("rodada") == int(n) and e["id"] not in cancelados]

    def pode_desfazer_reativacao(self, id_):
        t = self._achar("tarefas", id_)
        return bool(t and t["tipo"] == "semanal" and not t["concluida"] and not t.get("resgate_pendente")
                    and "#" in periodo_da_tarefa(self.d, t))

    def desfazer_reativacao(self, id_):
        """Reativou sem querer: volta a tarefa para concluída (enquanto a nova vez ainda não foi marcada)."""
        t = self._achar("tarefas", id_)
        if not t:
            return False, "Tarefa não encontrada."
        if not self.pode_desfazer_reativacao(id_):
            if t.get("resgate_pendente") or t.get("concluida"):
                return False, "Desmarque a tarefa antes de desfazer a reativação."
            return False, "Esta tarefa não foi reativada nesta semana."
        for e in self._reativacoes_atuais(t):
            self._evento("desfazer", f"Desfez reativação: {t['nome']}", 0, ref=e["id"], oculto=True)
        reconstruir(self.d)
        self.salvar()
        return True, "Reativação desfeita: a tarefa voltou para Concluídas."

    def registrar_progresso(self, id_, valor):
        """Tarefa com quantidade: soma `valor` ao que já foi feito no período. Ao chegar na meta, a tarefa fica
        marcada (aguardando resgate, como ao tocar na caixa). Retorna (ok, mensagem)."""
        t = self._achar("tarefas", id_)
        if not t:
            return False, "Tarefa não encontrada."
        q = quantidade_valida(t.get("quantidade"))
        if not q:
            return False, "Esta tarefa não tem quantidade."
        v = numero_valido(valor)
        if v is None:
            return False, "Digite um número maior que zero (ex.: 500 ou 1,5)."
        if t.get("concluida") or t.get("resgate_pendente"):
            return False, "A meta de hoje já foi atingida."
        unidade = f" {q['unidade']}" if q["unidade"] else ""
        self._evento("progresso", f"{t['nome']}: +{fmt_quantidade(v)}{unidade}", 0, tarefa=t["id"],
                     periodo=periodo_da_tarefa(self.d, t), valor=v, oculto=True)
        reconstruir(self.d)
        t = self._achar("tarefas", id_)
        if t["progresso"] + 1e-9 >= q["meta"]:
            ok, _ = self.alternar_tarefa(id_)  # meta atingida: marca (a pendência e o resgate seguem a regra de sempre)
            if ok:
                return True, f"Meta atingida ({texto_quantidade(t)})! Resgate os pontos para finalizar."
        self.salvar()
        return True, f"+{fmt_quantidade(v)}{unidade} · {texto_quantidade(t)}"

    def desfazer_progresso(self, id_):
        """Tira o último registro de quantidade do período (o "−"). Se a tarefa estava marcada só por ter batido a
        meta (e ainda não foi resgatada), volta para em aberto."""
        t = self._achar("tarefas", id_)
        if not t or not t.get("evento_progresso"):
            return False, "Não há registro para desfazer."
        if t.get("concluida"):
            return False, "A tarefa já foi resgatada: desmarque-a primeiro."
        ev = next((e for e in self.d["eventos"] if e["id"] == t["evento_progresso"]), None)
        self._evento("desfazer", f"Desfez: {ev['descricao'] if ev else t['nome']}", 0, ref=t["evento_progresso"],
                     oculto=True)
        reconstruir(self.d)
        t = self._achar("tarefas", id_)
        q = quantidade_valida(t.get("quantidade"))
        if t.get("resgate_pendente") and q and t["progresso"] + 1e-9 < q["meta"]:
            t["resgate_pendente"] = False
            t.pop("resgate_pendente_em", None)
            t.pop("marcada_as", None)
            self._tocar(t)
        self.salvar()
        return True, texto_quantidade(t) or ""

    def registrar_deslize(self, id_):
        """Hábito a evitar: aconteceu mais uma vez. Tira os pontos da tarefa na hora (pode deixar o saldo negativo)."""
        t = self._achar("tarefas", id_)
        if not t or not t.get("evitar"):
            return False, "Tarefa não encontrada."
        pts = self.pontos_da_tarefa(t)
        n = t.get("deslizes_hoje", 0) + 1
        self._evento("deslize", f"Hábito a evitar: {t['nome']} ({n}x hoje)", -pts, tarefa=t["id"])
        reconstruir(self.d)
        self.salvar()
        return True, f"−{pts} pontos ({n}x hoje)."

    def desfazer_deslize(self, id_):
        """Desfaz a última vez de hoje de um hábito a evitar (devolve os pontos)."""
        t = self._achar("tarefas", id_)
        if not t or not t.get("evento_deslize"):
            return False, "Nada para desfazer hoje."
        self._evento("desfazer", f"Desfez: {t['nome']}", self.pontos_da_tarefa(t), ref=t["evento_deslize"])
        reconstruir(self.d)
        self.salvar()
        return True, ""

    def registrar_tarefa(self, id_):
        """Tarefa com limite: registra mais uma vez (vale os pontos da tarefa) até o limite do período."""
        t = self._achar("tarefas", id_)
        if not t:
            return False, "Tarefa não encontrada."
        lim = limite_da_tarefa(t)
        if not lim:
            return self.alternar_tarefa(id_)
        if t["contagem"] >= lim["vezes"]:
            return False, f"Limite de {lim['vezes']}x {_POR[lim['por']]} já atingido."
        n = t["contagem"] + 1
        self._evento(
            "concluir", f"Concluiu: {t['nome']} ({n}/{lim['vezes']} {_NO_PERIODO[lim['por']]})",
            self.pontos_da_tarefa(t), tarefa=t["id"], periodo=periodo_da_tarefa(self.d, t), multi=True, limite=lim["vezes"],
        )
        reconstruir(self.d)
        self.salvar()
        return True, ""

    def desfazer_ultima(self, id_):
        """Tarefa com limite: desfaz a última vez registrada no período atual."""
        t = self._achar("tarefas", id_)
        if not t:
            return False, "Tarefa não encontrada."
        if t.get("contagem", 0) <= 0 or not t.get("evento_conclusao"):
            return False, "Nada para desfazer neste período."
        pts = t["pontos_ganhos"]
        if self.d["pontos"] - pts < 0:
            return False, "Não dá para desfazer: os pontos já foram gastos em recompensas."
        self._evento("desfazer", f"Desfez: {t['nome']}", -pts, ref=t["evento_conclusao"])
        reconstruir(self.d)
        self.salvar()
        return True, ""
