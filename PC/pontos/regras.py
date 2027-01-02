"""Lista de tarefas - regras puras (sem interface e sem arquivos de dados).

ARQUIVO COMPARTILHADO entre o programa do PC e o app do celular: as duas pastas precisam ter a MESMA cópia
(o teste test_nucleo.py confere pelo NUCLEO.sha256; depois de mudar, rode atualizar_nucleo.py e copie
os arquivos listados nele para o outro projeto).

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
import hashlib
import json
import logging
import time
import os
import re
import shutil
import sys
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
# a mesma ordem do celular: Tarefas, Saúde e depois o que fica em "Mais"
ABAS = ["Tarefas", "Saúde", "Recompensas", "Estatísticas", "Histórico", "Configurações"]
ABAS_ORDEM_ANTIGA = ["Tarefas", "Recompensas", "Estatísticas", "Histórico", "Saúde", "Configurações"]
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

ORDENS_TAREFAS = {
    "manual": "Minha ordem",
    "nome": "Nome",
    "pontos": "Pontos (maior primeiro)",
    "dificuldade": "Dificuldade (fácil primeiro)",
    "recentes": "Criação (recentes primeiro)",
}
_PESO_DIFICULDADE = {"facil": 0, "media": 1, "dificil": 2}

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
# Versão do "acordo" entre o PC e o celular (regras de pontuação e sincronização). Sobe quando uma mudança faz os dois
# lados precisarem estar atualizados para se comportar igual. 1 = versões antigas (que nem informam o campo).
#   2 = resgate de tarefas ("aguardando resgate" sincroniza) e horários com fuso.
PROTOCOLO = 2
MUITO_ANTIGO = "2000-01-01T00:00:00.000"  # marca de itens criados antes do modelo de sincronização
# Configurações que sincronizam entre aparelhos (o resto - tema, abas, visão - é de cada aparelho)
CONFIG_SINC = ("pontos", "inicio_semana", "sequencia", "taxa_ponto", "meta_recompensa", "agua_meta")
# preferências de cada aparelho: não sincronizam (e uma cópia restaurada não as sobrescreve)
CONFIG_LOCAL = ("tema", "ordem_abas", "abas_ocultas", "ordenacao_recompensas", "visao_recompensas",
                "ordenacao_tarefas")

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
        "ordenacao_tarefas": "nome",
        "sequencia": {"ativa": True, "bonus_por_dia": 5, "teto_dias": 7},
        "taxa_ponto": TAXA_PADRAO,
        "meta_recompensa": None,
        "agua_meta": 2000,
        "tema": {"modo": "dark", "cor": CORES["Azul"], "banner": None},
    },
    "config_mod": {},
    "tarefas": [],
    "recompensas": [],
    "removidos": {"tarefas": {}, "recompensas": {}, "modelos": {}, "treinos": {}},
    "treinos": [],  # ficha de academia (sincroniza)
    "modelos": [],  # modelos de rotina: conjuntos de tarefas para criar de uma vez (sincronizam)
    "lixeira": [],  # tarefas e recompensas removidas, recuperáveis por DIAS_LIXEIRA dias (só deste aparelho)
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


def texto_versao_remota(protocolo, app_versao, quem):
    """Aviso para mostrar quando o outro aparelho ('PC' ou 'celular') está numa versão diferente da deste.
    Devolve "" quando está tudo igual. 'protocolo' ausente (None) significa uma versão antiga."""
    protocolo = protocolo if isinstance(protocolo, int) and not isinstance(protocolo, bool) else 1
    versao = f" ({app_versao})" if app_versao else ""
    if protocolo == PROTOCOLO:
        return ""
    if protocolo < PROTOCOLO:
        return f"o {quem} está com uma versão antiga{versao}: atualize os dois para tudo funcionar igual"
    return f"o {quem} está com uma versão mais nova{versao}: atualize este aparelho"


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
    ("Tarefa 2" vem antes de "Tarefa 10"). Em cache: os mesmos nomes são ordenados a cada redesenho da lista.
    O resultado só deve ser usado para comparar (não alterar a lista devolvida)."""
    base = unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode().lower().strip()
    return [int(p) if p.isdigit() else p for p in re.split(r"(\d+)", base)]


def ordenar_tarefas(tarefas, ordem, pontos_de):
    """Lista nova na ordem escolhida (ORDENS_TAREFAS); o nome desempata. `pontos_de(t)` dá os pontos da tarefa."""
    nome = lambda t: chave_nome(t["nome"])
    if ordem == "pontos":
        chave = lambda t: (-pontos_de(t), nome(t))
    elif ordem == "dificuldade":
        chave = lambda t: (_PESO_DIFICULDADE.get(t.get("dificuldade"), 1), nome(t))
    elif ordem == "recentes":
        return sorted(sorted(tarefas, key=nome), key=lambda t: t.get("criada_em") or "", reverse=True)
    elif ordem == "manual":  # a ordem arrastada no celular (posição); tarefas sem posição vão para o fim
        chave = lambda t: (t.get("posicao") if isinstance(t.get("posicao"), (int, float)) else float("inf"), nome(t))
    else:
        chave = nome
    return sorted(tarefas, key=chave)


def nome_contem(nome, busca):
    """A busca (sem acentos nem maiúsculas) aparece no nome? Busca vazia = sempre."""
    simples = lambda s: unicodedata.normalize("NFKD", s or "").encode("ascii", "ignore").decode().lower()
    alvo = simples(busca).strip()
    return not alvo or alvo in simples(nome)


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


