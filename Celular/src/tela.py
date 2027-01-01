"""Lista de tarefas para celular (Flet) - tela principal.

As regras (pontos, sequência, recompensas, estatísticas, sincronização) vêm de dados.py e sync.py, os mesmos
arquivos do programa do PC. A interface está dividida em tela_base (peças comuns), tela_tarefas, tela_recompensas,
tela_mais e tela_dados; esta classe junta tudo e cuida do estado, do tema e da sincronização.
"""
import asyncio
import hashlib
import io
import logging
import os
import time
from collections import deque
from datetime import date, datetime, time as hora, timedelta

import flet as ft

import atualizador
import atalhos_app
import icone_app
import notificacoes
import preferencias
import fundos
import som_app
import wifi_cliente
from dados import Dados
from tela_base import (
    CYBER_AMARELO, CYBER_CANTO, CYBER_CIANO, CYBER_ESQUEMA, CYBER_FUNDO, HALLOWEEN_COR, HALLOWEEN_FUNDO, TEMAS, VERSAO_APP, caminho_dados,
    corte_cyber, cyberpunk_ativo, definir_cyberpunk, definir_halloween_permitido, definir_tamanho_texto, halloween_ativo, tema_de_texto, txt,
)
from tela_dados import DadosTela
from tela_mais import MaisTela
from tela_recompensas import RecompensasTela
from tela_saude import SaudeTela
from tela_tarefas import TarefasTela


# abas: índice interno (self.aba). A barra de baixo tem Tarefas (0), Saúde (4) e Mais (3); Recompensas (1) e
# Estatísticas (2) são abertas por dentro de "Mais".
ORDEM_NAV = (0, 4, 3)


ALTURA_BARRA = 76  # 48 do botão + 12 de dentro + 16 de margem


class BarraInferior:
    """Barra de baixo flutuante e arredondada, só com ícones (o nome aparece ao segurar o dedo)."""

    ITENS = (("Tarefas", ft.Icons.TASK_ALT, ft.Icons.CHECK_CIRCLE),
             ("Saúde", ft.Icons.MONITOR_HEART_OUTLINED, ft.Icons.MONITOR_HEART),
             ("Mais", ft.Icons.GRID_VIEW_OUTLINED, ft.Icons.GRID_VIEW))

    def __init__(self, ao_mudar):
        self.botoes = [ft.Container(
            content=ft.Icon(icone, size=26), height=48, expand=True, border_radius=24, ink=True,
            alignment=ft.Alignment.CENTER, tooltip=nome, key=f"nav_{i}", on_click=lambda e, i=i: ao_mudar(i),
        ) for i, (nome, icone, _) in enumerate(self.ITENS)]
        # fica dentro da SafeArea da página: os botões do Android não cobrem a barra
        self.controle = ft.Container(
            content=ft.Row(self.botoes, spacing=4), bgcolor=ft.Colors.SURFACE_CONTAINER_HIGHEST, border_radius=30,
            border=ft.Border.all(1, ft.Colors.OUTLINE_VARIANT),
            padding=6, margin=ft.Margin(left=16, top=6, right=16, bottom=10),
        )
        self.selected_index = 0

    def vestir(self, cyber):
        """Troca o formato da barra: arredondada no tema comum, cortada em diagonal no Cyberpunk."""
        if cyber == getattr(self, "_cyber", False):
            return
        self._cyber = cyber
        for botao in self.botoes:
            botao.border_radius = 0 if cyber else 24
        if cyber:
            botoes = [ft.Card(content=b, margin=0, elevation=0, expand=True, clip_behavior=ft.ClipBehavior.ANTI_ALIAS,
                              bgcolor=ft.Colors.TRANSPARENT, shape=corte_cyber(10)) for b in self.botoes]
            self.controle.content = ft.Card(
                content=ft.Container(ft.Row(botoes, spacing=4), padding=5), margin=0, elevation=0,
                bgcolor=ft.Colors.SURFACE_CONTAINER, shape=corte_cyber(14, ft.BorderSide(1.5, CYBER_CIANO)))
            self.controle.bgcolor = self.controle.border = None
            self.controle.border_radius = 0  # o arredondado do painel esconderia os cortes
            self.controle.padding = 0
        else:
            self.controle.content = ft.Row(self.botoes, spacing=4)
            self.controle.bgcolor = ft.Colors.SURFACE_CONTAINER_HIGHEST
            self.controle.border = ft.Border.all(1, ft.Colors.OUTLINE_VARIANT)
            self.controle.padding = 6
            self.controle.border_radius = 30

    @property
    def selected_index(self):
        return self._indice

    @selected_index.setter
    def selected_index(self, indice):
        self._indice = indice
        for i, (botao, (_, normal, marcado)) in enumerate(zip(self.botoes, self.ITENS)):
            atual = i == indice
            botao.bgcolor = ft.Colors.SECONDARY_CONTAINER if atual else None
            botao.content.icon = marcado if atual else normal
            botao.content.color = ft.Colors.ON_SECONDARY_CONTAINER if atual else ft.Colors.ON_SURFACE_VARIANT


