"""Lista de tarefas - dados, regras e persistência (sem interface).

Modelo pronto para sincronizar entre aparelhos:
  * cada ação que mexe em pontos vira um EVENTO com id único (a lista 'eventos');
  * o saldo, as marcas de 'concluída', a sequência e as estatísticas são CALCULADOS a partir dos eventos
    (função `reconstruir`), então juntar os eventos de dois aparelhos nunca perde nem duplica pontos;
  * tarefas e recompensas guardam a hora da última alteração (vence a mais recente) e as remoções ficam
    registradas em 'removidos' para não ressuscitarem na sincronização.
"""
import calendar
import copy
import functools
import json
import logging
import os
import re
import shutil
import sys
import time
import unicodedata
import uuid
from datetime import date, datetime, timedelta, timezone

try:
    from PIL import Image, ImageOps
except ImportError:  # no celular a biblioteca de imagens pode não existir: as imagens são só copiadas
    Image = ImageOps = None

TIPOS = {"diaria": "Recorrente", "semanal": "Semanal", "outra": "Outra"}
DIFICULDADES = {"facil": "Fácil", "media": "Média", "dificil": "Difícil"}
DIAS_SEMANA = ["Segunda", "Terça", "Quarta", "Quinta", "Sexta", "Sábado", "Domingo"]
DIAS_CURTOS = ["Seg", "Ter", "Qua", "Qui", "Sex", "Sáb", "Dom"]
ABAS = ["Tarefas", "Recompensas", "Estatísticas", "Histórico", "Configurações"]
MODOS = {"dark": "Escuro", "light": "Claro", "system": "Sistema"}
CORES = {
    "Azul": "#1f6aa5",
    "Verde": "#2e8b57",
    "Roxo": "#7b4fbf",
    "Laranja": "#d9822b",
    "Rosa": "#d6568f",
    "Vermelho": "#c0392b",
}
ORDENACOES = {
    "personalizada": "Posições personalizadas",
    "nome": "Nome",
    "preco_asc": "Preço (menor primeiro)",
    "preco_desc": "Preço (maior primeiro)",
    "data_desc": "Data de adição (recentes primeiro)",
    "data_asc": "Data de adição (antigas primeiro)",
    "progresso": "Mais próximas de resgatar",
}

PASTA_IMAGENS = "imagens"
FOTO_PROPORCAO = 3 / 4  # largura / altura da foto de uma recompensa (formato de pôster)
FOTO_MAX = (600, 800)  # tamanho máximo da foto já recortada
LADO_ORIGINAL = 1280  # a foto original (para reajustar o recorte depois) é guardada com até este tamanho


def caixa_maxima(larg, alt):
    """Maior caixa 3:4 centralizada dentro de uma imagem larg x alt, em frações (esq, topo, dir, base)."""
    w = min(larg, alt * FOTO_PROPORCAO)
    h = w / FOTO_PROPORCAO
    esq, topo = (larg - w) / 2, (alt - h) / 2
    return (esq / larg, topo / alt, (esq + w) / larg, (topo + h) / alt)


def caixa_valida(caixa):
    try:
        e, t, d, b = (float(x) for x in caixa)
    except (TypeError, ValueError):
        return False
    return 0 <= e < d <= 1.0001 and 0 <= t < b <= 1.0001 and (d - e) > 0.02 and (b - t) > 0.02
TAXA_PADRAO = 0.10  # R$ por ponto
VERSAO_DADOS = 2
MUITO_ANTIGO = "2000-01-01T00:00:00.000"  # marca de itens criados antes do modelo de sincronização
# Configurações que sincronizam entre aparelhos (o resto - tema, abas, visão - é de cada aparelho)
CONFIG_SINC = ("pontos", "inicio_semana", "sequencia", "taxa_ponto", "meta_recompensa")

PADRAO = {
    "pontos": 0,
    "config": {
        "pontos": {
            "diaria": {"facil": 5, "media": 10, "dificil": 20},
            "semanal": {"facil": 25, "media": 50, "dificil": 100},
            "outra": {"facil": 10, "media": 20, "dificil": 40},
        },
        "inicio_semana": 0,  # 0 = segunda
        "ordem_abas": list(ABAS),
        "abas_ocultas": [],
        "ordenacao_recompensas": "personalizada",
        "visao_recompensas": "lista",
        "sequencia": {"ativa": True, "bonus_por_dia": 5, "teto_dias": 7},
        "taxa_ponto": TAXA_PADRAO,
        "meta_recompensa": None,
        "tema": {"modo": "dark", "cor": CORES["Azul"], "banner": None},
    },
    "config_mod": {},
    "tarefas": [],
    "recompensas": [],
    "removidos": {"tarefas": {}, "recompensas": {}},
    "eventos": [],
    "historico": [],  # histórico antigo (anterior ao modelo de eventos), só para exibição
    "dispositivo_id": None,
    "ultimo_reset": {"dia": None, "semana": None},
    "sequencia": {"atual": 0, "ultimo_dia": None, "melhor": 0, "bonus_hoje": None},
    "sequencia_base_melhor": 0,
    "estatisticas": {
        "iniciada": False,
        "total_ganho": 0,
        "total_gasto": 0,
        "tarefas": 0,
        "resgates": 0,
        "dias": {},
    },
    "estatisticas_base": {"total_ganho": 0, "total_gasto": 0, "tarefas": 0, "resgates": 0, "dias": {}},
}


# ---------- funções utilitárias ----------
def agora():
    """Hora atual com o fuso do aparelho (ex.: 2026-10-24T01:24:00.123-03:00). Os 10 primeiros caracteres
    continuam sendo o dia local de quem fez a ação; para COMPARAR momentos (quem alterou por último, ordem dos
    eventos) use `instante`, que vale entre aparelhos com relógios em fusos diferentes."""
    return datetime.now().astimezone().isoformat(timespec="milliseconds")