def _ler_data_br(texto):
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


def _barras_nos_numeros(texto):
    """'26112026' ou '26/112026' (barras fora do lugar) -> '26/11/2026'; '2612' -> '26/12'. Outro texto volta igual."""
    if not re.fullmatch(r"[0-9/]+", texto):
        return texto
    d = texto.replace("/", "")
    if len(d) in (6, 8):
        return f"{d[:2]}/{d[2:4]}/{d[4:]}"
    if len(d) == 4:
        return f"{d[:2]}/{d[2:]}"
    return texto


def parse_data_br(texto):
    """Lê 'dd/mm/aaaa' (ou 'dd/mm', no ano atual). Retorna date ou None.
    Também aceita só os números, como sai do teclado numérico do celular ('26122026', '261226', '2612'),
    e barras fora do lugar ('26/112026')."""
    texto = (texto or "").strip().replace("-", "/").replace(".", "/").replace(" ", "")
    return _ler_data_br(texto) or _ler_data_br(_barras_nos_numeros(texto))


def mascara_data_br(texto):
    """Refaz as barras a cada tecla no campo de data: '2612' -> '26/12', '26/112' -> '26/11/2', '26112026' -> '26/11/2026'.
    Serve também ao apagar ('26/11/' -> '26/11'). Datas digitadas à mão com barras curtas ('2/6/2026'), ou com
    traço, ponto ou espaço, ficam como estão (o parse_data_br entende)."""
    texto = texto or ""
    if not re.fullmatch(r"[0-9/]*", texto):
        return texto
    if any(len(parte) < 2 for parte in texto.split("/")[:-1]):
        return texto
    d = texto.replace("/", "")[:8]
    if len(d) > 4:
        return f"{d[:2]}/{d[2:4]}/{d[4:]}"
    if len(d) > 2:
        return f"{d[:2]}/{d[2:]}"
    return d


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


def limite_semanal(lim):
    """Limite de uma tarefa SEMANAL: 'até N vezes por semana' (N de 2 a 99; com 1 é uma semanal comum) ou None."""
    lim = limite_valido(lim)
    if not lim or lim["vezes"] < 2:
        return None
    return {"vezes": lim["vezes"], "por": "semana"}


def limite_da_tarefa(t):
    """O limite que vale para a tarefa: recorrentes (dia/semana/mês) e semanais (sempre por semana); senão None."""
    tipo = t.get("tipo")
    if tipo == "diaria":
        return limite_valido(t.get("limite"))
    if tipo == "semanal":
        return limite_semanal(t.get("limite"))
    return None


def resumo_limite(lim):
    return f"Até {lim['vezes']}x {_POR[lim['por']]}"


def conta_na_sequencia(t):
    """Só as recorrentes de dias da semana (ou todos os dias) entram na sequência diária."""
    return (t["tipo"] == "diaria" and not t.get("intervalo") and not limite_valido(t.get("limite"))
            and not t.get("evitar") and not t.get("gatilho"))


def pausada_em(t, dia=None):
    """A tarefa está pausada nesse dia? ("pausada_ate" = último dia da pausa; no dia seguinte ela volta sozinha.)"""
    ate = t.get("pausada_ate")
    return bool(ate) and (dia or date.today()).isoformat() <= str(ate)


MAX_QUANTIDADE = 1_000_000


def numero_valido(texto):
    """'1,5' / '500' / 2 -> float > 0 (até MAX_QUANTIDADE) ou None."""
    try:
        v = float(str(texto).strip().replace(",", "."))
    except (TypeError, ValueError):
        return None
    return v if 0 < v <= MAX_QUANTIDADE and v == v else None


def quantidade_valida(q):
    """{"meta": 2000, "unidade": "ml"} (tarefa com quantidade: conclui ao somar a meta) ou None."""
    if not isinstance(q, dict):
        return None
    meta = numero_valido(q.get("meta"))
    if meta is None:
        return None
    unidade = " ".join(str(q.get("unidade") or "").split())[:12]
    return {"meta": meta, "unidade": unidade}


def fmt_quantidade(v):
    """1500.0 -> '1500'; 1.25 -> '1,25'."""
    v = round(float(v), 2)
    return str(int(v)) if v.is_integer() else f"{v:g}".replace(".", ",")


def texto_quantidade(t):
    """'1500/2000 ml' (o que já foi feito no período e a meta) ou None."""
    q = quantidade_valida(t.get("quantidade"))
    if not q:
        return None
    unidade = f" {q['unidade']}" if q["unidade"] else ""
    return f"{fmt_quantidade(t.get('progresso') or 0)}/{fmt_quantidade(q['meta'])}{unidade}"


# Bônus por sequência de uma tarefa recorrente: (dias seguidos, % a mais nos pontos), do maior para o menor
BONUS_SEQUENCIA_TAREFA = ((100, 30), (30, 20), (7, 10))


def bonus_da_sequencia_da_tarefa(dias):
    """Quantos % a mais uma recorrente rende com `dias` seguidos (0 abaixo de 7)."""
    return next((pct for minimo, pct in BONUS_SEQUENCIA_TAREFA if dias >= minimo), 0)


LINK = re.compile(r"(?:https?://|www\.)[^\s<>\"']+", re.IGNORECASE)


