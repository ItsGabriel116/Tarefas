"""Lembrete diário no PC (opcional, em Configurações): uma notificação do Windows na hora escolhida.

Uma vez por dia, a partir da hora escolhida (padrão 19:00), se ainda faltar alguma recorrente de hoje ou houver
tarefa aguardando resgate. Sai pelo ícone da bandeja (notificação do Windows); sem a bandeja, aparece como aviso
na janela do programa, se ela estiver aberta. Se o PC for ligado depois da hora, o aviso vem ao abrir o programa.

As opções ficam no wifi_sync.json (são deste PC, não vão para o celular): "lembrete" (liga/desliga),
"hora_lembrete" e "lembrete_dia" (o último dia avisado).
"""
from datetime import datetime

HORA_PADRAO = 19
HORAS = list(range(6, 24))


def _plural(n, palavras):
    if n == 1:
        return f"1 {palavras}"
    return f"{n} " + " ".join(p + "s" for p in palavras.split())


def texto(dados, hoje):
    """O texto do lembrete de hoje, ou None se não falta nada."""
    faltam = sum(1 for t in dados._diarias_do_dia(hoje)
                 if not t.get("concluida") and not t.get("resgate_pendente") and not t.get("arquivada"))
    aguardando = dados.quantas_aguardando_resgate()
    partes = []
    if faltam:
        partes.append(f"{'Faltam' if faltam != 1 else 'Falta'} {_plural(faltam, 'tarefa recorrente')} hoje.")
    if aguardando:
        partes.append(f"{_plural(aguardando, 'tarefa')} aguardando resgate.")
    if not partes:
        return None
    seq = dados.sequencia_atual()
    if faltam and seq:
        partes.append(f"Sequência de {_plural(seq, 'dia')} em jogo!")
    return " ".join(partes)


def hora(cfg):
    try:
        h = int(cfg.get("hora_lembrete", HORA_PADRAO))
    except (TypeError, ValueError):
        return HORA_PADRAO
    return h if h in HORAS else HORA_PADRAO


def esta_na_hora(cfg, agora=None):
    """Ligado, já passou da hora e ainda não avisou hoje."""
    agora = agora or datetime.now()
    return bool(cfg.get("lembrete")) and agora.hour >= hora(cfg) and cfg.get("lembrete_dia") != agora.date().isoformat()


def tarefas_na_hora(dados, cfg, agora=None):
    """Tarefas com lembrete próprio cuja hora já chegou hoje e que ainda não foram avisadas hoje ("lembretes
    das tarefas", ligado de início; desliga em Configurações). Anotadas em cfg["lembretes_avisados"]."""
    if not cfg.get("lembretes_tarefas", True):
        return []
    agora = agora or datetime.now()
    hoje = agora.date()
    avisados = cfg.get("lembretes_avisados") or {}
    ja = set(avisados.get("ids") or []) if avisados.get("dia") == hoje.isoformat() else set()
    hora = agora.strftime("%H:%M")
    return [t for t in dados.lembretes_do_dia(hoje, hoje) if t["lembrete"] <= hora and t["id"] not in ja]


def anotar_avisados(cfg, tarefas, hoje):
    avisados = cfg.get("lembretes_avisados") or {}
    ids = set(avisados.get("ids") or []) if avisados.get("dia") == hoje.isoformat() else set()
    cfg["lembretes_avisados"] = {"dia": hoje.isoformat(), "ids": sorted(ids | {t["id"] for t in tarefas})}


def texto_tarefas(tarefas):
    nomes = [t["nome"] for t in tarefas]
    if len(nomes) == 1:
        return f"Lembrete: {nomes[0]}"
    return "Lembretes: " + ", ".join(nomes[:-1]) + " e " + nomes[-1]