def fim_do_dia(dia):
    """Último instante de um dia (date), no fuso do aparelho, no mesmo formato de `agora`."""
    return datetime(dia.year, dia.month, dia.day, 23, 59, 59).astimezone().isoformat(timespec="milliseconds")


@functools.lru_cache(maxsize=65536)
def instante(texto):
    """Chave para comparar momentos: o texto convertido para UTC (compara como texto). Aceita as horas novas (com
    fuso) e as antigas (sem fuso, lidas como hora local deste aparelho). Texto que não seja uma data é devolvido
    como veio. Em cache: a lista de eventos é reordenada a cada reconstrução."""
    if not texto or not isinstance(texto, str):
        return texto or ""
    try:
        momento = datetime.fromisoformat(texto)
    except ValueError:
        return texto
    if momento.tzinfo is None:
        momento = momento.astimezone()
    return momento.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%f")


@functools.lru_cache(maxsize=4096)
def chave_nome(texto):
    """Chave de ordenação alfabética: ignora acentos e maiúsculas e põe números em ordem natural
    ("Tarefa 2" vem antes de "Tarefa 10"). Em cache; o resultado só deve ser usado para comparar."""
    base = unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode().lower().strip()
    return [int(p) if p.isdigit() else p for p in re.split(r"(\d+)", base)]


def parse_reais(texto):
    """Lê '200', '200,50', 'R$ 1.200,50' ou '200.5'. Retorna float > 0 ou None."""
    s = re.sub(r"[Rr]\$|\s", "", texto or "")
    if not s:
        return None
    if "," in s:
        s = s.replace(".", "").replace(",", ".")
    elif re.fullmatch(r"\d{1,3}(\.\d{3})+", s):
        s = s.replace(".", "")
    try:
        valor = float(s)
    except ValueError:
        return None
    return valor if valor > 0 else None


def fmt_num(valor):
    return f"{valor:.2f}".replace(".", ",")


def fmt_reais(valor):
    return "R$ " + f"{valor:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


def custo_por_preco(preco, taxa):
    """Pontos necessários para um preço em reais (arredonda, mínimo 1)."""
    return max(1, int(preco / taxa + 0.5))


def resumo_dias(dias):
    dias = sorted(set(dias or []))
    if not dias or len(dias) == 7:
        return "Todos os dias"
    return ", ".join(DIAS_CURTOS[i] for i in dias)


UNIDADES = ("dias", "semanas", "meses")
_UNIDADE_SING = {"dias": "dia", "semanas": "semana", "meses": "mês"}


def parse_data_br(texto):
    """Lê 'dd/mm/aaaa' (ou 'dd/mm', no ano atual). Retorna date ou None."""
    texto = (texto or "").strip().replace("-", "/").replace(".", "/")
    for formato in ("%d/%m/%Y", "%d/%m/%y"):
        try:
            return datetime.strptime(texto, formato).date()
        except ValueError:
            pass
    try:
        parcial = datetime.strptime(texto, "%d/%m")
        return date(date.today().year, parcial.month, parcial.day)
    except ValueError:
        return None


def fmt_data_br(dia):
    return dia.strftime("%d/%m/%Y")


def adicionar_meses(dia, n):
    """Soma n meses mantendo o dia do mês (ou o último dia, se o mês for mais curto: 31/01 + 1 mês = 28/02)."""
    indice = dia.year * 12 + (dia.month - 1) + n
    ano, mes = divmod(indice, 12)
    ultimo = calendar.monthrange(ano, mes + 1)[1]
    return date(ano, mes + 1, min(dia.day, ultimo))


def intervalo_valido(iv, hoje=None):
    """Normaliza um intervalo {"cada": N, "unidade": dias|semanas|meses, "inicio": 'AAAA-MM-DD'} ou devolve None."""
    if not isinstance(iv, dict):
        return None
    try:
        cada = int(iv.get("cada"))
    except (TypeError, ValueError):
        return None
    if not 1 <= cada <= 999 or iv.get("unidade") not in UNIDADES:
        return None
    try:
        inicio = date.fromisoformat(str(iv.get("inicio")))
    except ValueError:
        inicio = hoje or date.today()
    return {"cada": cada, "unidade": iv["unidade"], "inicio": inicio.isoformat()}


_POR = {"dia": "por dia", "semana": "por semana", "mes": "por mês"}
_NO_PERIODO = {"dia": "no dia", "semana": "na semana", "mes": "no mês"}
PERIODOS_LIMITE = tuple(_POR)


def limite_valido(lim):
    """Normaliza um limite {"vezes": N, "por": dia|semana|mes} (tarefa que pode ser feita até N vezes por período,
    em qualquer dia, inclusive mais de uma vez no mesmo dia) ou devolve None."""
    if not isinstance(lim, dict):
        return None
    try:
        vezes = int(lim.get("vezes"))
    except (TypeError, ValueError):
        return None
    if not 1 <= vezes <= 99 or lim.get("por") not in PERIODOS_LIMITE:
        return None
    return {"vezes": vezes, "por": lim["por"]}


def resumo_limite(lim):
    return f"Até {lim['vezes']}x {_POR[lim['por']]}"


def conta_na_sequencia(t):
    """Só as recorrentes de dias da semana (ou todos os dias) entram na sequência diária."""
    return t["tipo"] == "diaria" and not t.get("intervalo") and not limite_valido(t.get("limite"))