def links_do_texto(texto, maximo=5):
    """Os links de um texto (anotações), na ordem, sem repetir e sem a pontuação final ('.', ',', ')')."""
    saida = []
    for m in LINK.finditer(str(texto or "")):
        link = m.group(0).rstrip(".,;:!?)]}")
        if link.lower().startswith("www."):
            link = "https://" + link
        if link not in saida:
            saida.append(link)
        if len(saida) >= maximo:
            break
    return saida


def hora_valida(texto):
    """'8', '8:5', '08:05', '8h30' -> '08:05'/'08:30'; vazio ou inválido -> None (lembrete de uma tarefa)."""
    t = str(texto or "").strip().lower().replace("h", ":").replace(".", ":")
    if not t:
        return None
    partes = t.split(":")
    try:
        h = int(partes[0])
        m = int(partes[1]) if len(partes) > 1 and partes[1] != "" else 0
    except ValueError:
        return None
    if len(partes) > 2 or not (0 <= h <= 23 and 0 <= m <= 59):
        return None
    return f"{h:02d}:{m:02d}"


def inicio_do_periodo(d, por, hoje=None):
    """Primeiro dia do período (dia, semana ou mês) que contém `hoje` (limite das recompensas)."""
    hoje = hoje or date.today()
    if por == "dia":
        return hoje
    if por == "semana":
        return inicio_da_semana(d, hoje)
    return hoje.replace(day=1)


def limite_da_recompensa(r):
    """Limite de resgates de uma recompensa repetível ({"vezes", "por"}) ou None."""
    return limite_valido(r.get("limite")) if r.get("repetivel") else None


def texto_progresso(t, hoje=None):
    """'2 de 5 na semana · 1 hoje' para tarefas com limite; None para as demais."""
    lim = limite_da_tarefa(t)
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


def gatilho_de(d, t):
    """(tarefa que dispara, vezes) de uma complementar ("abre depois de N× outra"), ou None. Se a outra foi
    excluída, vale como recorrente comum."""
    g = t.get("gatilho")
    if not g or t.get("tipo") != "diaria":
        return None
    origem = next((x for x in d["tarefas"] if x["id"] == g["tarefa"]), None)
    return (origem, g["vezes"]) if origem else None


def gatilho_feitas(d, t):
    """Quantas vezes a tarefa de origem foi feita (marcada ou resgatada) desde a última vez desta."""
    g = gatilho_de(d, t)
    if not g:
        return 0
    origem, desde = g[0]["id"], t["gatilho"]["desde"]
    cancelados = {e["ref"] for e in d["eventos"] if e["tipo"] == "desfazer"}
    feitas = 1 if g[0].get("resgate_pendente") else 0
    for e in d["eventos"]:
        if e["tipo"] == "concluir" and e["ts"] >= desde and e["id"] not in cancelados:
            if e["tarefa"] == origem:
                feitas += 1
            elif e["tarefa"] == t["id"]:
                feitas -= e.get("consumiu", 0)  # o que já tinha sido contado quando esta foi feita
    return max(0, feitas)


def resumo_recorrencia(t):
    """Texto da repetição de uma recorrente: 'A cada 3 meses' ou os dias da semana."""
    if t.get("gatilho") and t.get("tipo") == "diaria":
        return "Complementar"
    lim = limite_da_tarefa(t)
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
    """Pasta de dados do .exe ou do script; o teste pode apontar para a pasta oficial do .exe."""
    if getattr(sys, "frozen", False):
        return os.path.dirname(sys.executable)
    # testar.bat define este caminho para que o teste por Python use os mesmos dados do .exe em dist.
    # Sem a variável, o comportamento de desenvolvimento permanece igual: dados ao lado deste módulo.
    configurada = os.environ.get("LISTA_TAREFAS_DATA_DIR")
    if configurada:
        return os.path.abspath(os.path.expanduser(configurada))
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
    lim = limite_da_tarefa(t)
    if lim or t["tipo"] == "diaria":
        if lim:  # tarefa com limite: o período é o dia, a semana ou o mês, conforme escolhido
            if lim["por"] == "dia":
                return "l:d:" + hoje.isoformat()
            if lim["por"] == "semana":
                return "l:s:" + inicio_da_semana(d, hoje).isoformat()
            return f"l:m:{hoje:%Y-%m}"
        return "d:" + hoje.isoformat()
    if t["tipo"] == "semanal":
        base = "s:" + inicio_da_semana(d, hoje).isoformat()
        n = (t.get("rodadas") or {}).get(base, 1)
        return base if n <= 1 else f"{base}#{n}"  # reativada na mesma semana: cada rodada é um período próprio
    return "unico"


def subtarefas_feitas(d, t, hoje=None):
    """(feitas, total) das subtarefas no período atual da tarefa. Com a tarefa marcada ou concluída, todas contam
    como feitas. Uma subtarefa está feita quando o seu "feita" é o período atual: no período seguinte (outro dia,
    outra semana, outra rodada) ela volta a ficar em aberto sozinha."""
    subs = t.get("subtarefas") or []
    if not subs:
        return 0, 0
    if t.get("concluida") or t.get("resgate_pendente"):
        return len(subs), len(subs)
    periodo = periodo_da_tarefa(d, t, hoje)
    return sum(1 for s in subs if s.get("feita") == periodo), len(subs)


def subtarefa_feita(d, t, s, hoje=None):
    if t.get("concluida") or t.get("resgate_pendente"):
        return True
    return s.get("feita") == periodo_da_tarefa(d, t, hoje)


