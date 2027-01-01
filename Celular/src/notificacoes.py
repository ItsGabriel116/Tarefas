"""Lembretes de verdade (notificação do Android, chegam mesmo com o app fechado).

São opcionais (Configurações > "Lembrete diário"). O app agenda os lembretes dos próximos 7 dias de uma vez, na hora
escolhida; a cada abertura e a cada mudança nas tarefas, a agenda é refeita. Assim, o lembrete de hoje fala do que
falta de verdade (e some se não faltar nada), e os dos dias seguintes servem de rede caso o app nem seja aberto.

O plugin (flet-android-notifications) só existe no APK: no PC, nos testes e com o Flet sem o plugin, tudo aqui vira
"sem notificações" sem erro nenhum. `planejar` é puro (só lê os dados) para poder ser testado.
"""
import json
import logging
from datetime import datetime, timedelta

HORA_PADRAO = 19
HORAS = list(range(6, 24))  # opções de hora no menu
PRIMEIRO_ID = 4100  # ids 4100..4106: lembrete diário, um por dia
ID_FOCO = 4300  # fim do temporizador de foco
ID_TAREFAS = 5000  # lembretes das tarefas: 5000 + dia (0-6) * 100 + posição da tarefa (até 100 com lembrete)
MAX_TAREFAS = 100
DIAS = 7


def ids_reservados(id_):
    """Os ids que este app usa (para limpar o que ficou agendado por uma execução anterior)."""
    return (PRIMEIRO_ID <= id_ < PRIMEIRO_ID + DIAS or id_ == ID_FOCO
            or ID_TAREFAS <= id_ < ID_TAREFAS + DIAS * MAX_TAREFAS)
# Botão na notificação de hoje quando há tarefas aguardando resgate: abre o app e resgata tudo.
ACAO_RESGATAR = {"id": "resgatar", "title": "Resgatar tudo"}
CANAL = dict(channel_id="lembretes", channel_name="Lembretes de tarefas",
             channel_description="Lembrete diário das tarefas recorrentes e dos pontos a resgatar")


def _plural(n, palavras):
    """'tarefa recorrente' -> '2 tarefas recorrentes' (cada palavra ganha o s)."""
    if n == 1:
        return f"1 {palavras}"
    return f"{n} " + " ".join(p + "s" for p in palavras.split())


def _pendentes_do_dia(dados, dia):
    """Recorrentes agendadas para `dia` (as que contam na sequência) que ainda não foram marcadas."""
    return [t for t in dados._diarias_do_dia(dia)
            if not t.get("concluida") and not t.get("resgate_pendente") and not t.get("arquivada")]


def planejar_tarefas(dados, agora=None):
    """Lembretes das tarefas que têm hora própria, nos próximos DIAS dias: [(id, quando, título, texto, [])]."""
    agora = agora or datetime.now()
    hoje = agora.date()
    com_lembrete = sorted((t for t in dados.d["tarefas"] if t.get("lembrete")), key=lambda t: t["id"])
    posicao = {t["id"]: i for i, t in enumerate(com_lembrete[:MAX_TAREFAS])}
    planos = []
    for i in range(DIAS):
        dia = hoje + timedelta(days=i)
        for t in dados.lembretes_do_dia(dia, hoje):
            if t["id"] not in posicao:
                continue
            h, m = (int(x) for x in t["lembrete"].split(":"))
            quando = datetime(dia.year, dia.month, dia.day, h, m)
            if quando <= agora:
                continue
            texto = f"Hora de evitar: {t['nome']}" if t.get("evitar") else f"Lembrete: {t['nome']}"
            planos.append((ID_TAREFAS + i * MAX_TAREFAS + posicao[t["id"]], quando, "Tarefas", texto, []))
    return planos


def plano_foco(foco, agora=None):
    """O aviso do fim do temporizador de foco ({"nome", "fim"}), se ainda não terminou."""
    if not foco:
        return []
    try:
        fim = datetime.fromisoformat(foco["fim"])
    except (KeyError, TypeError, ValueError):
        return []
    if fim <= (agora or datetime.now()):
        return []
    return [(ID_FOCO, fim, "Foco terminado", f"“{foco.get('nome', 'Tarefa')}”: abra o app para marcar.", [])]