def texto_progresso(t, hoje=None):
    """'2 de 5 na semana · 1 hoje' para tarefas com limite; None para as demais."""
    lim = limite_valido(t.get("limite")) if t.get("tipo") == "diaria" else None
    if not lim:
        return None
    n, h = t.get("contagem", 0), t.get("feitas_hoje", 0)
    texto = f"{n} de {lim['vezes']} {_NO_PERIODO[lim['por']]}"
    if h and lim["por"] != "dia":
        texto += f" · {h} hoje"
    if n >= lim["vezes"]:
        texto = "Limite atingido: " + texto
    return texto


def somar_intervalo(dia, iv):
    if iv["unidade"] == "meses":
        return adicionar_meses(dia, iv["cada"])
    return dia + timedelta(days=iv["cada"] * (7 if iv["unidade"] == "semanas" else 1))


def resumo_intervalo(iv):
    n, unidade = iv["cada"], iv["unidade"]
    if n == 1:
        return "A cada " + _UNIDADE_SING[unidade]
    return f"A cada {n} {unidade}"


def resumo_recorrencia(t):
    """Texto da repetição de uma recorrente: 'A cada 3 meses' ou os dias da semana."""
    lim = limite_valido(t.get("limite")) if t.get("tipo") == "diaria" else None
    if lim:
        return resumo_limite(lim)
    iv = intervalo_valido(t.get("intervalo")) if t.get("tipo") == "diaria" else None
    return resumo_intervalo(iv) if iv else resumo_dias(t.get("dias"))


def data_proxima(t):
    """Para tarefas por intervalo: a data em que ela vence (ou venceu). É a 'primeira vez' escolhida, e depois
    a última conclusão + o intervalo (se atrasar, conta a partir de quando foi feita de fato). None se não for por intervalo."""
    iv = intervalo_valido(t.get("intervalo")) if t.get("tipo") == "diaria" else None
    if not iv:
        return None
    ultima = t.get("ultima_conclusao")
    if ultima:
        try:
            return somar_intervalo(date.fromisoformat(ultima), iv)
        except ValueError:
            pass
    return date.fromisoformat(iv["inicio"])


def texto_proxima(t, hoje=None):
    """('Vence hoje' | 'Atrasada há 2 dias' | 'Próxima: 21/10 (em 3 dias)', atrasada?). None se não for por intervalo."""
    prox = data_proxima(t)
    if prox is None:
        return None
    hoje = hoje or date.today()
    falta = (prox - hoje).days
    if t.get("concluida") and falta > 0:
        return f"Próxima: {prox:%d/%m/%Y}", False
    if falta == 0:
        return "Vence hoje", False
    if falta < 0:
        return f"Atrasada há {-falta} dia{'s' if falta != -1 else ''}", True
    return f"Próxima: {prox:%d/%m/%Y} (em {falta} dia{'s' if falta != 1 else ''})", False


def pasta_app():
    """Pasta do .exe (quando empacotado) ou do script. Os dados ficam aqui = portable."""
    if getattr(sys, "frozen", False):
        return os.path.dirname(sys.executable)
    return os.path.dirname(os.path.abspath(__file__))


def _mesclar(padrao, atual):
    """Completa 'atual' com chaves que existem no padrão (útil quando o app ganhar campos novos)."""
    for chave, valor in padrao.items():
        if chave not in atual:
            atual[chave] = copy.deepcopy(valor)
        elif isinstance(valor, dict) and isinstance(atual[chave], dict):
            _mesclar(valor, atual[chave])
    return atual


def inicio_da_semana(d, dia):
    return dia - timedelta(days=(dia.weekday() - d["config"]["inicio_semana"]) % 7)


def periodo_da_tarefa(d, t, hoje=None):
    """Chave do período atual da tarefa: o dia (recorrente), o início da semana (semanal) ou 'unico'.
    O prefixo evita confundir os tipos (a segunda-feira de uma recorrente != a semana de uma semanal)."""
    hoje = hoje or date.today()
    if t["tipo"] == "diaria":
        lim = limite_valido(t.get("limite"))
        if lim:  # tarefa com limite: o período é o dia, a semana ou o mês, conforme escolhido
            if lim["por"] == "dia":
                return "l:d:" + hoje.isoformat()
            if lim["por"] == "semana":
                return "l:s:" + inicio_da_semana(d, hoje).isoformat()
            return f"l:m:{hoje:%Y-%m}"
        return "d:" + hoje.isoformat()
    if t["tipo"] == "semanal":
        return "s:" + inicio_da_semana(d, hoje).isoformat()
    return "unico"


# ---------- cálculo do estado a partir dos eventos ----------
def _analisar(d, ordenados=False):
    """Separa os eventos em: efetivos (valem), cancelados (desfeitos) e duplicados (mesma coisa feita em dois
    aparelhos: só o primeiro vale). Resultado depende só do conjunto de eventos, nunca da ordem de chegada."""
    # ordenados=True: quem chama já deixou d["eventos"] em ordem (ts, id); evita ordenar de novo.
    eventos = d["eventos"] if ordenados else sorted(d["eventos"], key=lambda e: (instante(e["ts"]), e["id"]))
    cancelados = {e["ref"] for e in eventos if e["tipo"] == "desfazer"}
    vistos, efetivos, duplicados = set(), [], set()
    limites = {}
    for t in d["tarefas"]:
        lim = limite_valido(t.get("limite")) if t["tipo"] == "diaria" else None
        if lim:
            limites[t["id"]] = lim["vezes"]
    feitas = {}  # (tarefa, período) -> quantas conclusões com limite já valeram
    adicionar = efetivos.append
    for e in eventos:
        tipo = e["tipo"]
        if tipo == "desfazer" or e["id"] in cancelados:
            continue
        chave = None
        if tipo == "concluir":
            if e.get("multi"):
                # tarefa com limite: cada conclusão vale, até o limite do período (as que passarem não contam)
                limite = limites.get(e["tarefa"], e.get("limite"))
                k = (e["tarefa"], e["periodo"])
                if limite and feitas.get(k, 0) >= limite:
                    duplicados.add(e["id"])
                    continue
                feitas[k] = feitas.get(k, 0) + 1
            else:
                chave = ("c", e["tarefa"], e["periodo"])
        elif tipo == "bonus":
            chave = ("b", e["dia"])
        elif tipo == "resgate":
            if e.get("unica"):  # recompensa única: só um resgate vale
                chave = ("r", e["recompensa"])
        elif tipo == "quebra":
            chave = ("q", e["dia"])
        if chave is not None:
            if chave in vistos:
                duplicados.add(e["id"])
                continue
            vistos.add(chave)
        adicionar(e)
    return efetivos, duplicados, cancelados