def rodada_da_semana(d, t, hoje=None):
    """Quantas vezes a tarefa semanal foi aberta nesta semana (1 = normal; 2 em diante = reativada)."""
    if t.get("tipo") != "semanal":
        return 1
    hoje = hoje or date.today()
    return (t.get("rodadas") or {}).get("s:" + inicio_da_semana(d, hoje).isoformat(), 1)


# ---------- cálculo do estado a partir dos eventos ----------
def _limites(d):
    """{tarefa: N} das tarefas com limite de vezes (a análise dos eventos depende disso)."""
    saida = {}
    for t in d["tarefas"]:
        lim = limite_da_tarefa(t)
        if lim:
            saida[t["id"]] = lim["vezes"]
    return saida


class _Analise:
    """Separa os eventos (em ordem) em efetivos e duplicados, um a um. Guarda o estado para continuar depois com
    eventos novos (reconstrução incremental)."""
    __slots__ = ("cancelados", "vistos", "efetivos", "duplicados", "limites", "feitas", "dup_chaves")

    def __init__(self, limites, cancelados):
        self.limites, self.cancelados = limites, cancelados
        self.vistos, self.efetivos, self.duplicados = set(), [], set()
        self.feitas = {}  # (tarefa, período) -> quantas conclusões com limite já valeram
        self.dup_chaves = set()  # chaves que já tiveram duplicado (desfazer a que vale exige a conta do zero)

    @staticmethod
    def chave(e):
        """A chave de "mesma coisa" do evento (ou None, se cada um vale por si)."""
        tipo = e["tipo"]
        if tipo == "concluir":
            return ("m", e["tarefa"], e["periodo"]) if e.get("multi") else ("c", e["tarefa"], e["periodo"])
        if tipo == "bonus":
            return ("b", e["dia"])
        if tipo == "resgate":
            return ("r", e["recompensa"]) if e.get("unica") else None
        if tipo == "quebra":
            return ("q", e["dia"])
        if tipo == "agua_pontos":
            return ("g", e["dia"], e["passo"])
        if tipo == "treino":
            return ("t", e["dia"])
        if tipo == "reativar":
            return ("a", e["tarefa"], e["periodo"], e["rodada"])
        return None

    def adicionar(self, e):
        """Processa o próximo evento; True se ele vale (e entrou em efetivos)."""
        tipo = e["tipo"]
        if tipo == "desfazer" or e["id"] in self.cancelados:
            return False
        chave = None
        if tipo == "concluir":
            if e.get("multi"):
                # tarefa com limite: cada conclusão vale, até o limite do período (as que passarem não contam)
                limite = self.limites.get(e["tarefa"], e.get("limite"))
                k = (e["tarefa"], e["periodo"])
                if limite and self.feitas.get(k, 0) >= limite:
                    self.duplicados.add(e["id"])
                    self.dup_chaves.add(("m", e["tarefa"], e["periodo"]))
                    return False
                self.feitas[k] = self.feitas.get(k, 0) + 1
            else:
                chave = ("c", e["tarefa"], e["periodo"])
        elif tipo == "bonus":
            chave = ("b", e["dia"])
        elif tipo == "resgate":
            if e.get("unica"):  # recompensa única: só um resgate vale
                chave = ("r", e["recompensa"])
        elif tipo == "quebra":
            chave = ("q", e["dia"])
        elif tipo in ("agua_pontos", "treino"):
            chave = self.chave(e)
        elif tipo == "reativar":  # a mesma reativação feita nos dois aparelhos vale uma vez
            chave = ("a", e["tarefa"], e["periodo"], e["rodada"])
        if chave is not None:
            if chave in self.vistos:
                self.duplicados.add(e["id"])
                self.dup_chaves.add(chave)
                return False
            self.vistos.add(chave)
        self.efetivos.append(e)
        return True


def _chave_evento(e):
    return (instante(e["ts"]), e["id"])


def _analise_completa(d, ordenados=False):
    eventos = d["eventos"] if ordenados else sorted(d["eventos"], key=_chave_evento)
    analise = _Analise(_limites(d), {e["ref"] for e in eventos if e["tipo"] == "desfazer"})
    for e in eventos:
        analise.adicionar(e)
    return analise


def _analisar(d, ordenados=False):
    """Separa os eventos em: efetivos (valem), cancelados (desfeitos) e duplicados (mesma coisa feita em dois
    aparelhos: só o primeiro vale). Resultado depende só do conjunto de eventos, nunca da ordem de chegada."""
    # ordenados=True: quem chama já deixou d["eventos"] em ordem (ts, id); evita ordenar de novo.
    a = _analise_completa(d, ordenados)
    return a.efetivos, a.duplicados, a.cancelados


# Análise da última reconstrução, para o histórico não repetir o mesmo cálculo: id(d) -> (selo, duplicados).
_ULTIMA_ANALISE = {}


def _selo_eventos(d):
    ev = d["eventos"]
    return (len(ev), ev[-1]["id"] if ev else None)


def _analise_guardada(d):
    """A análise da última reconstrução deste mesmo `d`, se os eventos não mudaram desde então; senão faz de novo
    (e guarda). Devolve o registro {"selo", "duplicados", "dados", "efetivos", "por_tarefa"}."""
    guardado = _ULTIMA_ANALISE.get(id(d))
    selo = _selo_eventos(d)
    if guardado and guardado["selo"] == selo and guardado["dados"] is d:
        return guardado
    efetivos, duplicados, _ = _analisar(d)
    _ULTIMA_ANALISE.clear()
    registro = _ULTIMA_ANALISE[id(d)] = {"selo": selo, "duplicados": duplicados, "dados": d, "efetivos": efetivos,
                                         "por_tarefa": None}
    return registro


