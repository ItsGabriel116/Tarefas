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
PRIMEIRO_ID = 4100  # ids 4100..4106: um por dia; refazer a agenda cancela todos antes
DIAS = 7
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


def assinatura(planos):
    return "|".join(f"{p[0]}@{p[1]:%Y-%m-%d %H}:{p[3]}:{[a['id'] for a in (p[4] if len(p) > 4 else [])]}"
                    for p in planos)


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
        try:
            for i in range(DIAS):
                await self.servico.cancel(PRIMEIRO_ID + i)
            for id_, quando, titulo, texto, *resto in planos:
                acoes = resto[0] if resto else []
                # com fuso (o do aparelho): o plugin converte para o instante certo
                await self.servico.schedule_notification(id_, titulo, texto, quando.astimezone(),
                                                         actions=acoes or None, **CANAL)
        except Exception:
            logging.warning("Não consegui agendar os lembretes", exc_info=True)
            self._ultima = None
            return False
        self._ultima = sig
        return True
