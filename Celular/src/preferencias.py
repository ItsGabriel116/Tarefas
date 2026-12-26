"""Preferências e estado local do celular (arquivo próprio, não sincroniza com o PC).

- resgate_automatico: ao marcar uma tarefa, os pontos entram na hora (sem o segundo toque em "Resgatar").
- ultima_sinc_ok: quando a última sincronização deu certo (para avisar se ficar dias sem sincronizar).
- redesenho_parcial: False desliga o reaproveitamento dos cartões da aba Tarefas (padrão: ligado).
- lembrete_resgate: False desliga o lembrete da noite de tarefas aguardando resgate (padrão: ligado).
- busca_ao_digitar: False faz a busca de tarefas valer só ao confirmar no teclado (padrão: enquanto digita).
- deslizar_cartoes: False desliga o deslizar no cartão da tarefa (direita marca, esquerda remove). Padrão: ligado.
- icone: ícone do app na tela inicial: "padrao" (moeda, o padrão), "cyberpunk", "halloween" ou "auto" (segue o tema).
- notificacoes: True liga o lembrete diário por notificação do Android (padrão: desligado; pede permissão).
- hora_notificacao: hora (6 a 23) do lembrete diário (padrão: 19).
- lembrete_resgate_dia: dia (aaaa-mm-dd) em que o lembrete já foi mostrado (no máximo uma vez por dia).
"""
import json
import os
from datetime import datetime, timedelta

ARQUIVO = "preferencias.json"
DIAS_SEM_SINCRONIZAR = 3
HORA_LEMBRETE = 19  # a partir desta hora, abrir o app lembra das tarefas marcadas e ainda não resgatadas


def carregar(caminho):
    try:
        with open(caminho, "r", encoding="utf-8") as f:
            dados = json.load(f)
        return dados if isinstance(dados, dict) else {}
    except (OSError, ValueError):
        return {}


def salvar(caminho, prefs):
    tmp = caminho + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(prefs, f, ensure_ascii=False)
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, caminho)


def ler_momento(texto):
    try:
        return datetime.fromisoformat(texto) if texto else None
    except (TypeError, ValueError):
        return None


def aviso_sinc_parada(ultima_ok, agora=None, dias=DIAS_SEM_SINCRONIZAR):
    """Texto discreto quando a sincronização está parada há `dias` ou mais; vazio caso contrário.
    `ultima_ok` é um datetime (ou None se nunca sincronizou: então não há o que avisar)."""
    if not ultima_ok:
        return ""
    agora = agora or datetime.now()
    atraso = agora - ultima_ok
    if atraso < timedelta(days=dias):
        return ""
    return f"Sem sincronizar com o PC há {atraso.days} dias. Abra o programa do PC e confira a conexão."


def lembrete_resgate(prefs, aguardando, agora=None, hora=HORA_LEMBRETE):
    """Texto do lembrete de resgate (vazio se não for a hora de lembrar). Lembra uma vez por dia, a partir de `hora`,
    quando há tarefas aguardando resgate e o lembrete está ligado. Quem mostra grava o dia em lembrete_resgate_dia."""
    agora = agora or datetime.now()
    if not aguardando or prefs.get("lembrete_resgate") is False or agora.hour < hora:
        return ""
    if prefs.get("lembrete_resgate_dia") == agora.date().isoformat():
        return ""
    plural = "s" if aguardando != 1 else ""
    return (f"{aguardando} tarefa{plural} marcada{plural} hoje ainda aguarda{'m' if plural else ''} resgate. "
            "Resgate agora para os pontos entrarem hoje.")


NOMES_DAS_TELAS = {"tarefas": "Tarefas", "recompensas": "Recompensas", "mais": "Mais", "dados": "Dados",
                   "config": "Configurações", "historico": "Histórico", "stats": "Estatísticas", "saude": "Saúde"}


def resumo_desempenho(tempos):
    """Resumo dos tempos das últimas telas desenhadas, para o quadro de Desempenho em Dados e sincronização.
    `tempos`: (tela, ms para montar em Python, ms para o Flet comparar e enviar a tela ao aparelho).
    Retorna None sem medidas, ou {"telas": N, "montar": (típico, pior), "enviar": (típico, pior),
    "por_tela": [(nome, vezes, típico, pior), ...]} com os tempos de cada tela somando montar + enviar,
    das mais lentas (pelo pior caso) para as mais rápidas. "Típico" é a mediana."""
    tempos = list(tempos)
    if not tempos:
        return None

    def faixa(valores):
        valores = sorted(valores)
        return round(valores[len(valores) // 2]), round(valores[-1])

    por_tela = {}
    for nome, montar, enviar in tempos:
        por_tela.setdefault(nome, []).append(montar + enviar)
    linhas = [(NOMES_DAS_TELAS.get(nome, nome.capitalize()), len(valores), *faixa(valores))
              for nome, valores in por_tela.items()]
    linhas.sort(key=lambda linha: (-linha[3], linha[0]))
    return {"telas": len(tempos), "montar": faixa([t[1] for t in tempos]),
            "enviar": faixa([t[2] for t in tempos]), "por_tela": linhas}