def duplicados_atuais(d):
    """Ids de eventos duplicados/ignorados. Reaproveita o que `reconstruir` acabou de calcular, se os eventos
    não mudaram desde então; senão analisa de novo."""
    return _analise_guardada(d)["duplicados"]


def efetivos_atuais(d):
    """Os eventos que valem, em ordem de data (o mesmo que _analisar(d)[0]), sem refazer a análise a cada consulta.
    Não altere a lista devolvida."""
    return _analise_guardada(d)["efetivos"]


def bonus_efetivos(d):
    """Os eventos de bônus de sequência que valem, em ordem de data (sem reler o histórico quando a conta
    incremental está em dia). Não altere a lista devolvida."""
    registro = _analise_guardada(d)
    estado = registro.get("estado")
    if estado is not None:
        return estado["acc"]["bonus"]
    if registro.get("bonus") is None:
        registro["bonus"] = [e for e in registro["efetivos"] if e["tipo"] == "bonus"]
    return registro["bonus"]


def conclusoes_por_tarefa(d):
    """{id da tarefa: [eventos "concluir" que valem, em ordem de data]}: o índice que o histórico da tarefa, a
    sequência dela e o bônus usam (montado uma vez por conjunto de eventos). Não altere o que é devolvido."""
    registro = _analise_guardada(d)
    if registro["por_tarefa"] is None:
        indice = {}
        for e in registro["efetivos"]:
            if e["tipo"] == "concluir":
                indice.setdefault(e.get("tarefa"), []).append(e)
        registro["por_tarefa"] = indice
        if registro.get("estado") is not None:  # a reconstrução incremental mantém o índice em dia
            registro["estado"]["indice"] = indice
    return registro["por_tarefa"]


def _assinatura_das_regras():
    """Muda quando o código das regras muda (versão nova do programa): os valores salvos são recalculados."""
    try:
        with open(__file__, "rb") as f:
            return hashlib.sha256(f.read()).hexdigest()[:16]
    except OSError:
        return None


_REGRAS = _assinatura_das_regras()


def _soma_ids(eventos, soma=0):
    """Soma dos ids (sem depender da ordem): muda se algum evento entrar ou sair."""
    for e in eventos:
        try:
            soma = (soma + int(e["id"][-12:], 16)) & 0xFFFFFFFFFFFF
        except (ValueError, TypeError):
            soma = (soma + sum(map(ord, str(e["id"])))) & 0xFFFFFFFFFFFF
    return soma


def _selo_derivados(d, hoje=None, soma=None):
    """O que os valores calculados dependem: os eventos (quantos e quais, sem depender da ordem), o dia, a
    configuração das tarefas e as regras."""
    soma = _soma_ids(d["eventos"]) if soma is None else soma
    # o que das tarefas, recompensas e configurações entra nos cálculos (os campos calculados ficam de fora)
    base = json.dumps([
        [[t.get(k) for k in _CAMPOS_TAREFA_CALCULO] for t in d["tarefas"]],
        [[r.get(k) for k in ("id", "preco_reais", "repetivel", "limite", "custo")] for r in d["recompensas"]],
        {k: d["config"].get(k) for k in ("pontos", "inicio_semana", "sequencia", "taxa_ponto", "meta_recompensa")},
        d.get("estatisticas_base"), d.get("sequencia_base_melhor"),
    ], sort_keys=True, default=str, separators=(",", ":"))
    return {"n": len(d["eventos"]), "ids": soma, "dia": (hoje or date.today()).isoformat(), "regras": _REGRAS,
            "base": hashlib.sha256(base.encode()).hexdigest()[:16]}


_CAMPOS_TAREFA_CALCULO = ("id", "tipo", "dificuldade", "dias", "intervalo", "limite", "evitar", "pausada_ate", "quantidade", "gatilho",
                          "criada_em", "subtarefas", "resgate_pendente", "resgate_pendente_em", "arquivada")


def derivados_em_dia(d):
    """Os valores salvos (saldo, concluídas, estatísticas) foram calculados com estes mesmos eventos, hoje e com
    estas regras? Aí a abertura não precisa recalcular tudo."""
    selo = d.get("derivados")
    return bool(_REGRAS and isinstance(selo, dict) and selo == _selo_derivados(d))


# Estado da última reconstrução, para continuar só com os eventos novos: id(d) -> estado (ver _estado_novo).
_INCREMENTAL = {}


def _acumulador(d):
    base = d["estatisticas_base"]
    return {"pontos": 0, "total_ganho": base["total_ganho"], "total_gasto": base["total_gasto"],
            "n_tarefas": base["tarefas"], "n_resgates": base["resgates"],
            "dias": {k: dict(v) for k, v in base["dias"].items()},
            "por_tarefa": {}, "multi": {}, "ultima_conclusao": {}, "resgates": {}, "bonus": [], "ultima_quebra": "",
            "rodadas": {}, "deslizes": {}, "progressos": {}}