def planejar(dados, agora=None, hora=HORA_PADRAO):
    """Lista de (id, quando, título, texto, botões) para os próximos DIAS dias, na `hora` escolhida.
    Hoje: só se ainda não passou da hora e há recorrentes por fazer ou tarefas aguardando resgate.
    Dias seguintes: lembrete geral, se houver recorrentes agendadas para aquele dia da semana."""
    agora = agora or datetime.now()
    planos = []
    seq = dados.sequencia_atual()
    for i in range(DIAS):
        dia = agora.date() + timedelta(days=i)
        quando = datetime(dia.year, dia.month, dia.day, hora)
        if quando <= agora:
            continue
        if i == 0:
            faltam = len(_pendentes_do_dia(dados, dia))
            aguardando = dados.quantas_aguardando_resgate()
            partes = []
            if faltam:
                partes.append(f"{'Faltam' if faltam != 1 else 'Falta'} {_plural(faltam, 'tarefa recorrente')} hoje.")
            if aguardando:
                partes.append(f"{_plural(aguardando, 'tarefa')} aguardando resgate.")
            if not partes:
                continue
            if faltam and seq:
                partes.append(f"Sequência de {_plural(seq, 'dia')} em jogo!")
            acoes = [ACAO_RESGATAR] if aguardando else []
            planos.append((PRIMEIRO_ID + i, quando, "Tarefas", " ".join(partes), acoes))
        else:
            n = len(dados._diarias_do_dia(dia))
            if n:
                planos.append((PRIMEIRO_ID + i, quando, "Tarefas",
                               f"Hora de conferir: {_plural(n, 'tarefa recorrente')} para hoje.", []))
    return planos


def _sig(p):
    return f"{p[1]:%Y-%m-%d %H:%M}:{p[2]}:{p[3]}:{[a['id'] for a in (p[4] if len(p) > 4 else [])]}"


def assinatura(planos):
    return "|".join(f"{p[0]}@{_sig(p)}" for p in planos)


def acao_tocada(evento):
    """O id do botão tocado na notificação ('' = tocou na notificação em si), a partir do evento do plugin."""
    dados = getattr(evento, "data", evento)
    if isinstance(dados, str):
        try:
            dados = json.loads(dados)
        except ValueError:
            return ""
    return str((dados or {}).get("action_id") or "") if isinstance(dados, dict) else ""


class Notificador:
    """Fala com o plugin de notificações do Android, se ele estiver no APK."""

    def __init__(self, page, ao_tocar=None):
        self.page = page
        self.ao_tocar = ao_tocar  # recebe o id do botão tocado ("" = a notificação em si)
        self._servico = None
        self._ultima = None  # assinatura da última agenda enviada (evita refazer a cada toque)
        self._agendados = None  # {id: (quando, assinatura)} do que esta execução agendou; None = ainda nada
        try:
            from flet_android_notifications import FletAndroidNotifications
        except Exception:  # sem o plugin (PC, testes, Flet de outra versão)
            self.disponivel = False
            return
        self.disponivel = True
        self._classe = FletAndroidNotifications

    @property
    def servico(self):
        if self._servico is None and self.disponivel:
            self._servico = self._classe()
            if self.ao_tocar:
                self._servico.on_notification_tap = lambda e: self.ao_tocar(acao_tocada(e))
            self.page.services.append(self._servico)
        return self._servico

    async def pedir_permissao(self):
        """Pede a permissão de notificações (Android 13+). True se o app pode notificar."""
        if not self.disponivel:
            return False
        try:
            if await self.servico.request_permissions():
                return True
            return await self.servico.are_notifications_enabled()
        except Exception:
            logging.warning("Não consegui pedir a permissão de notificações", exc_info=True)
            return False

    async def reagendar(self, planos):
        """Cancela os lembretes agendados por este app e agenda `planos` (lista vazia = só cancela)."""
        if not self.disponivel:
            return False
        sig = assinatura(planos)
        if sig == self._ultima:
            return True
        novos = {p[0]: p for p in planos}
        try:
            if self._agendados is None:  # primeira vez nesta execução: limpa o que uma execução anterior deixou
                cancelar = await self._pendentes_reservados()
                antes = {}
            else:
                antes = self._agendados
                agora = datetime.now()
                # só o que saiu da agenda e ainda não tocou (o que já tocou fica na tela até a pessoa ver)
                cancelar = [i for i, (quando, _) in antes.items() if i not in novos and quando > agora]
            for id_ in cancelar:
                await self.servico.cancel(id_)
            for id_, p in novos.items():
                if id_ in antes and antes[id_][1] == _sig(p):
                    continue  # igual ao que já está agendado
                _, quando, titulo, texto, *resto = p
                acoes = resto[0] if resto else []
                # com fuso (o do aparelho): o plugin converte para o instante certo; o mesmo id substitui o antigo
                await self.servico.schedule_notification(id_, titulo, texto, quando.astimezone(),
                                                         actions=acoes or None, **CANAL)
        except Exception:
            logging.warning("Não consegui agendar os lembretes", exc_info=True)
            self._ultima = None
            self._agendados = None
            return False
        self._ultima = sig
        self._agendados = {i: (p[1], _sig(p)) for i, p in novos.items()}
        return True

    async def _pendentes_reservados(self):
        """Ids deste app ainda agendados (de uma execução anterior). Sem a lista do plugin: os do lembrete diário."""
        try:
            pendentes = await self.servico.get_pending_notifications()
            ids = [int(p.get("id")) for p in pendentes or [] if isinstance(p, dict) and p.get("id") is not None]
            return [i for i in ids if ids_reservados(i)]
        except Exception:
            logging.debug("Sem a lista de notificações agendadas", exc_info=True)
            return [PRIMEIRO_ID + i for i in range(DIAS)] + [ID_FOCO]