# Análise da última reconstrução, para o histórico não repetir o mesmo cálculo: id(d) -> (selo, duplicados).
_ULTIMA_ANALISE = {}


def _selo_eventos(d):
    ev = d["eventos"]
    return (len(ev), ev[-1]["id"] if ev else None)


def duplicados_atuais(d):
    """Ids de eventos duplicados/ignorados. Reaproveita o que `reconstruir` acabou de calcular, se os eventos
    não mudaram desde então; senão analisa de novo."""
    guardado = _ULTIMA_ANALISE.get(id(d))
    if guardado and guardado[0] == _selo_eventos(d) and guardado[2] is d:
        return guardado[1]
    return _analisar(d)[1]


def reconstruir(d):
    """Recalcula tudo o que é derivado dos eventos e registra execuções lentas.
    Uma única passada pelos eventos efetivos (a lista já é ordenada uma só vez aqui)."""
    inicio = time.perf_counter()
    hoje = date.today()
    hoje_iso = hoje.isoformat()
    cfg = d["config"]
    d["eventos"].sort(key=lambda e: (instante(e["ts"]), e["id"]))
    efetivos, duplicados, _ = _analisar(d, ordenados=True)
    _ULTIMA_ANALISE.clear()  # guarda só a análise do conjunto de dados atual
    _ULTIMA_ANALISE[id(d)] = (_selo_eventos(d), duplicados, d)

    base = d["estatisticas_base"]
    est = d["estatisticas"]
    est["iniciada"] = True
    total_ganho, total_gasto = base["total_ganho"], base["total_gasto"]
    n_tarefas, n_resgates = base["tarefas"], base["resgates"]
    dias = {k: dict(v) for k, v in base["dias"].items()}

    pontos = 0
    por_tarefa = {}
    multi = {}
    ultima_conclusao = {}  # dia da última conclusão de cada tarefa (base das tarefas por intervalo)
    resgates = {}
    bonus = []
    ultima_quebra = ""
    for e in efetivos:
        tipo = e["tipo"]
        pontos += e["pontos"]
        if tipo == "concluir":
            chave = (e["tarefa"], e["periodo"])
            dia = e["ts"][:10]
            if e.get("multi"):
                multi.setdefault(chave, []).append(e)
            else:
                por_tarefa[chave] = e
            ultima_conclusao[e["tarefa"]] = dia  # eventos em ordem de data: o último é o mais recente
            total_ganho += e["pontos"]
            n_tarefas += 1
            b = dias.get(dia)
            if b is None:
                b = dias[dia] = {"ganhos": 0, "tarefas": 0}
            b["ganhos"] += e["pontos"]
            b["tarefas"] += 1
        elif tipo == "bonus":
            bonus.append(e)
            total_ganho += e["pontos"]
            b = dias.get(e["dia"])
            if b is None:
                b = dias[e["dia"]] = {"ganhos": 0, "tarefas": 0}
            b["ganhos"] += e["pontos"]
        elif tipo == "resgate":
            resgates.setdefault(e["recompensa"], []).append(e)
            total_gasto += e["custo_pago"]
            n_resgates += 1
        elif tipo == "quebra":
            if e["dia"] > ultima_quebra:
                ultima_quebra = e["dia"]
    d["pontos"] = pontos

    for t in d["tarefas"]:
        periodo = periodo_da_tarefa(d, t, hoje)
        lim = limite_valido(t.get("limite")) if t["tipo"] == "diaria" else None
        if lim:  # várias conclusões no período: 'concluída' = limite atingido; o evento é o último (o que o ↶ desfaz)
            evs = multi.get((t["id"], periodo), [])
            ev = evs[-1] if evs else None
            t["contagem"] = len(evs)
            t["feitas_hoje"] = sum(1 for x in evs if x["ts"][:10] == hoje_iso)
            t["concluida"] = len(evs) >= lim["vezes"]
        else:
            ev = por_tarefa.get((t["id"], periodo))
            t["contagem"], t["feitas_hoje"] = 0, 0
            t["concluida"] = ev is not None
        t["ultima_conclusao"] = ultima_conclusao.get(t["id"])
        t["evento_conclusao"] = ev["id"] if ev else None
        t["concluida_em"] = ev["ts"][:10] if ev else None
        t["pontos_ganhos"] = ev["pontos"] if ev else 0
        if not t["concluida"]:
            t["arquivada"] = False

    for r in d["recompensas"]:
        lista = resgates.get(r["id"], [])
        r["resgates"] = len(lista)
        r["ultimo_resgate"] = lista[-1]["ts"] if lista else None
        r["custo_pago"] = lista[-1]["custo_pago"] if lista else 0
        r["evento_resgate"] = lista[-1]["id"] if lista else None
        r["finalizada"] = any(e.get("unica") for e in lista)  # única no momento do resgate
        if r.get("preco_reais"):
            r["custo"] = custo_por_preco(r["preco_reais"], cfg["taxa_ponto"])
    if cfg["meta_recompensa"] not in [r["id"] for r in d["recompensas"] if not r["finalizada"]]:
        cfg["meta_recompensa"] = None

    s = d["sequencia"]
    base_melhor = d.get("sequencia_base_melhor", 0)
    if bonus:
        ultimo = max(bonus, key=lambda e: (e["dia"], instante(e["ts"])))
        s["ultimo_dia"], s["atual"] = ultimo["dia"], ultimo["dias"]
        if ultima_quebra > ultimo["dia"]:  # um dia passou sem fechar as recorrentes depois do último bônus
            s["atual"] = 0
        s["melhor"] = max(base_melhor, max(e["dias"] for e in bonus))
    else:
        s["ultimo_dia"], s["atual"], s["melhor"] = None, 0, base_melhor
    b_hoje = next((e for e in bonus if e["dia"] == hoje_iso), None)
    s["bonus_hoje"] = {"dia": b_hoje["dia"], "pontos": b_hoje["pontos"], "evento": b_hoje["id"]} if b_hoje else None

    est["total_ganho"] = max(0, total_ganho)
    est["total_gasto"] = max(0, total_gasto)
    est["tarefas"] = max(0, n_tarefas)
    est["resgates"] = max(0, n_resgates)
    for b in dias.values():
        if b["ganhos"] < 0:
            b["ganhos"] = 0
        if b["tarefas"] < 0:
            b["tarefas"] = 0
    est["dias"] = dias
    duracao = time.perf_counter() - inicio
    if duracao >= 0.15:
        logging.info(
            "Desempenho: reconstruir dados (%d eventos, %d tarefas, %d recompensas) levou %.0f ms",
            len(d["eventos"]), len(d["tarefas"]), len(d["recompensas"]), duracao * 1000,
        )