def _acumular(acc, e, hoje_iso):
    """Soma um evento efetivo nos totais (a mesma conta, na ordem de data, para todos os eventos)."""
    tipo = e["tipo"]
    acc["pontos"] += e["pontos"]
    if tipo == "progresso":
        acc["progressos"].setdefault((e.get("tarefa"), e.get("periodo")), []).append(e)
    elif tipo == "deslize":
        if e["ts"][:10] == hoje_iso:
            acc["deslizes"].setdefault(e.get("tarefa"), []).append(e)
    elif tipo == "concluir":
        chave = (e["tarefa"], e["periodo"])
        dia = e["ts"][:10]
        if e.get("multi"):
            acc["multi"].setdefault(chave, []).append(e)
        else:
            acc["por_tarefa"][chave] = e
        acc["ultima_conclusao"][e["tarefa"]] = dia  # eventos em ordem de data: o último é o mais recente
        acc["total_ganho"] += e["pontos"]
        acc["n_tarefas"] += 1
        b = acc["dias"].get(dia)
        if b is None:
            b = acc["dias"][dia] = {"ganhos": 0, "tarefas": 0}
        b["ganhos"] += e["pontos"]
        b["tarefas"] += 1
    elif tipo in ("agua_pontos", "treino"):
        acc["total_ganho"] += e["pontos"]
        b = acc["dias"].get(e["dia"])
        if b is None:
            b = acc["dias"][e["dia"]] = {"ganhos": 0, "tarefas": 0}
        b["ganhos"] += e["pontos"]
    elif tipo == "bonus":
        acc["bonus"].append(e)
        acc["total_ganho"] += e["pontos"]
        b = acc["dias"].get(e["dia"])
        if b is None:
            b = acc["dias"][e["dia"]] = {"ganhos": 0, "tarefas": 0}
        b["ganhos"] += e["pontos"]
    elif tipo == "resgate":
        acc["resgates"].setdefault(e["recompensa"], []).append(e)
        acc["total_gasto"] += e["custo_pago"]
        acc["n_resgates"] += 1
    elif tipo == "quebra":
        if e["dia"] > acc["ultima_quebra"]:
            acc["ultima_quebra"] = e["dia"]
    elif tipo == "reativar":
        r_t = acc["rodadas"].setdefault(e["tarefa"], {})
        if e["rodada"] > r_t.get(e["periodo"], 1):
            r_t[e["periodo"]] = e["rodada"]


def _selo_base(d):
    b = d["estatisticas_base"]
    return (b["total_ganho"], b["total_gasto"], b["tarefas"], b["resgates"], len(b["dias"]))


def _reconstrucao_completa(d, hoje_iso):
    d["eventos"].sort(key=_chave_evento)
    analise = _analise_completa(d, ordenados=True)
    acc = _acumulador(d)
    for e in analise.efetivos:
        _acumular(acc, e, hoje_iso)
    ev = d["eventos"]
    return {"dados": d, "lista": ev, "hoje": hoje_iso, "n": len(ev), "ultimo": _chave_evento(ev[-1]) if ev else None,
            "limites": dict(analise.limites), "base": _selo_base(d), "analise": analise, "acc": acc, "indice": None,
            "soma": _soma_ids(ev)}


def _tirar_do_dia(acc, d, dia, ganhos, tarefas):
    b = acc["dias"].get(dia)
    if b is None:
        return
    b["ganhos"] -= ganhos
    b["tarefas"] -= tarefas
    if b["ganhos"] == 0 and b["tarefas"] == 0 and dia not in d["estatisticas_base"]["dias"]:
        del acc["dias"][dia]  # a conta do zero nem criaria o dia


def _retirar_de_lista(lista, e):
    for i in range(len(lista) - 1, -1, -1):  # quase sempre um dos últimos
        if lista[i] is e:
            del lista[i]
            return True
    return False


def _retirar(est, d, alvo, hoje_iso):
    """Tira um evento efetivo da conta (o "desfazer" chegou). False se não dá para fazer só isso (a conta do
    zero resolve): duplicados da mesma coisa, quebra de sequência ou reativação."""
    analise, acc = est["analise"], est["acc"]
    tipo = alvo["tipo"]
    chave = _Analise.chave(alvo)
    if tipo in ("quebra", "reativar") or (chave is not None and chave in analise.dup_chaves):
        return False
    if not _retirar_de_lista(analise.efetivos, alvo):
        return False
    acc["pontos"] -= alvo["pontos"]
    if chave is not None and chave[0] != "m":
        analise.vistos.discard(chave)
    if tipo == "concluir":
        k = (alvo["tarefa"], alvo["periodo"])
        if alvo.get("multi"):
            _retirar_de_lista(acc["multi"].get(k, []), alvo)
            if not acc["multi"].get(k):
                acc["multi"].pop(k, None)
            if k in analise.feitas:
                analise.feitas[k] -= 1
                if analise.feitas[k] <= 0:
                    del analise.feitas[k]
        elif acc["por_tarefa"].get(k) is alvo:
            del acc["por_tarefa"][k]
        acc["total_ganho"] -= alvo["pontos"]
        acc["n_tarefas"] -= 1
        _tirar_do_dia(acc, d, alvo["ts"][:10], alvo["pontos"], 1)
        if est["indice"] is not None:
            _retirar_de_lista(est["indice"].get(alvo["tarefa"], []), alvo)
            if not est["indice"].get(alvo["tarefa"]):
                est["indice"].pop(alvo["tarefa"], None)
        ultima = next((x["ts"][:10] for x in reversed(analise.efetivos)
                       if x["tipo"] == "concluir" and x["tarefa"] == alvo["tarefa"]), None)
        if ultima is None:
            acc["ultima_conclusao"].pop(alvo["tarefa"], None)
        else:
            acc["ultima_conclusao"][alvo["tarefa"]] = ultima
    elif tipo in ("agua_pontos", "treino"):
        acc["total_ganho"] -= alvo["pontos"]
        _tirar_do_dia(acc, d, alvo["dia"], alvo["pontos"], 0)
    elif tipo == "bonus":
        _retirar_de_lista(acc["bonus"], alvo)
        acc["total_ganho"] -= alvo["pontos"]
        _tirar_do_dia(acc, d, alvo["dia"], alvo["pontos"], 0)
    elif tipo == "resgate":
        _retirar_de_lista(acc["resgates"].get(alvo["recompensa"], []), alvo)
        if not acc["resgates"].get(alvo["recompensa"]):
            acc["resgates"].pop(alvo["recompensa"], None)
        acc["total_gasto"] -= alvo["custo_pago"]
        acc["n_resgates"] -= 1
    elif tipo == "progresso":
        k = (alvo.get("tarefa"), alvo.get("periodo"))
        _retirar_de_lista(acc["progressos"].get(k, []), alvo)
        if not acc["progressos"].get(k):
            acc["progressos"].pop(k, None)
    elif tipo == "deslize":
        if alvo["ts"][:10] == hoje_iso:
            _retirar_de_lista(acc["deslizes"].get(alvo.get("tarefa"), []), alvo)
            if not acc["deslizes"].get(alvo.get("tarefa")):
                acc["deslizes"].pop(alvo.get("tarefa"), None)
    return True