class Tela(TarefasTela, RecompensasTela, MaisTela, DadosTela, SaudeTela):
    def __init__(self, page: ft.Page, caminho: str):
        self.page = page
        self.caminho = caminho
        self.wifi_config_path = os.path.join(os.path.dirname(caminho), "wifi_config.json")
        self.wifi_config = wifi_cliente.carregar_config(self.wifi_config_path)
        self.atualizacao_config_path = os.path.join(os.path.dirname(caminho), atualizador.ARQUIVO_CONFIG)
        self.atualizacao_config = atualizador.carregar_config(self.atualizacao_config_path)
        self.prefs_path = os.path.join(os.path.dirname(caminho), preferencias.ARQUIVO)
        self.prefs = preferencias.carregar(self.prefs_path)
        self.som = som_app.Som(os.path.dirname(caminho))  # sons ao marcar e ao resgatar (opcional)
        self.som.ligado = bool(self.prefs.get("som"))
        self.ultima_sinc = preferencias.ler_momento(self.prefs.get("ultima_sinc_ok"))  # quando a última sincronização deu certo (guardado entre aberturas)
        self.status_sinc = ""  # motivo da última tentativa que falhou (vazio = tudo certo)
        self.versao_app = VERSAO_APP
        self.aviso_versao = ""  # o PC está com versão diferente deste app? (texto para mostrar; vazio = igual)
        self._pedir_sync = False
        self._alt_sinc = -1  # valor de dados.alteracoes na última tentativa
        self._acordar_laco = None  # laço de eventos e evento que acordam o laço de sincronização (criados dentro dele)
        self._acordar_evento = None
        self._lista_tarefas_viva = None  # a lista de tarefas que está na tela e seus cartões (redesenho parcial)
        self._linhas_antigas, self._linhas_novas = {}, {}
        self.dados = Dados(caminho)
        wifi_cliente.usar_assinatura(os.path.join(os.path.dirname(caminho), "wifi_chave.json"),
                                     self.dados.d.get("dispositivo_id"))
        self.dados.ao_salvar = self._acordar  # salvar uma ação acorda o laço: sincroniza na hora, sem ficar consultando
        self.dados.verificar_resets()
        self.aba = 0
        self.sub = None  # sub-tela dentro de "Mais"
        self._deslocamento_horizontal = 0.0  # distância acumulada do gesto horizontal
        self._animacao_gesto_ativa = False
        self._geracao_animacao_gesto = 0
        self._camadas_gesto = None
        self._aba_gesto_inicio = None
        self._largura_gesto = 1.0
        self.tipo = "diaria"  # filtro principal: Recorrentes / Semanais / Outras
        self.tempos_de_tela = deque(maxlen=60)  # (tela, ms para montar, ms para enviar) das últimas telas
        self._filtros_vivos = None  # os controles dos filtros que estão na tela (reusados ao filtrar pela busca)
        self.busca_aberta = False  # a lupa da aba Tarefas
        self._campo_busca = None  # o campo de busca da aba Tarefas: o mesmo controle a cada redesenho
        self.busca_tarefas = ""  # filtro por nome da aba Tarefas (vazio = todas)
        self.estado_tarefas = "abertas"  # filtro secundário: Em aberto / Concluídas / Futuras
        self.modo_grafico = "Semanas"
        self.cache_imagens = {}  # miniaturas já prontas na memória: (foto, tamanho) -> bytes (None = foto não existe)
        self.campos = {}  # controles do diálogo aberto (usado também pelos testes)

        self.icone = icone_app.TrocaIcone()  # ícone do app (só no APK)
        self.notificador = notificacoes.Notificador(page, ao_tocar=lambda acao: self.ao_tocar_notificacao(acao))  # lembretes do Android (só no APK; senão, fica parado)
        self.seletor = ft.FilePicker()
        page.services.append(self.seletor)
        # No Flet 1.x abrir um endereço é feito pelo serviço UrlLauncher (page.launch_url não existe mais)
        self.lancador = None
        try:
            self.lancador = ft.UrlLauncher()
            page.services.append(self.lancador)
        except Exception:
            logging.warning("Esta versão do Flet não tem o UrlLauncher", exc_info=True)
        self.cabecalho_box = ft.Container()
        self.corpo = ft.Container(expand=True)
        self.nav = BarraInferior(self.mudar_aba)
        page.add(ft.SafeArea(expand=True, content=ft.Column([self.cabecalho_box, self.corpo, self.nav.controle], expand=True, spacing=0)))
        self.render()
        self._avisar_se_atualizou()
        if self.dados.aviso_recuperacao:
            self._mostrar_aviso_recuperacao(self.dados.aviso_recuperacao)
        else:
            self.lembrar_resgate()
            self.conferir_resumo_semana()
        try:
            self.page.on_app_lifecycle_state_change = self._ao_mudar_ciclo
        except Exception:
            logging.warning("Esta versão do Flet não avisa a volta do segundo plano", exc_info=True)
        # atalhos do ícone (segurar o ícone): chegam como rota da página; o widget é alimentado no laço
        self.widget = atalhos_app.Widget()
        try:
            self.page.on_route_change = self._ao_mudar_rota
        except Exception:
            logging.warning("Esta versão do Flet não avisa mudança de rota", exc_info=True)
        rota = getattr(self.page, "route", "") or ""
        if not atalhos_app.conexao_da_rota(rota):  # a Intent traz o endereço inteiro (com o código do QR)
            rota = atalhos_app.endereco_da_abertura() or rota
        acao = atalhos_app.acao_da_rota(rota)
        if acao:
            self.executar_atalho(acao, rota)
        # o PC avisa por Wi-Fi quando é aberto: com o app aberto, sincroniza na hora (sem esperar os 30 s)
        self._escuta_acordar = wifi_cliente.iniciar_escuta_acordar(self.pedir_sincronizacao)
        try:
            self.page.run_task(self._wifi_loop)
        except Exception:
            logging.exception("Não foi possível iniciar a sincronização automática")
        self.retomar_foco()  # um temporizador de foco que estava rodando quando o app fechou

    def _mostrar_aviso_recuperacao(self, texto):
        """O arquivo de dados estava ilegível: avisa em vez de começar vazio em silêncio."""
        dlg = ft.AlertDialog(modal=True, title=ft.Text("Verificação dos dados"), content=ft.Text(texto))

        def ok(e):
            dlg.open = False
            dlg.update()

        dlg.actions = [ft.FilledButton("Entendi", on_click=ok)]
        self.page.show_dialog(dlg)

    def _ao_mudar_ciclo(self, e):
        """Voltou do segundo plano: sincroniza logo (se a versão do Flet avisar). Saiu: troca o ícone, se preciso."""
        estado = str(getattr(e, "state", getattr(e, "data", ""))).lower()
        if "resume" in estado:
            self.pedir_sincronizacao()
            self.lembrar_resgate()
            self.conferir_resumo_semana()
        elif "pause" in estado or "hide" in estado:
            self.aplicar_icone()

    def aplicar_icone(self):
        """Troca o ícone da tela inicial, se a escolha (ou o tema, no automático) pedir outro. Só com o app saindo
        da tela: a troca pode fechar o app em alguns celulares."""
        if self.icone.disponivel:
            self.icone.aplicar(icone_app.desejado(self.prefs))

    def _avisar_se_atualizou(self):
        """Na primeira abertura depois de instalar uma versão nova, confirma que a atualização entrou."""
        anterior = self.prefs.get("versao_vista")
        if anterior == VERSAO_APP:
            return
        self._guardar_pref(versao_vista=VERSAO_APP)
        if anterior:
            self.aviso(f"Atualizado: versão {anterior} → {VERSAO_APP}.")

    def lembrar_resgate(self):
        """À noite, ao abrir (ou voltar ao) app: lembra das tarefas marcadas e não resgatadas, uma vez por dia.
        (Com o app fechado, quem lembra é a notificação opcional: veja notificacoes.py.)"""
        try:
            self.dados.verificar_resets()  # pendências de dias anteriores já entram sozinhas
            texto = preferencias.lembrete_resgate(self.prefs, self.dados.quantas_aguardando_resgate())
            if not texto:
                return
            self._guardar_pref(lembrete_resgate_dia=date.today().isoformat())

            def resgatar(e):
                self.resgatar_todas()

            self.page.show_dialog(ft.SnackBar(ft.Text(texto), duration=8000,
                                              action=ft.SnackBarAction("Resgatar todas", on_click=resgatar)))
        except Exception:
            logging.warning("Não foi possível mostrar o lembrete de resgate", exc_info=True)

    def pedir_sincronizacao(self):
        """Pede uma sincronização já. Pode ser chamada de qualquer thread (o aviso do PC chega por uma)."""
        self._pedir_sync = True
        self._acordar()

    def _acordar(self):
        """Acorda o laço de sincronização, de qualquer thread. Sem laço rodando, não faz nada."""
        laco, evento = self._acordar_laco, self._acordar_evento
        if laco is None or evento is None:
            return
        try:
            laco.call_soon_threadsafe(evento.set)
        except RuntimeError:  # o laço de eventos já foi fechado (app encerrando)
            pass

    @staticmethod
    def _segundos_ate_a_virada():
        agora = datetime.now()
        meia_noite = datetime.combine(date.today() + timedelta(days=1), hora.min)
        return (meia_noite - agora).total_seconds() + 1

    async def _wifi_loop(self):
        """Sincroniza ao abrir o app, logo depois de uma alteração, ao voltar do segundo plano e a cada 30 s.
        O laço DORME até haver motivo (alteração salva, pedido de sincronização, fim do prazo ou virada do dia), em
        vez de acordar a cada 3 s para conferir: poupa bateria e processador."""
        laco = asyncio.get_running_loop()
        self._acordar_laco = laco
        self._acordar_evento = evento = asyncio.Event()
        ultimo = -wifi_cliente.INTERVALO
        falhas = 0  # tentativas seguidas sem sucesso: o intervalo cresce (30 s, 60 s, 2 min, 5 min) para poupar bateria
        while True:
            evento.clear()
            # Mantém a virada do dia ativa mesmo sem interação na interface.
            self.dados.verificar_resets()
            try:
                self.dados.backup_diario()  # uma cópia completa por dia; depois da primeira, só confere o dia
            except Exception:
                logging.exception("Falha ao guardar a cópia diária dos dados")
            await self.atualizar_lembretes()  # refaz a agenda só se o que falta mudou (barato quando não mudou)
            self.widget.publicar(self.dados)  # widget da tela inicial (só grava se os textos mudaram)
            alterou = self.dados.alteracoes != self._alt_sinc
            espera = min(300, wifi_cliente.INTERVALO * (2 ** min(falhas, 4))) if falhas else wifi_cliente.INTERVALO
            if self._pedir_sync or (alterou and not falhas) or laco.time() - ultimo >= espera:
                self._pedir_sync = False
                cfg = wifi_cliente.carregar_config(self.wifi_config_path)
                if cfg.get("ativa", True) and cfg.get("token"):
                    deu_certo, _ = await self.sincronizar_uma_vez(cfg.get("ip", ""), cfg["token"])
                    falhas = 0 if deu_certo else falhas + 1
                self._alt_sinc = self.dados.alteracoes
                ultimo = laco.time()
                espera = min(300, wifi_cliente.INTERVALO * (2 ** min(falhas, 4))) if falhas else wifi_cliente.INTERVALO
            # Dorme até o próximo motivo: o prazo da próxima sincronização (no máximo 30 s, para a configuração
            # nova valer logo) ou a virada do dia, o que vier primeiro; uma alteração ou um pedido acordam antes.
            prazo = min(wifi_cliente.INTERVALO, max(1.0, ultimo + espera - laco.time()), self._segundos_ate_a_virada())
            try:
                await asyncio.wait_for(evento.wait(), timeout=max(1.0, prazo))
            except asyncio.TimeoutError:
                pass

    def _ao_mudar_rota(self, e):
        rota = getattr(e, "route", None) or getattr(self.page, "route", "")
        acao = atalhos_app.acao_da_rota(rota)
        if acao == atalhos_app.CONECTAR and not atalhos_app.conexao_da_rota(rota):
            rota = atalhos_app.endereco_da_abertura() or rota
        if acao:
            self.executar_atalho(acao, rota)

    def conectar_pelo_qr(self, rota):
        """O QR code do PC (Configurações > Mostrar QR code) abriu o app: guarda o código e o IP e sincroniza."""
        cfg = atalhos_app.conexao_da_rota(rota)
        if not cfg:
            self.aviso("Esse QR code não trouxe um código de pareamento válido. Digite o código em Mais > Dados e "
                       "sincronização.")
            return False
        self.wifi_config = {"ip": cfg["ip"], "token": cfg["token"], "ativa": True}
        wifi_cliente.salvar_config(self.wifi_config_path, self.wifi_config)
        self.sub, self.aba = "dados", 3
        self.render()
        self.pedir_sincronizacao()
        self.aviso("Conectado ao PC pelo QR code. Sincronizando…")
        return True

    def executar_atalho(self, acao, rota=None):
        """Atalho do ícone (nova tarefa, resgatar tudo, sincronizar) ou o QR code do PC (conectar)."""
        try:
            self.page.route = "/"  # o mesmo atalho de novo (com o app aberto) volta a ser uma mudança de rota
        except Exception:
            logging.debug("Não consegui limpar a rota", exc_info=True)
        if acao == "nova":
            self.sub, self.aba = None, 0
            self.render()
            self.dialogo_tarefa()
        elif acao == "resgatar":
            self.sub, self.aba = None, 0
            if self.dados.quantas_aguardando_resgate():
                ok, msg = self.dados.resgatar_todas()
                if ok:
                    self.som.tocar("resgatar")
                self._esquecer_linha()
                self.render()
                self.aviso(msg or "Pontos resgatados.")
            else:
                self.render()
                self.aviso("Nenhuma tarefa aguardando resgate.")
        elif acao == atalhos_app.CONECTAR:
            self.conectar_pelo_qr(rota)
        elif acao == "sincronizar":
            if self.wifi_config.get("token"):
                self.pedir_sincronizacao()
                self.aviso("Sincronizando com o PC…")
            else:
                self.aviso("A sincronização com o PC não está ligada (Mais > Dados e sincronização).")

    def ao_tocar_notificacao(self, acao):
        """Botão "Resgatar tudo" da notificação: o app abre e os pontos entram."""
        if acao != "resgatar":
            return
        if self.dados.quantas_aguardando_resgate():
            ok, msg = self.dados.resgatar_todas()
            self._esquecer_linha()
            self.render()
            self.aviso(msg or "Pontos resgatados.")

    async def atualizar_lembretes(self):
        """Agenda os lembretes dos próximos dias (ou cancela todos, se estiverem desligados)."""
        if not self.notificador.disponivel:
            return
        planos = []
        if self.prefs.get("notificacoes"):
            hora = self.prefs.get("hora_notificacao", notificacoes.HORA_PADRAO)
            planos = (notificacoes.planejar(self.dados, hora=hora) + notificacoes.planejar_tarefas(self.dados)
                      + notificacoes.plano_foco(self.prefs.get("foco")))
        await self.notificador.reagendar(planos)

    async def sincronizar_uma_vez(self, ip, token):
        """Uma tentativa de sincronização; guarda o resultado para mostrar na tela. Retorna (deu_certo, mensagem)."""
        try:
            mudou = await wifi_cliente.tentar_sincronizar(self, ip, token)
        except Exception as erro:
            self.status_sinc = wifi_cliente.descrever_erro(erro)
            return False, self.status_sinc
        self.ultima_sinc = datetime.now()
        self._guardar_pref(ultima_sinc_ok=self.ultima_sinc.isoformat(timespec="seconds"))
        self.status_sinc = ""
        if mudou and not self.sub:  # chegou algo novo (dados ou fotos): redesenha a tela atual
            self.render()
        return True, ""

    async def abrir_endereco(self, url):
        """Abre o endereço no navegador do celular (o download do APK começa de lá). Pede o navegador de verdade
        (Chrome), e não a janelinha interna do app, onde o download do APK chega a 100% e nunca termina."""
        if self.lancador is not None:
            modo = getattr(ft, "LaunchMode", None)
            if modo is not None:
                aberto = self.lancador.launch_url(url, mode=modo.EXTERNAL_APPLICATION)
            else:
                aberto = self.lancador.launch_url(url)
        else:
            aberto = self.page.launch_url(url)  # Flet antigo
        if asyncio.iscoroutine(aberto):
            await aberto

    def _guardar_pref(self, **valores):
        self.prefs.update(valores)
        try:
            preferencias.salvar(self.prefs_path, self.prefs)
        except OSError:
            logging.warning("Não foi possível guardar as preferências do celular", exc_info=True)

    def aviso_sinc_parada(self):
        """Texto discreto para o cabeçalho quando a sincronização está parada há dias (só se ela estiver ligada)."""
        if not self.wifi_config.get("token") or not self.wifi_config.get("ativa", True):
            return ""
        return preferencias.aviso_sinc_parada(self.ultima_sinc)

    def resumo_sinc(self):
        if not self.wifi_config.get("token"):
            return "Toque para ligar a sincronização com o PC"
        if self.ultima_sinc:
            quando = self.ultima_sinc
            dia = "hoje" if quando.date() == datetime.now().date() else quando.strftime("%d/%m")
            texto = f"Última sincronização: {dia} {quando:%H:%M}"
        else:
            texto = "Ainda não sincronizou"
        if self.status_sinc:
            texto = f"{texto} · {self.status_sinc}"
        return f"{texto} · atenção: {self.aviso_versao}" if self.aviso_versao else texto

    # ------------------------------------------------------------------ geral
    @property
    def tema(self):
        return self.dados.d["config"]["tema"]

    def aplicar_tema(self):
        definir_tamanho_texto(self.prefs.get("tamanho_texto", "normal"))
        self._aplicar_tema_cores()
        estilos = tema_de_texto()
        if estilos is not None:
            for tema in {id(t): t for t in (self.page.theme, self.page.dark_theme) if t is not None}.values():
                try:
                    tema.text_theme = estilos
                except Exception:
                    logging.debug("Este Flet não aceita o tamanho do texto no tema", exc_info=True)

    def _aplicar_tema_cores(self):
        # Em outubro, o tema de Halloween é automático e não modifica a preferência
        # normal do usuário. Em novembro, a aparência configurada volta a valer.
        definir_halloween_permitido(self.tema.get("halloween", True))
        definir_cyberpunk(self.tema.get("estilo") == "cyberpunk")
        if self.tema.get("estilo") == "cyberpunk":  # sempre escuro, com as cores próprias (ignora cor e fundo)
            try:
                tema = ft.Theme(color_scheme_seed=CYBER_AMARELO, color_scheme=ft.ColorScheme(**CYBER_ESQUEMA),
                                **self._cantos_cortados())
            except (TypeError, ValueError, AttributeError):
                logging.warning("Este Flet não aceita o esquema de cores do tema Cyberpunk", exc_info=True)
                tema = ft.Theme(color_scheme_seed=CYBER_AMARELO)
            self.page.theme = self.page.dark_theme = tema
            self.page.theme_mode = ft.ThemeMode.DARK
            self.page.bgcolor = CYBER_FUNDO
            return
        halloween = halloween_ativo()
        cor = HALLOWEEN_COR if halloween else self.tema["cor"]
        self.page.theme = ft.Theme(color_scheme_seed=cor)
        self.page.theme_mode = ft.ThemeMode.DARK if halloween else TEMAS.get(
            self.tema["modo"], ft.ThemeMode.DARK
        )
        self.page.dark_theme, self.page.bgcolor = self._tema_escuro(cor, halloween)

    @staticmethod
    def _cantos_cortados():
        """Botões, chips, diálogos e avisos com os cantos cortados em diagonal, como nas telas do Cyberpunk 2077."""
        def corte(r=CYBER_CANTO):
            return corte_cyber(r)
        estilo = ft.ButtonStyle(shape=corte(8))
        return dict(
            filled_button_theme=ft.FilledButtonTheme(style=estilo),
            outlined_button_theme=ft.OutlinedButtonTheme(style=estilo),
            text_button_theme=ft.TextButtonTheme(style=estilo),
            button_theme=ft.ButtonTheme(style=estilo),
            segmented_button_theme=ft.SegmentedButtonTheme(style=estilo),
            chip_theme=ft.ChipTheme(shape=corte(6)),
            # sem isto o trilho das barras usa o amarelo do "selecionado" e uma barra vazia parece cheia
            progress_indicator_theme=ft.ProgressIndicatorTheme(linear_track_color="#2B2B40"),
            floating_action_button_theme=ft.FloatingActionButtonTheme(shape=corte(16), bgcolor=CYBER_AMARELO,
                                                                     foreground_color=CYBER_FUNDO),
            dialog_theme=ft.DialogTheme(shape=corte(16)),
            snackbar_theme=ft.SnackBarTheme(shape=corte(8)),
            popup_menu_theme=ft.PopupMenuTheme(shape=corte(8)),
            card_theme=ft.CardTheme(shape=corte()),
        )

    def _tema_escuro(self, cor, halloween):
        """Tema do modo escuro e fundo da página. O fundo escolhido (Ônix, Meia-noite...) só vale no modo escuro, e
        fica de fora no tema de Halloween (que tem o seu). Se o Flet instalado não aceitar o esquema de cores, o
        fundo escolhido cai para a cor de fundo da página, que existe em qualquer versão."""
        if halloween:
            return ft.Theme(color_scheme_seed=cor), HALLOWEEN_FUNDO
        cores = fundos.esquema(self.tema.get("fundo"))
        if not cores:
            return ft.Theme(color_scheme_seed=cor), None
        try:
            # o "surface" do esquema não chega ao fundo da tela: sem o scaffold_bgcolor ela fica azulada pela cor de destaque
            return ft.Theme(color_scheme_seed=cor, color_scheme=ft.ColorScheme(**cores),
                            scaffold_bgcolor=cores["surface"]), None
        except (TypeError, ValueError, AttributeError):
            logging.warning("Este Flet não aceita o esquema de cores do fundo; usando só a cor de fundo", exc_info=True)
            escuro = self.page.theme_mode == ft.ThemeMode.DARK
            return ft.Theme(color_scheme_seed=cor), (cores["surface"] if escuro else None)

    def _conteudo_aba_principal(self):
        """Cria a aba atual com reconhecimento horizontal leve e responsivo."""
        corpo = [self.v_tarefas, self.v_recompensas, self.v_stats, self.v_mais, self.v_saude][self.aba]()
        atual = self.corpo.content
        if getattr(atual, "content", None) is corpo:
            return atual  # redesenho parcial: a lista que já está na tela foi só atualizada; o detector continua o mesmo
        return ft.GestureDetector(
            content=corpo,
            # Intervalo curto para reconhecer o arraste sem a sensação de atraso,
            # evitando também enviar atualizações redundantes em excesso.
            drag_interval=8,
            on_horizontal_drag_start=self._iniciar_deslize,
            on_horizontal_drag_update=self._atualizar_deslize,
            on_horizontal_drag_end=self._finalizar_deslize,
        )

    def render(self):
        # Uma interação normal durante a animação (ex.: tocar na barra inferior)
        # cancela a transição em curso para que ela não restaure uma tela antiga.
        if self._animacao_gesto_ativa:
            self._animacao_gesto_ativa = False
            self._geracao_animacao_gesto += 1
        inicio = time.perf_counter()
        self.dados.verificar_resets()
        self.aplicar_tema()
        self.nav.vestir(cyberpunk_ativo())
        cabecalho = self.v_cabecalho(so_aviso=not self.sub and self.aba == 3)  # em "Mais", sem o cartão de pontos
        if not self.sub and self.aba not in ORDEM_NAV:  # aberta por "Mais": barra com o botão de voltar
            cabecalho = ft.Column([cabecalho, ft.Row([
                ft.IconButton(icon=ft.Icons.ARROW_BACK, tooltip="Voltar", key="voltar_mais",
                              on_click=lambda e: self.ir_aba(3)),
                txt("Recompensas" if self.aba == 1 else "Estatísticas", 18, True)], spacing=4)], spacing=0, tight=True)
        self.cabecalho_box.content = cabecalho
        if self.sub:
            corpo = {"historico": self.v_historico, "config": self.v_config, "dados": self.v_dados,
                     "atualizando": self.v_atualizando}[self.sub]()
            # Subtelas de Configurações/Histórico não participam da navegação por gestos.
            self.corpo.content = corpo
        else:
            self.corpo.content = self._conteudo_aba_principal()
        self.nav.selected_index = ORDEM_NAV.index(self.aba if self.aba in ORDEM_NAV else 3)
        botao = self.fab()
        if botao:
            botao.margin = ft.Margin(left=0, top=0, right=0, bottom=ALTURA_BARRA)  # o "+" fica acima da barra
        self.page.floating_action_button = botao
        montado = time.perf_counter()
        self.page.update()
        # quanto custou montar a tela (Python) e mandá-la ao aparelho (Flet): aparece em Dados e sincronização
        nome = self.sub or ("tarefas", "recompensas", "stats", "mais", "saude")[self.aba]
        self.tempos_de_tela.append((nome, (montado - inicio) * 1000, (time.perf_counter() - montado) * 1000))

    def mudar_aba(self, indice):
        self.aba = ORDEM_NAV[indice]
        self.sub = None
        self.render()

    def _iniciar_deslize(self, e):
        """Prepara as duas páginas para que o conteúdo acompanhe o dedo em tempo real."""
        if self.sub or self.aba not in ORDEM_NAV or self._animacao_gesto_ativa or self._camadas_gesto:
            return
        self._deslocamento_horizontal = 0.0
        self._aba_gesto_inicio = self.aba
        largura = getattr(self.page, "width", None) or 360
        try:
            self._largura_gesto = max(float(largura), 1.0)
        except (TypeError, ValueError):
            self._largura_gesto = 360.0
        atual = self._conteudo_aba_sem_gesto(self.aba)
        self._camada_atual_gesto = ft.Container(content=atual, offset=ft.Offset(0, 0))
        self._camada_vizinha_gesto = None
        self._indice_vizinho_gesto = None
        # A página vizinha é criada quando a direção do gesto for conhecida.
        detector = self.corpo.content
        if isinstance(detector, ft.GestureDetector):
            detector.content = self._camada_atual_gesto
            self.page.update()

    def _conteudo_aba_sem_gesto(self, indice):
        if indice == 0:  # nas camadas do deslize a lista é sempre nova (um mesmo controle não pode estar em dois lugares)
            return self.v_tarefas(reutilizar=False)
        return [self.v_tarefas, self.v_recompensas, self.v_stats, self.v_mais, self.v_saude][indice]()

    def _preparar_vizinha_gesto(self, direcao):
        if self._camada_vizinha_gesto is not None:
            return
        posicao = ORDEM_NAV.index(self._aba_gesto_inicio) + (1 if direcao < 0 else -1)
        if not 0 <= posicao < len(ORDEM_NAV):
            return
        indice = ORDEM_NAV[posicao]
        self._indice_vizinho_gesto = indice
        pagina = self._conteudo_aba_sem_gesto(indice)
        # Ao arrastar para a esquerda, a próxima tela entra pela direita; e vice-versa.
        inicio = 1 if direcao < 0 else -1
        self._camada_vizinha_gesto = ft.Container(content=pagina, offset=ft.Offset(inicio, 0))
        self._camadas_gesto = ft.Stack(
            controls=[self._camada_atual_gesto, self._camada_vizinha_gesto],
            expand=True,
            clip_behavior=ft.ClipBehavior.HARD_EDGE,
        )
        detector = self.corpo.content
        if isinstance(detector, ft.GestureDetector):
            detector.content = self._camadas_gesto
            self.page.update()

    def _atualizar_deslize(self, e):
        """Move a tela atual e revela a próxima proporcionalmente ao movimento do dedo."""
        if self._animacao_gesto_ativa or self._aba_gesto_inicio is None:
            return
        delta = getattr(e, "primary_delta", None)
        if delta is None:
            delta = getattr(e, "delta_x", 0.0)
        try:
            delta = float(delta or 0.0)
        except (TypeError, ValueError):
            delta = 0.0
        self._deslocamento_horizontal += delta
        total = self._deslocamento_horizontal
        if abs(total) < 2:
            return
        direcao = -1 if total < 0 else 1
        self._preparar_vizinha_gesto(direcao)
        if self._camada_vizinha_gesto is None:
            # Nas extremidades, não há aba vizinha para revelar.
            self._camada_atual_gesto.offset = ft.Offset(max(-0.08, min(0.08, total / self._largura_gesto * 0.15)), 0)
        else:
            fracao = max(-1.0, min(1.0, total / self._largura_gesto))
            inicio_vizinha = 1 if direcao < 0 else -1
            self._camada_atual_gesto.offset = ft.Offset(fracao, 0)
            self._camada_vizinha_gesto.offset = ft.Offset(inicio_vizinha + fracao, 0)
        self.page.update()

    def _finalizar_deslize(self, e):
        """Completa a transição ou retorna suavemente à aba original."""
        total = self._deslocamento_horizontal
        self._deslocamento_horizontal = 0.0
        inicio = self._aba_gesto_inicio
        self._aba_gesto_inicio = None
        if self.sub or self._animacao_gesto_ativa or inicio is None:
            self._limpar_estado_gesto()
            return
        velocidade = getattr(e, "primary_velocity", None)
        if velocidade is None:
            vetor = getattr(e, "velocity", None)
            velocidade = getattr(vetor, "x", 0.0) if vetor is not None else 0.0
        try:
            velocidade = float(velocidade or 0.0)
        except (TypeError, ValueError):
            velocidade = 0.0
        direcao = -1 if total < 0 else 1
        trocar = self._camada_vizinha_gesto is not None and (
            abs(total) >= max(42, self._largura_gesto * 0.22) or
            (abs(total) >= 12 and abs(velocidade) >= 380 and (velocidade < 0) == (direcao < 0))
        )
        if self._camada_vizinha_gesto is None:
            self.render()
            return
        animacao = ft.Animation(240, ft.AnimationCurve.EASE_OUT_CUBIC)
        self._camada_atual_gesto.animate_offset = animacao
        self._camada_vizinha_gesto.animate_offset = animacao
        if trocar:
            direcao_real = -1 if ORDEM_NAV.index(self._indice_vizinho_gesto) > ORDEM_NAV.index(inicio) else 1
            self._camada_atual_gesto.offset = ft.Offset(-direcao_real, 0)
            self._camada_vizinha_gesto.offset = ft.Offset(0, 0)
            self.aba = self._indice_vizinho_gesto
        else:
            self._camada_atual_gesto.offset = ft.Offset(0, 0)
            self._camada_vizinha_gesto.offset = ft.Offset(1 if direcao < 0 else -1, 0)
        self._animacao_gesto_ativa = True
        self._geracao_animacao_gesto += 1
        geracao = self._geracao_animacao_gesto
        self.page.update()
        self.page.run_task(self._encerrar_gesto_continuo, geracao)

    async def _encerrar_gesto_continuo(self, geracao):
        await asyncio.sleep(0.29)
        if geracao != self._geracao_animacao_gesto:
            return
        self._animacao_gesto_ativa = False
        self._limpar_estado_gesto()
        self.render()

    def _limpar_estado_gesto(self):
        self._camadas_gesto = None
        self._camada_atual_gesto = None
        self._camada_vizinha_gesto = None
        self._indice_vizinho_gesto = None
        self._aba_gesto_inicio = None

    def ir_aba(self, aba):
        self.sub, self.aba = None, aba
        self.render()

    def ir(self, sub):
        self.sub = sub
        self.render()

    def aviso(self, texto):
        self.page.show_dialog(ft.SnackBar(ft.Text(texto), duration=3500))

    def fab(self):
        if self.sub or self.aba not in (0, 1):
            return None
        return ft.FloatingActionButton(
            icon=ft.Icons.ADD, key="adicionar", tooltip="Nova tarefa" if self.aba == 0 else "Nova recompensa",
            on_click=(lambda e: self.dialogo_tarefa()) if self.aba == 0 else (lambda e: self.dialogo_recompensa()),
        )

    def dialogo(self, titulo, conteudo, ao_salvar, texto_ok="Salvar"):
        """Abre uma janela com Cancelar/Salvar. Fecha a própria janela (e não 'a última aberta': o aviso
        mostrado por uma ação também é um diálogo e ficaria no lugar dela)."""
        def fechar():
            dlg.open = False
            dlg.update()

        def cancelar(e):
            fechar()

        def confirmar(e):
            if ao_salvar() is not False:
                fechar()
                self.render()

        dlg = ft.AlertDialog(
            modal=True, scrollable=True, title=ft.Text(titulo), content=conteudo,
            actions=[ft.TextButton("Cancelar", on_click=cancelar, key="cancelar"),
                     ft.FilledButton(texto_ok, on_click=confirmar, key="salvar")],
        )
        self.page.show_dialog(dlg)

    def _caminho_miniatura(self, rel, limite, origem):
        """Onde fica a miniatura em disco. O nome leva o tamanho e a data do arquivo original: foto trocada = miniatura nova."""
        st = os.stat(origem)
        radical = hashlib.sha1(rel.encode("utf-8")).hexdigest()[:16]
        pasta = os.path.join(self.dados.pasta, "miniaturas")
        return pasta, radical, os.path.join(pasta, f"{radical}-{limite}-{st.st_mtime_ns}-{st.st_size}.img")

    def _gerar_miniatura(self, bruto, limite):
        """Reduz a foto para caber em limite x limite. Sem a biblioteca de imagens, devolve a foto como está."""
        from PIL import Image
        with Image.open(io.BytesIO(bruto)) as original:
            if original.format == "JPEG":
                original.draft("RGB", (limite * 2, limite * 2))  # o JPEG já é decodificado em tamanho reduzido (bem mais rápido)
            original.thumbnail((limite, limite), Image.Resampling.LANCZOS)
            buffer = io.BytesIO()
            formato = "PNG" if original.mode in ("RGBA", "LA") else "JPEG"
            if formato == "JPEG" and original.mode not in ("RGB", "L"):
                original = original.convert("RGB")
            original.save(buffer, format=formato, optimize=True)
            return buffer.getvalue()

    def _miniatura(self, rel, limite):
        """Bytes da miniatura (ou None se a foto não existe). Primeiro a memória, depois o disco; só gera a miniatura
        uma vez (fica guardada em disco, também para as próximas aberturas do app) e não mantém a foto original na memória."""
        chave = (rel, limite)
        if chave in self.cache_imagens:
            return self.cache_imagens[chave]
        origem = self.dados.caminho_imagem(rel)
        try:
            pasta, radical, destino = self._caminho_miniatura(rel, limite, origem)
        except OSError:
            self.cache_imagens[chave] = None
            return None
        try:
            with open(destino, "rb") as f:
                pronta = f.read()
            if pronta:
                self.cache_imagens[chave] = pronta
                return pronta
        except OSError:
            pass
        try:
            with open(origem, "rb") as f:
                bruto = f.read()
        except OSError:
            self.cache_imagens[chave] = None
            return None
        try:
            pronta = self._gerar_miniatura(bruto, limite)
        except Exception:
            # Se uma imagem não puder ser processada, mostra o arquivo original (sem guardar miniatura em disco).
            self.cache_imagens[chave] = bruto
            return bruto
        try:
            os.makedirs(pasta, exist_ok=True)
            for antigo in os.listdir(pasta):  # miniaturas velhas desta mesma foto e tamanho
                if antigo.startswith(f"{radical}-{limite}-") and os.path.join(pasta, antigo) != destino:
                    try:
                        os.remove(os.path.join(pasta, antigo))
                    except OSError:
                        pass
            tmp = destino + ".tmp"
            with open(tmp, "wb") as f:
                f.write(pronta)
            os.replace(tmp, destino)
        except OSError:
            logging.warning("Não foi possível guardar a miniatura de %s", rel, exc_info=True)
        self.cache_imagens[chave] = pronta
        return pronta

    def imagem_arquivo(self, rel, largura=None, altura=None, apagado=False):
        """Mostra a foto em miniatura (os cartões nunca exibem o tamanho original): menos decodificação ao abrir a aba."""
        if not rel:
            return None
        limite = 320 if (largura is None or largura > 96 or (altura or 0) > 96) else 160
        dados = self._miniatura(rel, limite)
        if dados is None:
            return None
        return ft.Image(
            src=dados,
            width=largura,
            height=altura,
            fit=ft.BoxFit.CONTAIN,
            border_radius=ft.BorderRadius.all(8),
            opacity=0.45 if apagado else 1.0,
        )