class Dados:
    def __init__(self, caminho=None):
        self.alteracoes = 0  # sobe a cada salvamento (o celular usa para sincronizar logo depois de uma ação)
        self.caminho = caminho or os.path.join(pasta_app(), "dados.json")
        self.pasta = os.path.dirname(self.caminho)
        self.aviso_recuperacao = ""  # texto para mostrar ao usuário quando o arquivo de dados estava ilegível
        self.d, migrou = self._carregar()
        if migrou:
            self.salvar()

    # ---------- persistência ----------
    def _carregar(self):
        d, versao = None, VERSAO_DADOS
        if os.path.exists(self.caminho):
            try:
                with open(self.caminho, "r", encoding="utf-8") as f:
                    bruto = json.load(f)
                versao = bruto.get("versao_dados", 1)
                d = _mesclar(PADRAO, bruto)
            except (json.JSONDecodeError, OSError):
                destino = self.caminho + ".corrompido"
                if os.path.exists(destino):  # não sobrescreve um arquivo ilegível anterior
                    destino = f"{self.caminho}.corrompido-{datetime.now():%Y%m%d-%H%M%S}"
                try:
                    os.replace(self.caminho, destino)
                except OSError:
                    destino = self.caminho
                self.aviso_recuperacao = (
                    "Não consegui ler o arquivo de dados deste aparelho. O app começou com dados vazios. "
                    "Se o PC estiver pareado, a próxima sincronização traz tudo de volta. "
                    f"Não apague o arquivo {os.path.basename(destino)}: ele pode permitir recuperação manual."
                )
                logging.error("dados.json ilegível; guardado em %s", destino)
        if d is None:
            d, versao = copy.deepcopy(PADRAO), VERSAO_DADOS
        if not d.get("dispositivo_id"):
            d["dispositivo_id"] = uuid.uuid4().hex
        self._normalizar(d)
        migrou = False
        if versao < VERSAO_DADOS:
            self._backup_antes_de_migrar()
            self._migrar_v2(d)
            migrou = True
        d["versao_dados"] = VERSAO_DADOS
        reconstruir(d)
        return d, migrou

    def _backup_antes_de_migrar(self):
        """Guarda uma cópia do arquivo antigo antes de converter para o modelo novo."""
        destino = os.path.join(self.pasta, "dados.antes-da-v5.json")
        if os.path.exists(self.caminho) and not os.path.exists(destino):
            try:
                shutil.copyfile(self.caminho, destino)
            except OSError:
                pass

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
            r.setdefault("resgates", 0)
            r.setdefault("ultimo_resgate", None)
            r.setdefault("finalizada", False)
            r.setdefault("custo_pago", 0)
            r.setdefault("posicao", 1000.0 * i)  # posição na ordem personalizada (ordem atual da lista)
            r.setdefault("modificado_em", MUITO_ANTIGO)
            r.setdefault("modificado_por", dispositivo)
        if not d["estatisticas"].get("iniciada") and not d["eventos"]:
            Dados._backfill_estatisticas(d)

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

    def salvar(self):
        self.alteracoes += 1
        tmp = self.caminho + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            # Compacto (sem indentação) e com json.dumps + write: json.dump direto no arquivo usa o codificador em
            # Python puro (~5x mais lento que o codificador em C que o dumps usa). A leitura é a mesma de antes.
            f.write(json.dumps(self.d, ensure_ascii=False, separators=(",", ":")))
            f.flush()
            os.fsync(f.fileno())  # sem isto, a bateria acabando na hora de salvar pode deixar o arquivo vazio
        os.replace(tmp, self.caminho)

    def copia_antes_de_mesclar(self, manter=3):
        """Cópia do dados.json atual antes de aplicar uma sincronização (uma por dia; guarda as últimas 'manter')."""
        if not os.path.exists(self.caminho):
            return None
        destino = os.path.join(self.pasta, f"dados.antes-da-sinc-{date.today().isoformat()}.json")
        try:
            if not os.path.exists(destino):  # a primeira do dia é a mais antiga e a mais útil
                shutil.copyfile(self.caminho, destino)
            antigas = sorted(n for n in os.listdir(self.pasta) if re.fullmatch(r"dados\.antes-da-sinc-\d{4}-\d{2}-\d{2}\.json", n))
            for nome in antigas[:-manter]:
                os.remove(os.path.join(self.pasta, nome))
            return destino
        except OSError:
            logging.warning("Não consegui guardar a cópia antes de mesclar", exc_info=True)
            return None

    # ---------- utilidades ----------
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
        item["modificado_em"] = agora()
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
        """Histórico (mais recente primeiro): linhas antigas + eventos. Duplicados aparecem com 0 ponto."""
        duplicados = duplicados_atuais(self.d)  # reaproveita a análise da última reconstrução
        itens = [
            {"data": h["data"], "tipo": h["tipo"], "descricao": h["descricao"], "pontos": h["pontos"]}
            for h in self.d["historico"]
        ]
        for e in self.d["eventos"]:
            if e.get("oculto") or (e["pontos"] == 0 and e["tipo"] in ("bonus", "desfazer")):
                continue
            dup = e["id"] in duplicados
            itens.append({
                "data": e["ts"], "tipo": e["tipo"], "pontos": 0 if dup else e["pontos"],
                "descricao": e["descricao"] + (" (duplicada, ignorada)" if dup else ""),
            })
        itens.sort(key=lambda h: instante(h["data"]), reverse=True)
        return itens

    # ---------- imagens ----------
    def caminho_imagem(self, rel):
        return os.path.join(self.pasta, rel)

    def importar_imagem(self, origem, max_lado=512):
        """Copia a imagem (reduzida) para a pasta 'imagens' ao lado dos dados. Retorna o caminho relativo.
        Levanta exceção se o arquivo não for uma imagem válida."""
        if Image is None:  # sem biblioteca de imagens: copia o arquivo como está
            ext = os.path.splitext(origem)[1].lower() or ".jpg"
            os.makedirs(os.path.join(self.pasta, PASTA_IMAGENS), exist_ok=True)
            rel = f"{PASTA_IMAGENS}/{uuid.uuid4().hex[:10]}{ext}"
            shutil.copyfile(origem, self.caminho_imagem(rel))
            return rel
        with Image.open(origem) as im:
            im = ImageOps.exif_transpose(im)
            tem_alpha = im.mode in ("RGBA", "LA") or (im.mode == "P" and "transparency" in im.info)
            im = im.convert("RGBA" if tem_alpha else "RGB")
            im.thumbnail((max_lado, max_lado))
            os.makedirs(os.path.join(self.pasta, PASTA_IMAGENS), exist_ok=True)
            rel = f"{PASTA_IMAGENS}/{uuid.uuid4().hex[:10]}{'.png' if tem_alpha else '.jpg'}"
            if tem_alpha:
                im.save(self.caminho_imagem(rel))
            else:
                im.save(self.caminho_imagem(rel), quality=90)
        return rel

    def _abrir_origem(self, origem, max_lado):
        im = Image.open(origem)
        im = ImageOps.exif_transpose(im)
        tem_alpha = im.mode in ("RGBA", "LA") or (im.mode == "P" and "transparency" in im.info)
        im = im.convert("RGBA" if tem_alpha else "RGB")
        im.thumbnail((max_lado, max_lado))
        return im

    def _salvar_imagem(self, im):
        """Salva a imagem na pasta 'imagens' (PNG se tiver transparência, senão JPG). Retorna o caminho relativo."""
        os.makedirs(os.path.join(self.pasta, PASTA_IMAGENS), exist_ok=True)
        tem_alpha = im.mode == "RGBA"
        rel = f"{PASTA_IMAGENS}/{uuid.uuid4().hex[:10]}{'.png' if tem_alpha else '.jpg'}"
        if tem_alpha:
            im.save(self.caminho_imagem(rel))
        else:
            im.save(self.caminho_imagem(rel), quality=90)
        return rel

    @staticmethod
    def _recortar(im, caixa):
        """Recorta a imagem pela caixa (frações) e reduz ao tamanho de foto, sem ampliar."""
        larg, alt = im.size
        e, t, d, b = caixa
        # garante a proporção 3:4 (mantém o centro e a largura da caixa) e que ela cabe dentro da imagem
        w = (d - e) * larg
        h = w / FOTO_PROPORCAO
        if h > alt:
            h = alt
            w = h * FOTO_PROPORCAO
        x0 = min(max((e + d) / 2 * larg - w / 2, 0), larg - w)
        y0 = min(max((t + b) / 2 * alt - h / 2, 0), alt - h)
        foto = im.crop((round(x0), round(y0), round(x0 + w), round(y0 + h)))
        if foto.width > FOTO_MAX[0] or foto.height > FOTO_MAX[1]:
            foto.thumbnail(FOTO_MAX, Image.Resampling.LANCZOS)
        return foto

    def importar_foto(self, origem, caixa=None):
        """Foto de recompensa: guarda o original (para poder reajustar depois) e a versão recortada em 3:4.
        'caixa' = (esq, topo, dir, base) em frações do original; sem ela, recorta o centro.
        Retorna (foto, original, caixa). Levanta exceção se o arquivo não for uma imagem válida."""
        if Image is None:
            rel = self.importar_imagem(origem)
            return rel, None, None
        with self._abrir_origem(origem, LADO_ORIGINAL) as im:
            if not caixa_valida(caixa):
                caixa = caixa_maxima(*im.size)
            foto = self._salvar_imagem(self._recortar(im, caixa))
            original = self._salvar_imagem(im)
        return foto, original, tuple(round(float(x), 5) for x in caixa)

    def fonte_do_recorte(self, rel_imagem, rel_original, recorte):
        """O que abrir para (re)ajustar: (caminho_relativo, caixa_inicial). Usa o original guardado, se existir;
        senão a própria foto (de versões antigas, ainda sem recorte, ou vinda de outro aparelho)."""
        if rel_original and os.path.exists(self.caminho_imagem(rel_original)):
            return rel_original, (recorte if caixa_valida(recorte) else None)
        return rel_imagem, None

    def reajustar_foto(self, id_, caixa):
        """Refaz o recorte da recompensa a partir do original (ou da foto atual, se não houver original)."""
        r = self._achar("recompensas", id_)
        if not r or not r.get("imagem") or Image is None:
            return False
        fonte, _ = self.fonte_do_recorte(r["imagem"], r.get("imagem_original"), r.get("recorte"))
        with self._abrir_origem(self.caminho_imagem(fonte), LADO_ORIGINAL) as im:
            if not caixa_valida(caixa):
                caixa = caixa_maxima(*im.size)
            nova = self._salvar_imagem(self._recortar(im, caixa))
        if r["imagem"] != fonte:
            self._apagar_imagem(r["imagem"])  # a foto recortada antiga; o original continua guardado
        r["imagem"], r["imagem_original"] = nova, fonte
        r["recorte"] = [round(float(x), 5) for x in caixa]
        self._tocar(r)
        self.salvar()
        return True

    def _apagar_imagem(self, rel):
        if rel:
            try:
                os.remove(self.caminho_imagem(rel))
            except OSError:
                pass

    # ---------- resets automáticos ----------
    def verificar_resets(self):
        """Detecta virada de dia/semana (as marcas de concluída são recalculadas dos eventos).
        Retorna True se algo mudou."""
        hoje = date.today()
        r = self.d["ultimo_reset"]
        mudou = False
        # Resgata automaticamente pendências de dias anteriores, inclusive após o app ficar fechado.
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

    # ---------- tarefas ----------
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
        if tarefa["tipo"] == "diaria" and limite_valido(tarefa.get("limite")):
            return True  # com limite: pode ser feita em qualquer dia
        prox = data_proxima(tarefa)
        if prox is not None:  # por intervalo: aparece quando vence (e fica, atrasada, até ser feita) ou se foi feita hoje
            return bool(tarefa.get("concluida")) or date.today() >= prox
        return self._visivel_em(tarefa, date.today().weekday())

    def adicionar_tarefa(self, nome, tipo, dificuldade, dias=None, intervalo=None, limite=None):
        limite = limite_valido(limite) if tipo == "diaria" else None
        intervalo = intervalo_valido(intervalo) if (tipo == "diaria" and not limite) else None
        t = {
            "id": uuid.uuid4().hex[:8],
            "nome": nome,
            "tipo": tipo,
            "dificuldade": dificuldade,
            "dias": sorted(set(dias)) if (tipo == "diaria" and dias and not intervalo and not limite) else [],
            "intervalo": intervalo,
            "limite": limite,
            "criada_em": agora(),
            "concluida": False,
            "concluida_em": None,
            "arquivada": False,
            "pontos_ganhos": 0,
        }
        self._tocar(t)
        self.d["tarefas"].append(t)
        reconstruir(self.d)
        self.salvar()

    def editar_tarefa(self, id_, nome, tipo, dificuldade, dias=None, intervalo=None, limite=None):
        t = self._achar("tarefas", id_)
        nome = nome.strip()
        if not t or not nome:
            return
        t["nome"] = nome
        t["tipo"] = tipo
        t["dificuldade"] = dificuldade
        limite = limite_valido(limite) if tipo == "diaria" else None
        intervalo = intervalo_valido(intervalo) if (tipo == "diaria" and not limite) else None
        t["limite"] = limite
        t["intervalo"] = intervalo
        t["dias"] = sorted(set(dias)) if (tipo == "diaria" and dias and not intervalo and not limite) else []
        self._tocar(t)
        reconstruir(self.d)  # mudou de tipo: o período muda e ela volta como tarefa em aberto
        self.salvar()

    def renomear_tarefa(self, id_, nome):
        t = self._achar("tarefas", id_)
        nome = nome.strip()
        if t and nome:
            t["nome"] = nome
            self._tocar(t)
            self.salvar()

    def remover_tarefa(self, id_):
        self._remover("tarefas", id_)
        self.salvar()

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

    # ---------- sequência (bônus por dias seguidos) ----------
    def _diarias_do_dia(self, dia):
        return [
            t for t in self.d["tarefas"]
            if conta_na_sequencia(t) and self._visivel_em(t, dia.weekday())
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
        if t["tipo"] == "diaria" and limite_valido(t.get("limite")):
            return self.desfazer_ultima(id_) if t["concluida"] else self.registrar_tarefa(id_)
        if t.get("resgate_pendente"):
            t["resgate_pendente"] = False
            t.pop("resgate_pendente_em", None)
            self._tocar(t)
            self.salvar()
            return True, "Conclusão desmarcada."
        if not t["concluida"]:
            t["resgate_pendente"] = True
            t["resgate_pendente_em"] = date.today().isoformat()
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

    def resgatar_tarefa(self, id_):
        """Credita uma tarefa pendente uma única vez e verifica a sequência das recorrentes."""
        t = self._achar("tarefas", id_)
        if not t:
            return False, "Tarefa não encontrada."
        if not t.get("resgate_pendente"):
            return False, "Esta tarefa não está aguardando resgate."
        # A verificação do estado e o evento são gravados juntos; repetir a ação não duplica pontos.
        pts = self.pontos_da_tarefa(t)
        self._evento("concluir", f"Concluiu: {t['nome']}", pts, tarefa=t["id"],
                     periodo=periodo_da_tarefa(self.d, t), resgate_manual=True)
        t["resgate_pendente"] = False
        t.pop("resgate_pendente_em", None)
        self._tocar(t)
        reconstruir(self.d)
        aviso = ""
        if conta_na_sequencia(t):
            res = self._verificar_sequencia()
            if res:
                dias, bonus = res
                aviso = f" Sequência de {dias} dia{'s' if dias != 1 else ''}!"
                if bonus:
                    aviso += f" Bônus: +{bonus}."
        self.salvar()
        return True, f"+{pts} pontos resgatados.{aviso}"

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
            e = self._evento("concluir", f"Concluiu: {t['nome']} (resgate automático)", self.pontos_da_tarefa(t),
                             tarefa=t["id"], periodo=periodo_da_tarefa(self.d, t, date.fromisoformat(dia)),
                             resgate_automatico=True)
            e["ts"] = fim_do_dia(date.fromisoformat(dia))
            t["resgate_pendente"] = False
            t.pop("resgate_pendente_em", None)
            self._tocar(t)
        reconstruir(self.d)
        if salvar:
            self.salvar()
        return True

    def registrar_tarefa(self, id_):
        """Tarefa com limite: registra mais uma vez (vale os pontos da tarefa) até o limite do período."""
        t = self._achar("tarefas", id_)
        if not t:
            return False, "Tarefa não encontrada."
        lim = limite_valido(t.get("limite")) if t["tipo"] == "diaria" else None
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

    # ---------- recompensas ----------
    def adicionar_recompensa(self, nome, custo, imagem=None, preco_reais=None, repetivel=False,
                             imagem_original=None, recorte=None):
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
        }
        self._tocar(r)
        self.d["recompensas"].append(r)
        reconstruir(self.d)
        self.salvar()

    def editar_recompensa(self, id_, nome, custo, preco_reais, repetivel):
        r = self._achar("recompensas", id_)
        nome = nome.strip()
        if not r or not nome or not custo:
            return
        r["nome"] = nome
        r["preco_reais"] = preco_reais or None
        r["custo"] = custo_por_preco(preco_reais, self.taxa) if preco_reais else int(custo)
        r["repetivel"] = bool(repetivel)
        self._tocar(r)
        reconstruir(self.d)
        self.salvar()

    def renomear_recompensa(self, id_, nome):
        r = self._achar("recompensas", id_)
        nome = nome.strip()
        if r and nome:
            r["nome"] = nome
            self._tocar(r)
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
        r = self._achar("recompensas", id_)
        if r:
            self._apagar_imagem(r.get("imagem"))
            self._apagar_imagem(r.get("imagem_original"))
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
        """Recompensas ativas na ordem escolhida em 'Ordenar por'."""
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
        self._evento("resgate", f"Resgatou: {r['nome']}", -r["custo"], recompensa=id_, custo_pago=r["custo"],
                     unica=not r["repetivel"])
        reconstruir(self.d)
        if r["finalizada"] and self.d["config"]["meta_recompensa"] == id_:
            self.d["config"]["meta_recompensa"] = None
            self._tocar_config("meta_recompensa")
        self.salvar()
        return True, ""

    def desfazer_resgate(self, id_):
        """Devolve os pontos e traz de volta uma recompensa única resgatada. Retorna (ok, mensagem)."""
        r = self._achar("recompensas", id_)
        if not r or not r["finalizada"]:
            return False, "Recompensa não encontrada entre as resgatadas."
        self._evento("desfazer", f"Desfez resgate: {r['nome']}", r["custo_pago"], ref=r["evento_resgate"])
        reconstruir(self.d)
        self.salvar()
        return True, ""

    # ---------- meta em destaque ----------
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

    # ---------- configurações ----------
    def recalcular_custos(self):
        """Recompensas cadastradas por preço em R$ acompanham a taxa do ponto."""
        reconstruir(self.d)

    def salvar_config(self, pontos, inicio_semana, sequencia=None, taxa=None):
        cfg = self.d["config"]
        cfg["pontos"] = pontos
        cfg["inicio_semana"] = inicio_semana
        self._tocar_config("pontos", "inicio_semana")
        if sequencia is not None:
            cfg["sequencia"] = sequencia
            self._tocar_config("sequencia")
        if taxa:
            cfg["taxa_ponto"] = float(taxa)
            self._tocar_config("taxa_ponto")
        reconstruir(self.d)
        self.salvar()

    # ---------- aparência (só deste aparelho) ----------
    def definir_tema(self, **campos):
        self.d["config"]["tema"].update(campos)
        self.salvar()

    def definir_banner(self, origem):
        rel = self.importar_imagem(origem, max_lado=1920)
        self._apagar_imagem(self.d["config"]["tema"].get("banner"))
        self.definir_tema(banner=rel)

    def remover_banner(self):
        self._apagar_imagem(self.d["config"]["tema"].get("banner"))
        self.definir_tema(banner=None)

    def mover_aba(self, nome, delta):
        ordem = self.d["config"]["ordem_abas"]
        i = ordem.index(nome)
        j = i + delta
        if 0 <= j < len(ordem):
            ordem[i], ordem[j] = ordem[j], ordem[i]
            self.salvar()

    def alternar_aba_oculta(self, nome):
        """Oculta/reexibe uma aba. 'Configurações' não pode ser ocultada."""
        if nome not in ABAS or nome == "Configurações":
            return
        ocultas = self.d["config"]["abas_ocultas"]
        if nome in ocultas:
            ocultas.remove(nome)
        else:
            ocultas.append(nome)
        self.salvar()

    # ---------- estatísticas ----------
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