def _continuar_incremental(d, hoje_iso):
    """Se desde a última reconstrução só entraram eventos novos no fim (o caso de marcar, resgatar, registrar),
    soma só eles e devolve o estado; senão (desfazer, sincronização, outro dia, eventos fora de ordem) None."""
    est = _INCREMENTAL.get(id(d))
    ev = d["eventos"]
    if (est is None or est["dados"] is not d or est["lista"] is not ev or est["hoje"] != hoje_iso
            or len(ev) < est["n"] or est["base"] != _selo_base(d) or est["limites"] != _limites(d)):
        return None
    n = est["n"]
    if n and _chave_evento(ev[n - 1]) != est["ultimo"]:
        return None
    novos = ev[n:]
    anterior = est["ultimo"]
    analise = est["analise"]
    efetivos_ids = None
    for e in novos:
        chave = _chave_evento(e)
        if e["id"] in analise.cancelados or (anterior and chave <= anterior):
            return None
        if e["tipo"] == "desfazer":
            # desfazer: só se o alvo é um evento que vale agora (e não um dos novos); senão, conta do zero
            if efetivos_ids is None:
                efetivos_ids = {x["id"] for x in analise.efetivos[-200:]}
            if e.get("ref") not in efetivos_ids or any(x["id"] == e.get("ref") for x in novos):
                return None
        anterior = chave
    acc, indice = est["acc"], est["indice"]
    por_id = {x["id"]: x for x in analise.efetivos[-200:]} if efetivos_ids is not None else {}
    est["mexendo"] = est.get("mexendo", 0) + 1  # ímpar: no meio da conta (herdar_incremental não copia agora)
    for e in novos:
        if e["tipo"] == "desfazer":
            analise.cancelados.add(e["ref"])
            if not _retirar(est, d, por_id[e["ref"]], hoje_iso):
                est["mexendo"] += 1
                _INCREMENTAL.pop(id(d), None)  # a conta ficou pela metade: não serve mais
                return None
            continue
        if analise.adicionar(e):
            _acumular(acc, e, hoje_iso)
            if indice is not None and e["tipo"] == "concluir":
                indice.setdefault(e.get("tarefa"), []).append(e)
    est["n"], est["ultimo"] = len(ev), anterior
    est["soma"] = _soma_ids(novos, est["soma"])
    est["mexendo"] += 1
    return est


def herdar_incremental(novo, origem):
    """A sincronização monta `novo` como cópia de `origem` com os eventos do outro aparelho no fim: a conta de
    `origem` pode continuar em `novo` (só os eventos que chegaram), em vez de começar do zero. Não faz nada se
    a conta de `origem` não estiver em dia."""
    est = _INCREMENTAL.get(id(origem))
    ev = origem["eventos"]
    if (est is None or est["dados"] is not origem or est["lista"] is not ev or est["n"] != len(ev)
            or len(novo["eventos"]) < len(ev) or novo["eventos"][:len(ev)] != ev):
        return False
    versao = est.get("mexendo", 0)
    if versao % 2:  # outra thread está no meio da conta: não copia pela metade
        return False
    a = est["analise"]
    analise = _Analise(dict(a.limites), set(a.cancelados))
    analise.vistos, analise.efetivos = set(a.vistos), list(a.efetivos)
    analise.duplicados, analise.feitas = set(a.duplicados), dict(a.feitas)
    analise.dup_chaves = set(a.dup_chaves)
    acc = est["acc"]
    copia = {k: acc[k] for k in ("pontos", "total_ganho", "total_gasto", "n_tarefas", "n_resgates", "ultima_quebra")}
    copia.update({
        "dias": {k: dict(v) for k, v in acc["dias"].items()}, "por_tarefa": dict(acc["por_tarefa"]),
        "multi": {k: list(v) for k, v in acc["multi"].items()}, "ultima_conclusao": dict(acc["ultima_conclusao"]),
        "resgates": {k: list(v) for k, v in acc["resgates"].items()}, "bonus": list(acc["bonus"]),
        "rodadas": {k: dict(v) for k, v in acc["rodadas"].items()},
        "deslizes": {k: list(v) for k, v in acc["deslizes"].items()},
        "progressos": {k: list(v) for k, v in acc["progressos"].items()},
    })
    indice = est["indice"]
    indice = None if indice is None else {k: list(v) for k, v in indice.items()}
    if est.get("mexendo", 0) != versao or est["n"] != len(ev):  # mudou enquanto copiava: deixa a conta do zero
        return False
    _INCREMENTAL[id(novo)] = dict(est, dados=novo, lista=novo["eventos"], analise=analise, acc=copia,
                                  indice=indice, mexendo=0)
    return True


def reconstruir(d, completa=False):
    """Recalcula tudo o que é derivado dos eventos e registra execuções lentas. Quando desde a última vez só
    entraram eventos novos no fim (marcar, resgatar…), continua a conta de onde parou em vez de reler o histórico
    inteiro; `completa=True` força a conta do zero (o resultado é o mesmo)."""
    inicio = time.perf_counter()
    hoje = date.today()
    hoje_iso = hoje.isoformat()
    cfg = d["config"]
    estado = None if completa else _continuar_incremental(d, hoje_iso)
    if estado is None:
        estado = _reconstrucao_completa(d, hoje_iso)
    _INCREMENTAL.clear()  # guarda só o do conjunto de dados atual
    _INCREMENTAL[id(d)] = estado
    analise, acc = estado["analise"], estado["acc"]
    _ULTIMA_ANALISE.clear()  # guarda só a análise do conjunto de dados atual
    _ULTIMA_ANALISE[id(d)] = {"selo": _selo_eventos(d), "duplicados": analise.duplicados, "dados": d,
                              "efetivos": analise.efetivos, "por_tarefa": estado["indice"], "estado": estado}

    est = d["estatisticas"]
    est["iniciada"] = True
    total_ganho, total_gasto = acc["total_ganho"], acc["total_gasto"]
    n_tarefas, n_resgates = acc["n_tarefas"], acc["n_resgates"]
    dias = acc["dias"]
    pontos = acc["pontos"]
    por_tarefa, multi, ultima_conclusao = acc["por_tarefa"], acc["multi"], acc["ultima_conclusao"]
    resgates, bonus, ultima_quebra = acc["resgates"], acc["bonus"], acc["ultima_quebra"]
    rodadas, deslizes, progressos = acc["rodadas"], acc["deslizes"], acc["progressos"]
    d["pontos"] = pontos

    for t in d["tarefas"]:
        hoje_t = deslizes.get(t["id"], [])  # derivados: quantas vezes o hábito a evitar aconteceu hoje
        t["deslizes_hoje"] = len(hoje_t)
        t["evento_deslize"] = hoje_t[-1]["id"] if hoje_t else None
        if t["id"] in rodadas:  # campo derivado (não sincroniza): vem só dos eventos de reativação
            t["rodadas"] = rodadas[t["id"]]
        else:
            t.pop("rodadas", None)
        periodo = periodo_da_tarefa(d, t, hoje)
        if t.get("quantidade"):  # quanto já foi feito no período (e o último registro, para o "−")
            prog = progressos.get((t["id"], periodo), [])
            t["progresso"] = round(sum(numero_valido(x.get("valor")) or 0 for x in prog), 4)
            t["evento_progresso"] = prog[-1]["id"] if prog else None
        else:
            t.pop("progresso", None)
            t.pop("evento_progresso", None)
        lim = limite_da_tarefa(t)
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
        t["feita_as"] = ev["ts"][11:16] if ev else None  # "07:40": a hora em que foi marcada (no aparelho que marcou)
        t["pontos_ganhos"] = ev["pontos"] if ev else 0
        if t["concluida"] and t.get("resgate_pendente"):
            # já foi resgatada (por outro aparelho, por exemplo): a pendência não vale mais
            t["resgate_pendente"] = False
            t.pop("resgate_pendente_em", None)
            t.pop("marcada_as", None)
        if not t["concluida"]:
            t["arquivada"] = False

    for r in d["recompensas"]:
        lista = resgates.get(r["id"], [])
        r["resgates"] = len(lista)
        r["ultimo_resgate"] = lista[-1]["ts"] if lista else None
        r["custo_pago"] = lista[-1]["custo_pago"] if lista else 0
        r["evento_resgate"] = lista[-1]["id"] if lista else None
        r["finalizada"] = any(e.get("unica") for e in lista)  # única no momento do resgate
        lim = limite_da_recompensa(r)
        if lim:  # quantos resgates já valeram no período do limite (dia, semana ou mês)
            desde = inicio_do_periodo(d, lim["por"], hoje).isoformat()
            r["resgates_periodo"] = sum(1 for e in lista if e["ts"][:10] >= desde)
        else:
            r.pop("resgates_periodo", None)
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
    d["derivados"] = _selo_derivados(d, hoje, estado["soma"])
    duracao = time.perf_counter() - inicio
    if duracao >= 0.15:
        logging.info(
            "Desempenho: reconstruir dados (%d eventos, %d tarefas, %d recompensas) levou %.0f ms",
            len(d["eventos"]), len(d["tarefas"]), len(d["recompensas"]), duracao * 1000,
        )
