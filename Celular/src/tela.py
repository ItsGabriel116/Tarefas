"""Lista de tarefas para celular (Flet) - telas.

As regras (pontos, sequência, recompensas, estatísticas, sincronização) vêm de dados.py e sync.py, os mesmos
arquivos do programa do PC. Aqui fica só a interface.
"""
import json
import logging
import os
import asyncio
import io
from datetime import date, datetime

import flet as ft

import atualizador
import backups
import pacote
import wifi_cliente
from dados import (
    CORES, DIAS_CURTOS, DIAS_SEMANA, DIFICULDADES, MODOS, ORDENACOES, TIPOS, Dados,
    UNIDADES, chave_nome, custo_por_preco, fmt_data_br, fmt_num, fmt_reais, intervalo_valido, limite_valido, parse_data_br,
    parse_reais, resumo_recorrencia, texto_proxima, texto_progresso,
)

VERSAO_APP = "0.9.4"
TEMAS = {"dark": ft.ThemeMode.DARK, "light": ft.ThemeMode.LIGHT, "system": ft.ThemeMode.SYSTEM}

# Tema sazonal exclusivo da interface móvel. Não altera a configuração persistida
# nem os dados compartilhados com a versão para PC.
HALLOWEEN_MES = 10
HALLOWEEN_COR = "#7B2CBF"
HALLOWEEN_FUNDO = "#100B18"


def caminho_dados():
    """Pasta de dados do app: no Android é o armazenamento privado do app; no PC, uma pasta ao lado."""
    base = os.environ.get("LT_DADOS") or os.environ.get("FLET_APP_STORAGE_DATA") or os.path.join(
        os.path.dirname(os.path.abspath(__file__)), "dados_celular"
    )
    os.makedirs(base, exist_ok=True)
    return os.path.join(base, "dados.json")


def chave_por_rotulo(mapa, rotulo):
    return next((k for k, v in mapa.items() if v == rotulo), None)


def txt(valor, tam=14, negrito=False, cor=None, **kw):
    return ft.Text(str(valor), size=tam, weight=ft.FontWeight.BOLD if negrito else None, color=cor, **kw)


_HALLOWEEN_PERMITIDO = True  # preferência deste aparelho (Configurações > Aparência); atualizada em aplicar_tema


def halloween_ativo():
    return _HALLOWEEN_PERMITIDO and date.today().month == HALLOWEEN_MES


def moeda(tam=16):
    # No tema sazonal, os pontos ganham um ícone de abóbora; fora de outubro,
    # mantém-se a moeda original do app.
    if halloween_ativo():
        return ft.Text("🎃", size=tam, tooltip="Pontos")
    return ft.Image(src="moeda.png", width=tam, height=tam)


def etiqueta(*itens, tam=12):
    """Etiqueta com borda fina e cantos arredondados (como no programa do PC)."""
    return ft.Container(
        content=ft.Row(list(itens), spacing=4, tight=True, vertical_alignment=ft.CrossAxisAlignment.CENTER),
        border=ft.Border.all(1, ft.Colors.OUTLINE),
        border_radius=8,
        padding=ft.Padding.symmetric(horizontal=8, vertical=2),
    )


class Tela:
    def __init__(self, page: ft.Page, caminho: str):
        self.page = page
        self.caminho = caminho
        self.wifi_config_path = os.path.join(os.path.dirname(caminho), "wifi_config.json")
        self.wifi_config = wifi_cliente.carregar_config(self.wifi_config_path)
        self.atualizacao_config_path = os.path.join(os.path.dirname(caminho), atualizador.ARQUIVO_CONFIG)
        self.atualizacao_config = atualizador.carregar_config(self.atualizacao_config_path)
        self._wifi_em_execucao = False
        self.ultima_sinc = None  # quando a última sincronização deu certo
        self.status_sinc = ""  # motivo da última tentativa que falhou (vazio = tudo certo)
        self.versao_app = VERSAO_APP
        self.aviso_versao = ""  # o PC está com versão diferente deste app? (texto para mostrar; vazio = igual)
        self._pedir_sync = False
        self._alt_sinc = -1  # valor de dados.alteracoes na última tentativa
        self.dados = Dados(caminho)
        self.dados.verificar_resets()
        self.aba = 0
        self.sub = None  # sub-tela dentro de "Mais"
        self._deslocamento_horizontal = 0.0  # distância acumulada do gesto horizontal
        self._animacao_gesto_ativa = False
        self._geracao_animacao_gesto = 0
        self._camadas_gesto = None
        self._aba_gesto_inicio = None
        self._largura_gesto = 1.0
        self.tipo = "diaria"  # filtro secundário: Recorrentes / Semanais / Outras
        self.estado_tarefas = "abertas"  # filtro principal: Em aberto / Concluídas / Futuras
        self.modo_grafico = "Semanas"
        self.cache_imagens = {}
        self.cache_miniaturas = {}
        self.campos = {}  # controles do diálogo aberto (usado também pelos testes)

        self.seletor = ft.FilePicker()
        page.services.append(self.seletor)
        self.cabecalho_box = ft.Container()
        self.corpo = ft.Container(expand=True)
        self.nav = ft.NavigationBar(
            on_change=self.mudar_aba,
            destinations=[
                ft.NavigationBarDestination(icon=ft.Icons.CHECK_BOX_OUTLINED, selected_icon=ft.Icons.CHECK_BOX, label="Tarefas"),
                ft.NavigationBarDestination(icon=ft.Icons.CARD_GIFTCARD_OUTLINED, selected_icon=ft.Icons.CARD_GIFTCARD, label="Recompensas"),
                ft.NavigationBarDestination(icon=ft.Icons.INSIGHTS, label="Estatísticas"),
                ft.NavigationBarDestination(icon=ft.Icons.MENU, label="Mais"),
            ],
        )
        page.navigation_bar = self.nav
        page.add(ft.SafeArea(expand=True, content=ft.Column([self.cabecalho_box, self.corpo], expand=True, spacing=0)))
        self.render()
        if self.dados.aviso_recuperacao:
            self._mostrar_aviso_recuperacao(self.dados.aviso_recuperacao)
        try:
            self.page.on_app_lifecycle_state_change = self._ao_mudar_ciclo
        except Exception:
            logging.warning("Esta versão do Flet não avisa a volta do segundo plano", exc_info=True)
        # o PC avisa por Wi-Fi quando é aberto: com o app aberto, sincroniza na hora (sem esperar os 30 s)
        self._escuta_acordar = wifi_cliente.iniciar_escuta_acordar(lambda: setattr(self, "_pedir_sync", True))
        try:
            self.page.run_task(self._wifi_loop)
        except Exception:
            logging.exception("Não foi possível iniciar a sincronização automática")

    def _mostrar_aviso_recuperacao(self, texto):
        """O arquivo de dados estava ilegível: avisa em vez de começar vazio em silêncio."""
        dlg = ft.AlertDialog(modal=True, title=ft.Text("Verificação dos dados"), content=ft.Text(texto))

        def ok(e):
            dlg.open = False
            dlg.update()

        dlg.actions = [ft.FilledButton("Entendi", on_click=ok)]
        self.page.show_dialog(dlg)

    def _ao_mudar_ciclo(self, e):
        """Voltou do segundo plano: sincroniza logo (se a versão do Flet avisar)."""
        if "resume" in str(getattr(e, "state", getattr(e, "data", ""))).lower():
            self._pedir_sync = True

    async def _wifi_loop(self):
        """Sincroniza ao abrir o app, logo depois de uma alteração, ao voltar do segundo plano e a cada 30 s."""
        laco = asyncio.get_running_loop()
        ultimo = -wifi_cliente.INTERVALO
        falhas = 0  # tentativas seguidas sem sucesso: o intervalo cresce (30 s, 60 s, 2 min, 5 min) para poupar bateria
        while True:
            # Mantém a virada do dia ativa mesmo sem interação na interface.
            self.dados.verificar_resets()
            try:
                self.dados.backup_diario()  # uma cópia completa por dia; depois da primeira, só confere o dia
            except Exception:
                logging.exception("Falha ao guardar a cópia diária dos dados")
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
            await asyncio.sleep(3)

    async def sincronizar_uma_vez(self, ip, token):
        """Uma tentativa de sincronização; guarda o resultado para mostrar na tela. Retorna (deu_certo, mensagem)."""
        try:
            mudou = await wifi_cliente.tentar_sincronizar(self, ip, token)
        except Exception as erro:
            self.status_sinc = wifi_cliente.descrever_erro(erro)
            return False, self.status_sinc
        self.ultima_sinc = datetime.now()
        self.status_sinc = ""
        if mudou and not self.sub:  # chegou algo novo (dados ou fotos): redesenha a tela atual
            self.render()
        return True, ""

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
        # Em outubro, o tema de Halloween é automático e não modifica a preferência
        # normal do usuário. Em novembro, a aparência configurada volta a valer.
        global _HALLOWEEN_PERMITIDO
        _HALLOWEEN_PERMITIDO = bool(self.tema.get("halloween", True))
        halloween = halloween_ativo()
        cor = HALLOWEEN_COR if halloween else self.tema["cor"]
        self.page.theme = ft.Theme(color_scheme_seed=cor)
        self.page.dark_theme = ft.Theme(color_scheme_seed=cor)
        self.page.theme_mode = ft.ThemeMode.DARK if halloween else TEMAS.get(
            self.tema["modo"], ft.ThemeMode.DARK
        )
        self.page.bgcolor = HALLOWEEN_FUNDO if halloween else None

    def _conteudo_aba_principal(self):
        """Cria a aba atual com reconhecimento horizontal leve e responsivo."""
        corpo = [self.v_tarefas, self.v_recompensas, self.v_stats, self.v_mais][self.aba]()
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
        self.dados.verificar_resets()
        self.aplicar_tema()
        self.cabecalho_box.content = self.v_cabecalho()
        if self.sub:
            corpo = {"historico": self.v_historico, "config": self.v_config, "dados": self.v_dados}[self.sub]()
            # Subtelas de Configurações/Histórico não participam da navegação por gestos.
            self.corpo.content = corpo
        else:
            self.corpo.content = self._conteudo_aba_principal()
        self.nav.selected_index = self.aba
        self.page.floating_action_button = self.fab()
        self.page.update()

    def mudar_aba(self, e):
        self.aba = int(e.control.selected_index)
        self.sub = None
        self.render()

    def _pagina_por_indice(self, indice):
        """Cria o conteúdo de uma aba vizinha sem alterar a aba selecionada."""
        criadores = [self.v_tarefas, self.v_recompensas, self.v_stats, self.v_mais]
        return criadores[indice]()

    def _iniciar_deslize(self, e):
        """Prepara as duas páginas para que o conteúdo acompanhe o dedo em tempo real."""
        if self.sub or self._animacao_gesto_ativa or self._camadas_gesto:
            return
        self._deslocamento_horizontal = 0.0
        self._aba_gesto_inicio = self.aba
        largura = getattr(self.page, "width", None) or 360
        try:
            self._largura_gesto = max(float(largura), 1.0)
        except (TypeError, ValueError):
            self._largura_gesto = 360.0
        proxima = self.aba + 1 if self.aba < 3 else None
        anterior = self.aba - 1 if self.aba > 0 else None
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
        return [self.v_tarefas, self.v_recompensas, self.v_stats, self.v_mais][indice]()

    def _preparar_vizinha_gesto(self, direcao):
        if self._camada_vizinha_gesto is not None:
            return
        indice = self._aba_gesto_inicio + (1 if direcao < 0 else -1)
        if not 0 <= indice <= 3:
            return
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
            direcao_real = -1 if self._indice_vizinho_gesto > inicio else 1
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

    def ir(self, sub):
        self.sub = sub
        self.render()

    def aviso(self, texto):
        self.page.show_dialog(ft.SnackBar(ft.Text(texto), duration=3500))

    def fab(self):
        if self.sub or self.aba not in (0, 1):
            return None
        return ft.FloatingActionButton(
            icon=ft.Icons.ADD, key="adicionar",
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

    def imagem_arquivo(self, rel, largura=None, altura=None, apagado=False):
        """Carrega imagens em cache e usa miniaturas menores nos cartões para reduzir a decodificação."""
        if not rel:
            return None
        chave = (rel, apagado)
        if chave not in self.cache_imagens:
            try:
                with open(self.dados.caminho_imagem(rel), "rb") as f:
                    self.cache_imagens[chave] = f.read()
            except OSError:
                self.cache_imagens[chave] = None
        dados = self.cache_imagens[chave]
        if dados is None:
            return None

        # Os cartões nunca exibem a imagem no tamanho original. Reduzir a resolução
        # enviada ao Flutter torna a abertura da aba mais leve, sem alterar o arquivo
        # original usado pela sincronização ou pelo PC.
        limite = 320 if (largura is None or largura > 96 or (altura or 0) > 96) else 160
        chave_mini = (rel, limite)
        if chave_mini not in self.cache_miniaturas:
            try:
                from PIL import Image
                with Image.open(io.BytesIO(dados)) as original:
                    original.thumbnail((limite, limite), Image.Resampling.LANCZOS)
                    buffer = io.BytesIO()
                    formato = "PNG" if original.mode in ("RGBA", "LA") else "JPEG"
                    if formato == "JPEG" and original.mode not in ("RGB", "L"):
                        original = original.convert("RGB")
                    original.save(buffer, format=formato, optimize=True)
                    self.cache_miniaturas[chave_mini] = buffer.getvalue()
            except Exception:
                # Se uma imagem não puder ser processada, mostra o arquivo original.
                self.cache_miniaturas[chave_mini] = dados

        return ft.Image(
            src=self.cache_miniaturas[chave_mini],
            width=largura,
            height=altura,
            fit=ft.BoxFit.CONTAIN,
            border_radius=ft.BorderRadius.all(8),
            opacity=0.45 if apagado else 1.0,
        )

    # --------------------------------------------------------------- cabeçalho
    def v_cabecalho(self):
        d = self.dados
        info = d.info_sequencia()
        linhas = [ft.Row([txt("Seus pontos", 13, cor=ft.Colors.ON_SURFACE_VARIANT), moeda(26), txt(d.pontos, 28, True, key="saldo")],
                         spacing=8, vertical_alignment=ft.CrossAxisAlignment.CENTER)]
        if info["ativa"]:
            if not info["tem_diarias"]:
                sub = "Nenhuma recorrente para hoje" if info["ha_diarias"] else "Cadastre recorrentes para usar a sequência"
                extra = []
            elif info["hoje_ok"]:
                sub, extra = "Hoje: sequência garantida", []
            else:
                f = info["faltam"]
                sub = f"Hoje: faltam {f} recorrente{'s' if f != 1 else ''} · bônus +{info['proximo_bonus']}"
                extra = [moeda(12)]
            n = info["dias"]
            linhas.append(txt(f"Sequência: {n} dia{'s' if n != 1 else ''}", 13, True))
            linhas.append(ft.Row([txt(sub, 11, cor=ft.Colors.ON_SURFACE_VARIANT)] + extra, spacing=3))
        meta = d.meta()
        if meta:
            frac = max(0.0, min(1.0, d.pontos / meta["custo"]))
            pronto = d.pontos >= meta["custo"]
            linhas.append(ft.Container(height=4))
            linhas.append(txt(f"{'🎃 ' if halloween_ativo() else ''}Meta: {meta['nome']}", 12, True, max_lines=1, overflow=ft.TextOverflow.ELLIPSIS))
            linhas.append(ft.Row([ft.ProgressBar(value=frac, expand=True, bar_height=8, border_radius=4),
                                  txt("Pronta!" if pronto else f"{d.pontos}/{meta['custo']}", 12), moeda(12)], spacing=6))
        return ft.Container(content=ft.Column(linhas, spacing=2), padding=ft.Padding.only(left=16, right=16, top=10, bottom=8),
                            bgcolor=ft.Colors.SURFACE_CONTAINER)

    # ------------------------------------------------------------------ tarefas
    def _tarefa_no_estado(self, tarefa, estado):
        """Classifica cada tarefa na visão principal sem alterar as regras de recorrência."""
        if tarefa.get("arquivada"):
            return False

        pendente_resgate = bool(tarefa.get("resgate_pendente"))
        concluida = bool(tarefa.get("concluida")) and not pendente_resgate
        futura = (
            tarefa.get("tipo") == "diaria"
            and not concluida
            and not self.dados.tarefa_visivel_hoje(tarefa)
        )

        if estado == "concluidas":
            return concluida
        if estado == "futuras":
            return futura
        return not concluida and not futura

    def v_tarefas(self):
        d = self.dados
        todas = d.d["tarefas"]

        # Abas principais: estado da tarefa. Os contadores consideram todas as categorias.
        def segmento_estado(chave, rotulo):
            n = sum(1 for t in todas if self._tarefa_no_estado(t, chave))
            return ft.Segment(value=chave, label=ft.Text(f"{rotulo} ({n})", size=12))

        estados = ft.SegmentedButton(
            selected=[self.estado_tarefas],
            show_selected_icon=False,
            key="filtro_estado_tarefas",
            segments=[
                segmento_estado("abertas", "Em aberto"),
                segmento_estado("concluidas", "Concluídas"),
                segmento_estado("futuras", "Futuras"),
            ],
            on_change=self.trocar_estado_tarefas,
        )

        # Filtros secundários: categoria da tarefa dentro do estado selecionado.
        def segmento_tipo(chave, rotulo):
            n = sum(
                1 for t in todas
                if t.get("tipo") == chave and self._tarefa_no_estado(t, self.estado_tarefas)
            )
            return ft.Segment(value=chave, label=ft.Text(f"{rotulo} ({n})", size=12))

        tipos = ft.SegmentedButton(
            selected=[self.tipo],
            show_selected_icon=False,
            key="filtro_tipo",
            segments=[
                segmento_tipo("diaria", "Recorrentes"),
                segmento_tipo("semanal", "Semanais"),
                segmento_tipo("outra", "Outras"),
            ],
            on_change=self.trocar_tipo,
        )

        filtradas = sorted(
            [
                t for t in todas
                if t.get("tipo") == self.tipo
                and self._tarefa_no_estado(t, self.estado_tarefas)
            ],
            key=lambda t: chave_nome(t["nome"]),
        )

        itens = [
            ft.Container(estados, padding=ft.Padding.symmetric(horizontal=10, vertical=8)),
            ft.Container(tipos, padding=ft.Padding.only(left=10, right=10, top=0, bottom=8)),
        ]

        if filtradas:
            itens.extend(self.linha_tarefa(t, fora=(self.estado_tarefas == "futuras")) for t in filtradas)
        else:
            mensagens = {
                "abertas": "Nada em aberto nesta categoria.",
                "concluidas": "Nenhuma tarefa concluída nesta categoria.",
                "futuras": "Nenhuma tarefa futura nesta categoria.",
            }
            itens.append(
                ft.Container(
                    txt(mensagens.get(self.estado_tarefas, "Nenhuma tarefa para mostrar."), 13,
                        cor=ft.Colors.ON_SURFACE_VARIANT),
                    padding=ft.Padding.only(left=16, right=16, top=12, bottom=12),
                )
            )

        concluidas_categoria = [
            t for t in todas
            if t.get("tipo") == self.tipo and t.get("concluida") and not t.get("arquivada")
        ]
        if self.estado_tarefas == "concluidas" and concluidas_categoria:
            itens.append(
                ft.Row(
                    [
                        ft.TextButton(
                            "Limpar concluídas",
                            icon=ft.Icons.CLEANING_SERVICES,
                            on_click=self.limpar_concluidas,
                            key="limpar",
                        )
                    ],
                    alignment=ft.MainAxisAlignment.END,
                )
            )

        itens.append(ft.Container(height=84))
        return ft.ListView(controls=itens, expand=True, spacing=0)

    def trocar_estado_tarefas(self, e):
        sel = e.control.selected
        self.estado_tarefas = sel[0] if isinstance(sel, (list, tuple, set)) else sel
        self.render()

    def trocar_tipo(self, e):
        sel = e.control.selected
        self.tipo = sel[0] if isinstance(sel, (list, tuple, set)) else sel
        self.render()

    def secao_tarefas(self, titulo, tarefas, vazio, fora=False):
        itens = [ft.Container(txt(titulo, 12, True, cor=ft.Colors.ON_SURFACE_VARIANT), padding=ft.Padding.only(left=16, top=10, bottom=2))]
        if not tarefas and vazio:
            itens.append(ft.Container(txt(vazio, 13, cor=ft.Colors.ON_SURFACE_VARIANT), padding=ft.Padding.only(left=16, bottom=4)))
        for t in tarefas:
            itens.append(self.linha_tarefa(t, fora))
        return itens

    def linha_tarefa(self, t, fora=False):
        pts = self.dados.pontos_da_tarefa(t)
        aguardando_resgate = bool(t.get("resgate_pendente"))
        feita = bool(t["concluida"]) and not aguardando_resgate
        cinza = ft.Colors.ON_SURFACE_VARIANT
        # Indicador visual compacto de dificuldade: verde=fácil, amarelo=médio, vermelho=difícil.
        cores_dificuldade = {"facil": "#43A047", "media": "#FBC02D", "dificil": "#E53935"}
        cor_dificuldade = cores_dificuldade.get(t["dificuldade"], "#FBC02D")
        marcas = [ft.Container(
            width=10, height=10, bgcolor=cor_dificuldade, border_radius=5,
            tooltip=f"Dificuldade: {DIFICULDADES[t['dificuldade']]}",
        )]
        if t["tipo"] == "diaria":
            marcas.append(etiqueta(txt(resumo_recorrencia(t), 11, cor=cinza)))
            situacao = texto_proxima(t)  # tarefas por intervalo: vence hoje / atrasada / próxima data
            if situacao:
                marcas.append(etiqueta(txt(situacao[0], 11, cor=ft.Colors.ORANGE_400 if situacao[1] else cinza)))
            progresso = texto_progresso(t)  # tarefas com limite: quantas vezes já foram feitas no período
            if progresso:
                marcas.append(etiqueta(txt(progresso, 11, cor=cinza)))
        com_limite = t["tipo"] == "diaria" and limite_valido(t.get("limite")) is not None
        menu_itens = []
        if com_limite and t.get("contagem"):
            menu_itens.append(ft.PopupMenuItem(content=ft.Text("Desfazer a última vez"), icon=ft.Icons.UNDO, on_click=lambda e, i=t["id"]: self.desfazer_ultima(i)))
        if not feita and not aguardando_resgate:
            menu_itens.append(ft.PopupMenuItem(
                content=ft.Text("🖋️ Editar" if halloween_ativo() else "Editar"),
                icon=None if halloween_ativo() else ft.Icons.EDIT,
                on_click=lambda e, i=t["id"]: self.dialogo_tarefa(i)))
        menu_itens.append(ft.PopupMenuItem(
            content=ft.Text("🦇 Remover" if halloween_ativo() else "Remover"),
            icon=None if halloween_ativo() else ft.Icons.DELETE_OUTLINE,
            on_click=lambda e, i=t["id"]: self.remover_tarefa(i)))
        if fora:
            marca = ft.Container(width=12)
        elif com_limite and not feita:  # com limite em andamento: "+" registra mais uma vez (pode repetir no mesmo dia)
            marca = ft.IconButton(icon=ft.Icons.ADD_CIRCLE_OUTLINE, tooltip="Registrar mais uma vez",
                                  on_click=lambda e, i=t["id"]: self.registrar(i), key=f"tarefa_{t['nome']}")
        else:
            if halloween_ativo():
                marca = ft.TextButton(
                    content=ft.Text("🎃" if (feita or aguardando_resgate) else "☐", size=24,
                                    color="#FF9F1C" if (feita or aguardando_resgate) else ft.Colors.ON_SURFACE_VARIANT),
                    tooltip="Desmarcar tarefa" if (feita or aguardando_resgate) else "Concluir tarefa",
                    on_click=lambda e, i=t["id"]: self.alternar(i),
                    key=f"tarefa_{t['nome']}",
                )
            else:
                marca = ft.Checkbox(value=feita or aguardando_resgate,
                                    on_change=lambda e, i=t["id"]: self.alternar(i), key=f"tarefa_{t['nome']}")
        conteudo_linha = [
            marca,
            ft.Column([txt(t["nome"], 16, cor=cinza if (feita or fora) else None, max_lines=2, overflow=ft.TextOverflow.ELLIPSIS),
                       ft.Row(marcas, spacing=6, wrap=True)], spacing=3, expand=True),
        ]
        if aguardando_resgate and not fora:
            conteudo_linha.append(ft.FilledButton(
                "🎃 Resgatar" if halloween_ativo() else "Resgatar",
                on_click=lambda e, i=t["id"]: self.resgatar_tarefa(i),
                key=f"resgatar_tarefa_{t['id']}",
            ))
        else:
            conteudo_linha.append(etiqueta(moeda(14), txt(f"+{pts}", 12, cor=cinza if feita else None)))
        conteudo_linha.append(ft.PopupMenuButton(items=menu_itens, icon=ft.Icons.MORE_VERT))
        return ft.Container(
            padding=ft.Padding.only(left=8, right=0, top=2, bottom=2),
            content=ft.Row(conteudo_linha, vertical_alignment=ft.CrossAxisAlignment.CENTER, spacing=8),
        )

    def alternar(self, id_):
        ok, msg = self.dados.alternar_tarefa(id_)
        if (not ok) or msg:
            self.aviso(msg)
        self.render()

    def resgatar_tarefa(self, id_):
        ok, msg = self.dados.resgatar_tarefa(id_)
        if (not ok) or msg:
            self.aviso(msg)
        self.render()

    def registrar(self, id_):
        ok, msg = self.dados.registrar_tarefa(id_)
        if (not ok) or msg:
            self.aviso(msg)
        self.render()

    def desfazer_ultima(self, id_):
        ok, msg = self.dados.desfazer_ultima(id_)
        if not ok:
            self.aviso(msg)
        self.render()

    def limpar_concluidas(self, e=None):
        self.dados.limpar_concluidas()
        self.render()

    def remover_tarefa(self, id_):
        t = next((x for x in self.dados.d["tarefas"] if x["id"] == id_), None)
        if not t:
            return
        self.dialogo("Remover tarefa", ft.Text(f"Remover “{t['nome']}”?"), lambda: self.dados.remover_tarefa(id_), "Remover")

    def dialogo_tarefa(self, id_=None):
        t = next((x for x in self.dados.d["tarefas"] if x["id"] == id_), None)
        nome = ft.TextField(label="Nome", value=t["nome"] if t else "", autofocus=True, key="campo_nome")
        tipo = ft.Dropdown(label="Tipo", value=t["tipo"] if t else self.tipo, key="campo_tipo",
                           options=[ft.DropdownOption(key=k, text=v) for k, v in TIPOS.items()])
        dif = ft.Dropdown(label="Dificuldade", value=t["dificuldade"] if t else "media", key="campo_dif",
                          options=[ft.DropdownOption(key=k, text=v) for k, v in DIFICULDADES.items()])
        dias_sel = set(t.get("dias", [])) if t else set()
        chips = []

        def alternar_dia(e, i):
            # o Flet já inverte o "selected" do chip ao tocar; por isso o estado verdadeiro fica em dias_sel
            # (antes, inverter de novo aqui desfazia a marcação e nenhum dia ficava selecionado no Android)
            if i in dias_sel:
                dias_sel.discard(i)
            else:
                dias_sel.add(i)
            e.control.selected = i in dias_sel
            self.page.update()

        for i, rotulo in enumerate(DIAS_CURTOS):
            chips.append(ft.Chip(label=ft.Text(rotulo), selected=i in dias_sel, on_select=lambda e, i=i: alternar_dia(e, i), key=f"dia_{i}"))
        iv0 = intervalo_valido(t.get("intervalo")) if t else None
        lim0 = limite_valido(t.get("limite")) if t else None
        modo = ft.Dropdown(label="Repetição", value="limite" if lim0 else ("intervalo" if iv0 else "semana"), key="campo_modo",
                           options=[ft.DropdownOption(key="semana", text="Dias da semana"),
                                    ft.DropdownOption(key="intervalo", text="A cada N dias/semanas/meses"),
                                    ft.DropdownOption(key="limite", text="Até N vezes (em qualquer dia)")])
        vezes = ft.TextField(label="No máximo", value=str(lim0["vezes"]) if lim0 else "5", keyboard_type=ft.KeyboardType.NUMBER,
                             dense=True, width=120, key="campo_vezes")
        por = ft.Dropdown(label="vezes por", value=lim0["por"] if lim0 else "semana", dense=True, expand=True, key="campo_por",
                          options=[ft.DropdownOption(key="dia", text="dia"), ft.DropdownOption(key="semana", text="semana"),
                                   ft.DropdownOption(key="mes", text="mês")])
        cada = ft.TextField(label="A cada", value=str(iv0["cada"]) if iv0 else "3", keyboard_type=ft.KeyboardType.NUMBER,
                            dense=True, width=100, key="campo_cada")
        unidade = ft.Dropdown(label="Unidade", value=iv0["unidade"] if iv0 else "dias", dense=True, expand=True, key="campo_unidade",
                              options=[ft.DropdownOption(key=u, text=u) for u in UNIDADES])
        inicio = ft.TextField(label="Primeira vez em (dd/mm/aaaa)", key="campo_inicio",
                              value=fmt_data_br(date.fromisoformat(iv0["inicio"]) if iv0 else date.today()))
        bloco_semana = ft.Column([txt("Dias da semana (nenhum marcado = todos os dias)", 12, cor=ft.Colors.ON_SURFACE_VARIANT),
                                  ft.Row(chips, wrap=True, spacing=6, run_spacing=0)], visible=not iv0 and not lim0)
        bloco_intervalo = ft.Column([ft.Row([cada, unidade], spacing=8), inicio,
                                     txt("Aparece a partir dessa data e, depois de feita, só volta passado o intervalo "
                                         "(se atrasar, conta a partir de quando foi feita). Não entra na sequência diária.",
                                         11, cor=ft.Colors.ON_SURFACE_VARIANT)], visible=bool(iv0) and not lim0, spacing=8)
        bloco_limite = ft.Column([ft.Row([vezes, por], spacing=8),
                                  txt("Vale em qualquer dia e dá para fazer mais de uma vez no mesmo dia, até o limite do período. "
                                      "Cada vez vale os pontos da tarefa. Não entra na sequência diária.",
                                      11, cor=ft.Colors.ON_SURFACE_VARIANT)], visible=bool(lim0), spacing=8)
        bloco_dias = ft.Column([modo, bloco_semana, bloco_intervalo, bloco_limite], visible=tipo.value == "diaria", spacing=12)

        def modo_mudou(e):
            bloco_semana.visible = modo.value not in ("intervalo", "limite")
            bloco_intervalo.visible = modo.value == "intervalo"
            bloco_limite.visible = modo.value == "limite"
            self.page.update()

        modo.on_select = modo_mudou

        def tipo_mudou(e):
            bloco_dias.visible = tipo.value == "diaria"
            self.page.update()

        tipo.on_select = tipo_mudou
        erro = ft.Text("", color=ft.Colors.ERROR, size=12)
        self.campos = {"nome": nome, "tipo": tipo, "dif": dif, "dias": dias_sel, "chips": chips, "modo": modo, "cada": cada, "unidade": unidade, "inicio": inicio, "vezes": vezes, "por": por}

        def salvar():
            if not (nome.value or "").strip():
                erro.value = "Digite um nome."
                self.page.update()
                return False
            dias = sorted(dias_sel) if tipo.value == "diaria" else []
            intervalo = None
            limite = None
            if tipo.value == "diaria" and modo.value == "limite":
                try:
                    n = int((vezes.value or "").strip())
                    if not 1 <= n <= 99:
                        raise ValueError
                except ValueError:
                    erro.value = "Em “No máximo”, use um número inteiro de 1 a 99."
                    self.page.update()
                    return False
                limite = {"vezes": n, "por": por.value or "semana"}
                dias = []
            if tipo.value == "diaria" and modo.value == "intervalo":
                try:
                    n = int((cada.value or "").strip())
                    if not 1 <= n <= 999:
                        raise ValueError
                except ValueError:
                    erro.value = "Em “A cada”, use um número inteiro de 1 a 999."
                    self.page.update()
                    return False
                primeira = parse_data_br(inicio.value)
                if primeira is None:
                    erro.value = "Informe a data da primeira vez como dd/mm/aaaa."
                    self.page.update()
                    return False
                intervalo = {"cada": n, "unidade": unidade.value or "dias", "inicio": primeira.isoformat()}
                dias = []
            if t:
                self.dados.editar_tarefa(id_, nome.value, tipo.value, dif.value, dias, intervalo, limite)
            else:
                self.dados.adicionar_tarefa(nome.value.strip(), tipo.value, dif.value, dias, intervalo, limite)
                self.tipo = tipo.value

        self.dialogo("Editar tarefa" if t else "Nova tarefa",
                     ft.Column([nome, tipo, dif, bloco_dias, erro], tight=True, spacing=12, width=340), salvar)

    # -------------------------------------------------------------- recompensas
    def v_recompensas(self):
        d = self.dados
        cfg = d.d["config"]
        cartoes = cfg["visao_recompensas"] == "cartoes"
        personalizada = cfg["ordenacao_recompensas"] == "personalizada"
        recs = d.recompensas_ordenadas()
        meta_id = cfg["meta_recompensa"]

        visao = ft.SegmentedButton(
            selected=["cartoes" if cartoes else "lista"], show_selected_icon=False, key="visao",
            segments=[ft.Segment(value="lista", icon=ft.Icons.VIEW_LIST), ft.Segment(value="cartoes", icon=ft.Icons.GRID_VIEW)],
            on_change=self.trocar_visao,
        )
        ordem = ft.Dropdown(value=cfg["ordenacao_recompensas"], expand=True, dense=True, key="ordenar",
                            options=[ft.DropdownOption(key=k, text=v) for k, v in ORDENACOES.items()], on_select=self.trocar_ordem)
        itens = [ft.Container(ft.Row([ordem, visao], spacing=8), padding=ft.Padding.symmetric(horizontal=12, vertical=8))]
        if not personalizada:
            itens.append(ft.Container(txt("Para mover à mão, escolha “Posições personalizadas”.", 11, cor=ft.Colors.ON_SURFACE_VARIANT),
                                      padding=ft.Padding.only(left=16, bottom=4)))
        if not recs:
            itens.append(ft.Container(txt("Nenhuma recompensa na lista.", 13, cor=ft.Colors.ON_SURFACE_VARIANT), padding=16))
        if cartoes:
            for i in range(0, len(recs), 2):
                par = [self.cartao_rec(r, meta_id, personalizada, i + k, len(recs)) for k, r in enumerate(recs[i:i + 2])]
                if len(par) == 1:
                    par.append(ft.Container(expand=True))
                itens.append(ft.Container(ft.Row(par, spacing=10, vertical_alignment=ft.CrossAxisAlignment.START), padding=ft.Padding.symmetric(horizontal=12, vertical=5)))
        else:
            for i, r in enumerate(recs):
                itens.append(self.linha_rec(r, meta_id, personalizada, i, len(recs)))
        resgatadas = d.recompensas_resgatadas()
        if resgatadas:
            itens.append(ft.Container(txt(f"Resgatadas ({len(resgatadas)})", 12, True, cor=ft.Colors.ON_SURFACE_VARIANT),
                                      padding=ft.Padding.only(left=16, top=14, bottom=4)))
            for r in resgatadas:
                itens.append(self.linha_resgatada(r))
        itens.append(ft.Container(height=84))
        return ft.ListView(controls=itens, expand=True, spacing=0)

    def trocar_visao(self, e):
        sel = e.control.selected
        self.dados.definir_visao(sel[0] if isinstance(sel, (list, tuple, set)) else sel)
        self.render()

    def trocar_ordem(self, e):
        self.dados.definir_ordenacao(e.control.value)
        self.render()

    def progresso(self, r):
        pontos = self.dados.pontos
        pct = max(0, min(100, int(pontos * 100 / r["custo"])))
        return pct, pontos >= r["custo"]

    def detalhes(self, r):
        partes = []
        if r.get("preco_reais"):
            partes.append(fmt_reais(r["preco_reais"]))
        if r.get("repetivel"):
            partes.append("repetível" + (f" · {r['resgates']}×" if r.get("resgates") else ""))
        return " · ".join(partes)

    def menu_rec(self, r, meta_id, personalizada, i, total):
        id_ = r["id"]
        itens = [ft.PopupMenuItem(content=ft.Text(("⭐ " if halloween_ativo() else "") + ("Tirar da meta" if meta_id == id_ else "Marcar como meta")),
                                  icon=None if halloween_ativo() else (ft.Icons.STAR if meta_id == id_ else ft.Icons.STAR_BORDER), on_click=lambda e: self.alternar_meta(id_)),
                 ft.PopupMenuItem(content=ft.Text("🖋️ Editar" if halloween_ativo() else "Editar"),
                                  icon=None if halloween_ativo() else ft.Icons.EDIT, on_click=lambda e: self.dialogo_recompensa(id_))]
        if personalizada:
            if i > 0:
                itens.append(ft.PopupMenuItem(content=ft.Text("⬆️ Mover para cima" if halloween_ativo() else "Mover para cima"), icon=None if halloween_ativo() else ft.Icons.ARROW_UPWARD, on_click=lambda e: self.mover(id_, -1)))
            if i < total - 1:
                itens.append(ft.PopupMenuItem(content=ft.Text("⬇️ Mover para baixo" if halloween_ativo() else "Mover para baixo"), icon=None if halloween_ativo() else ft.Icons.ARROW_DOWNWARD, on_click=lambda e: self.mover(id_, +1)))
        itens.append(ft.PopupMenuItem(content=ft.Text("🦇 Remover" if halloween_ativo() else "Remover"), icon=None if halloween_ativo() else ft.Icons.DELETE_OUTLINE, on_click=lambda e: self.remover_recompensa(id_)))
        return ft.PopupMenuButton(items=itens, icon=ft.Icons.MORE_VERT)

    def botao_resgatar(self, r, pode, largura=None):
        falta = r["custo"] - self.dados.pontos
        return ft.FilledButton("Resgatar" if pode else f"Faltam {falta}", disabled=not pode, width=largura, key=f"resgatar_{r['nome']}",
                               on_click=lambda e, i=r["id"]: self.resgatar(i))

    def linha_rec(self, r, meta_id, personalizada, i, total):
        pct, pode = self.progresso(r)
        foto = self.imagem_arquivo(r.get("imagem"), 48, 64) or ft.Container(
            width=48, height=64, border_radius=8, bgcolor=ft.Colors.SURFACE_CONTAINER_HIGHEST, alignment=ft.Alignment.CENTER,
            content=ft.Icon(ft.Icons.IMAGE_OUTLINED, color=ft.Colors.ON_SURFACE_VARIANT))
        det = self.detalhes(r)
        meio = ft.Column(
            [ft.Row([txt(("★ " if meta_id == r["id"] else "") + r["nome"], 15, True, max_lines=1, overflow=ft.TextOverflow.ELLIPSIS, expand=True)]),
             ft.Row([etiqueta(moeda(14), txt(r["custo"], 12))] + ([txt(det, 11, cor=ft.Colors.ON_SURFACE_VARIANT)] if det else []), spacing=6, wrap=True),
             ft.Row([ft.ProgressBar(value=pct / 100, expand=True, bar_height=6, border_radius=3), txt(f"{pct}%", 12, True)], spacing=6)],
            spacing=4, expand=True)
        return ft.Container(
            margin=ft.Margin.symmetric(horizontal=12, vertical=4), padding=10, border_radius=12, bgcolor=ft.Colors.SURFACE_CONTAINER_HIGH,
            border=ft.Border.all(2, ft.Colors.PRIMARY) if meta_id == r["id"] else None,
            content=ft.Column([ft.Row([foto, meio], spacing=10, vertical_alignment=ft.CrossAxisAlignment.START),
                               ft.Row([self.botao_resgatar(r, pode), self.menu_rec(r, meta_id, personalizada, i, total)],
                                      alignment=ft.MainAxisAlignment.SPACE_BETWEEN)], spacing=6))

    def cartao_rec(self, r, meta_id, personalizada, i, total):
        pct, pode = self.progresso(r)
        foto = self.imagem_arquivo(r.get("imagem"), None, 150) or ft.Container(
            height=150, border_radius=8, bgcolor=ft.Colors.SURFACE_CONTAINER_HIGHEST, alignment=ft.Alignment.CENTER,
            content=ft.Icon(ft.Icons.IMAGE_OUTLINED, size=36, color=ft.Colors.ON_SURFACE_VARIANT))
        if isinstance(foto, ft.Image):
            foto.expand = True
            foto = ft.Row([foto])
        det = self.detalhes(r)
        return ft.Container(
            expand=True, padding=8, border_radius=12, bgcolor=ft.Colors.SURFACE_CONTAINER_HIGH,
            border=ft.Border.all(2, ft.Colors.PRIMARY) if meta_id == r["id"] else None,
            content=ft.Column(
                [foto,
                 txt(r["nome"], 14, True, max_lines=2, overflow=ft.TextOverflow.ELLIPSIS, text_align=ft.TextAlign.CENTER),
                 txt(det, 11, cor=ft.Colors.ON_SURFACE_VARIANT, text_align=ft.TextAlign.CENTER) if det else ft.Container(height=0),
                 ft.Row([etiqueta(moeda(14), txt(r["custo"], 12))], alignment=ft.MainAxisAlignment.CENTER),
                 ft.Row([ft.ProgressBar(value=pct / 100, expand=True, bar_height=6, border_radius=3), txt(f"{pct}%", 12, True)], spacing=6),
                 ft.Row([self.botao_resgatar(r, pode)], alignment=ft.MainAxisAlignment.CENTER),
                 ft.Row([self.menu_rec(r, meta_id, personalizada, i, total)], alignment=ft.MainAxisAlignment.CENTER)],
                spacing=6, horizontal_alignment=ft.CrossAxisAlignment.CENTER))

    def linha_resgatada(self, r):
        from datetime import datetime
        try:
            quando = datetime.fromisoformat(r["ultimo_resgate"]).astimezone().strftime("%d/%m/%Y")
        except (TypeError, ValueError):
            quando = ""
        cinza = ft.Colors.ON_SURFACE_VARIANT
        return ft.Container(
            padding=ft.Padding.symmetric(horizontal=16, vertical=4),
            content=ft.Row([ft.Column([txt(r["nome"], 14, cor=cinza),
                                       ft.Row([etiqueta(moeda(12), txt(r["custo_pago"], 11, cor=cinza)), txt(f"resgatada em {quando}", 11, cor=cinza)], spacing=6)],
                                      spacing=2, expand=True),
                            ft.TextButton("Desfazer", on_click=lambda e, i=r["id"]: self.desfazer_resgate(i), key=f"desfazer_{r['nome']}"),
                            ft.IconButton(icon=ft.Icons.DELETE_OUTLINE, on_click=lambda e, i=r["id"]: self.remover_recompensa(i))],
                           vertical_alignment=ft.CrossAxisAlignment.CENTER))

    def resgatar(self, id_):
        r = next((x for x in self.dados.d["recompensas"] if x["id"] == id_), None)
        if not r:
            return

        def fazer():
            ok, msg = self.dados.resgatar(id_)
            self.aviso(f"Resgatado: {r['nome']}" if ok else msg)

        self.dialogo("Resgatar", ft.Text(f"Resgatar “{r['nome']}” por {r['custo']} pontos?"), fazer, "Resgatar")

    def desfazer_resgate(self, id_):
        r = next((x for x in self.dados.d["recompensas"] if x["id"] == id_), None)
        if r:
            self.dialogo("Desfazer resgate", ft.Text(f"Desfazer o resgate de “{r['nome']}”? Os {r['custo_pago']} pontos voltam ao saldo."),
                         lambda: self.dados.desfazer_resgate(id_), "Desfazer")

    def alternar_meta(self, id_):
        self.dados.definir_meta(id_)
        self.render()

    def mover(self, id_, delta):
        ids = [r["id"] for r in self.dados.recompensas_ordenadas()]
        if id_ in ids:
            self.dados.mover_recompensa(id_, ids.index(id_) + delta)
        self.render()

    def remover_recompensa(self, id_):
        r = next((x for x in self.dados.d["recompensas"] if x["id"] == id_), None)
        if r:
            self.dialogo("Remover recompensa", ft.Text(f"Remover “{r['nome']}”?"), lambda: self.dados.remover_recompensa(id_), "Remover")

    def dialogo_recompensa(self, id_=None):
        d = self.dados
        r = next((x for x in d.d["recompensas"] if x["id"] == id_), None)
        taxa = d.taxa
        estado = {"ancora": "reais" if (r and r.get("preco_reais")) else "pontos", "imagem": None}
        nome = ft.TextField(label="Nome", value=r["nome"] if r else "", autofocus=True, key="campo_nome")
        pontos = ft.TextField(label="Pontos", value=str(r["custo"]) if r else "", keyboard_type=ft.KeyboardType.NUMBER, expand=True, key="campo_pontos")
        reais = ft.TextField(label="Preço em R$", value=fmt_num(r["preco_reais"] if r and r.get("preco_reais") else (r["custo"] * taxa if r else 0)) if r else "",
                             keyboard_type=ft.KeyboardType.NUMBER, expand=True, key="campo_reais")

        def pontos_digitou(e):
            estado["ancora"] = "pontos"
            try:
                v = int((pontos.value or "").strip())
                reais.value = fmt_num(v * taxa) if v > 0 else ""
            except ValueError:
                reais.value = ""
            self.page.update()

        def reais_digitou(e):
            estado["ancora"] = "reais"
            p = parse_reais(reais.value or "")
            pontos.value = str(custo_por_preco(p, taxa)) if p else ""
            self.page.update()

        pontos.on_change, reais.on_change = pontos_digitou, reais_digitou
        tipo = ft.Dropdown(label="Resgate", value="repetivel" if (r and r.get("repetivel")) else "unica", key="campo_resgate",
                           options=[ft.DropdownOption(key="unica", text="Única"), ft.DropdownOption(key="repetivel", text="Repetível")])
        arquivo = ft.Text("Sem imagem nova" if r else "Sem imagem", size=12, color=ft.Colors.ON_SURFACE_VARIANT, expand=True)

        async def escolher(e):
            achados = await self.seletor.pick_files(file_type=ft.FilePickerFileType.IMAGE)
            if achados:
                estado["imagem"] = achados[0].path
                arquivo.value = os.path.basename(achados[0].path or "imagem")
                self.page.update()

        erro = ft.Text("", color=ft.Colors.ERROR, size=12)
        self.campos = {"nome": nome, "pontos": pontos, "reais": reais, "tipo": tipo, "estado": estado, "arquivo": arquivo}

        def salvar():
            texto = (nome.value or "").strip()
            custo, preco = None, None
            try:
                custo = int((pontos.value or "").strip())
            except ValueError:
                pass
            if estado["ancora"] == "reais":
                preco = parse_reais(reais.value or "")
                if preco:
                    custo = custo_por_preco(preco, taxa)
            if not texto or not custo or custo <= 0:
                erro.value = "Informe o nome e o custo (em pontos ou em R$)."
                self.page.update()
                return False
            rel = None
            if estado["imagem"]:
                try:
                    rel = d.importar_imagem(estado["imagem"])
                except Exception:
                    erro.value = "Não consegui abrir essa imagem."
                    self.page.update()
                    return False
            if r:
                d.editar_recompensa(id_, texto, custo, preco, tipo.value == "repetivel")
                if rel:
                    d.definir_imagem_recompensa(id_, rel)
            else:
                d.adicionar_recompensa(texto, custo, rel, preco, tipo.value == "repetivel")

        conteudo = ft.Column([nome, ft.Row([pontos, ft.Text("="), reais], spacing=8), tipo,
                              txt("Única: vai para “Resgatadas” depois de resgatar. Repetível: continua na lista.", 11, cor=ft.Colors.ON_SURFACE_VARIANT),
                              ft.Row([ft.OutlinedButton("Imagem…", icon=ft.Icons.IMAGE, on_click=escolher, key="escolher_imagem"), arquivo], spacing=8), erro],
                             tight=True, spacing=12, width=340)
        self.dialogo("Editar recompensa" if r else "Nova recompensa", conteudo, salvar)

    # ------------------------------------------------------------- estatísticas
    def v_stats(self):
        d = self.dados
        e = d.info_estatisticas()
        cinza = ft.Colors.ON_SURFACE_VARIANT

        def cartao(titulo, valor, com_moeda=False, sub=None):
            linha = [txt(valor, 20, True)] + ([moeda(18)] if com_moeda else [])
            return ft.Container(
                expand=True, padding=12, border_radius=12, bgcolor=ft.Colors.SURFACE_CONTAINER_HIGH,
                content=ft.Column([txt(titulo, 11, cor=cinza), ft.Row(linha, spacing=4), txt(sub or " ", 10, cor=cinza)], spacing=2))

        def dias(n):
            return f"{n} dia{'s' if n != 1 else ''}"

        grade = ft.Column([
            ft.Row([cartao("Saldo atual", e["saldo"], True, f"≈ {fmt_reais(e['equivalente_reais'])}"), cartao("Pontos ganhos", e["total_ganho"], True)], spacing=8),
            ft.Row([cartao("Pontos gastos", e["total_gasto"], True), cartao("Tarefas concluídas", e["tarefas"])], spacing=8),
            ft.Row([cartao("Sequência atual", dias(e["sequencia_atual"]), False, f"Melhor: {dias(e['melhor_sequencia'])}"), cartao("Recompensas resgatadas", e["resgates"])], spacing=8),
        ], spacing=8)

        serie = d.serie_semanas(8) if self.modo_grafico == "Semanas" else d.serie_dias(14)
        maximo = max([v for _, v in serie] + [1])
        barras = []
        for rotulo, valor in serie:
            altura = max(2, int(130 * max(0, valor) / maximo)) if valor > 0 else 2
            barras.append(ft.Column(
                [txt(valor if valor else "", 9, cor=cinza), ft.Container(height=altura, bgcolor=ft.Colors.PRIMARY if valor else ft.Colors.OUTLINE_VARIANT,
                                                                       border_radius=ft.BorderRadius.only(top_left=4, top_right=4), width=None, expand=False),
                 txt(rotulo, 8 if self.modo_grafico == "Dias" else 10, cor=cinza)],
                spacing=2, expand=True, horizontal_alignment=ft.CrossAxisAlignment.CENTER, alignment=ft.MainAxisAlignment.END))
        seg = ft.SegmentedButton(selected=[self.modo_grafico], show_selected_icon=False, key="grafico",
                                 segments=[ft.Segment(value="Semanas", label=ft.Text("Semanas")), ft.Segment(value="Dias", label=ft.Text("Dias"))],
                                 on_change=self.trocar_grafico)
        titulo = "Pontos ganhos por semana (8 últimas)" if self.modo_grafico == "Semanas" else "Pontos ganhos por dia (14 últimos)"
        grafico = ft.Container(
            padding=12, border_radius=12, bgcolor=ft.Colors.SURFACE_CONTAINER_HIGH,
            content=ft.Column([ft.Row([txt(titulo, 13, True, expand=True), seg]), ft.Container(height=6),
                               ft.Container(ft.Row(barras, spacing=3, vertical_alignment=ft.CrossAxisAlignment.END), height=175)], spacing=4))
        return ft.ListView(controls=[ft.Container(grade, padding=ft.Padding.only(left=12, right=12, top=12)),
                                     ft.Container(grafico, padding=12)], expand=True)

    def trocar_grafico(self, e):
        sel = e.control.selected
        self.modo_grafico = sel[0] if isinstance(sel, (list, tuple, set)) else sel
        self.render()

    # --------------------------------------------------------------------- mais
    def v_mais(self):
        def item(icone, titulo, sub, destino, chave):
            return ft.ListTile(leading=ft.Icon(icone), title=ft.Text(titulo), subtitle=ft.Text(sub), key=chave, on_click=lambda e: self.ir(destino))

        return ft.ListView(controls=[
            item(ft.Icons.HISTORY, "Histórico", "Tudo o que você concluiu e resgatou", "historico", "ir_historico"),
            item(ft.Icons.SETTINGS, "Configurações", "Pontos, bônus, valor do ponto e aparência", "config", "ir_config"),
            item(ft.Icons.SYNC, "Dados e sincronização", self.resumo_sinc(), "dados", "ir_dados"),
            ft.Container(txt(f"Lista de tarefas · celular · versão {VERSAO_APP}", 11, cor=ft.Colors.ON_SURFACE_VARIANT), padding=16),
        ], expand=True)

    def barra_sub(self, titulo):
        return ft.Container(
            ft.Row([ft.IconButton(icon=ft.Icons.ARROW_BACK, on_click=lambda e: self.ir(None), key="voltar"), txt(titulo, 18, True)], spacing=4),
            padding=ft.Padding.only(left=4, top=4, bottom=2))

    def v_historico(self):
        from datetime import datetime
        linhas = []
        itens = self.dados.historico_exibicao()[:200]
        if not itens:
            linhas.append(ft.Container(txt("Sem histórico ainda.", 13, cor=ft.Colors.ON_SURFACE_VARIANT), padding=16))
        for h in itens:
            try:
                quando = datetime.fromisoformat(h["data"]).astimezone().strftime("%d/%m %H:%M")
            except ValueError:
                quando = h["data"][:16]
            cor = ft.Colors.GREEN_400 if h["pontos"] > 0 else ft.Colors.RED_300
            sinal = "+" if h["pontos"] > 0 else ""
            linhas.append(ft.Container(
                padding=ft.Padding.symmetric(horizontal=16, vertical=5),
                content=ft.Row([ft.Column([txt(h["descricao"], 14), txt(quando, 11, cor=ft.Colors.ON_SURFACE_VARIANT)], spacing=1, expand=True),
                                txt(f"{sinal}{h['pontos']}", 14, True, cor=cor), moeda(14)], spacing=4)))
        return ft.Column([self.barra_sub("Histórico"), ft.ListView(controls=linhas, expand=True)], expand=True, spacing=0)

    # ------------------------------------------------------------ configurações
    def v_config(self):
        cfg = self.dados.d["config"]
        cinza = ft.Colors.ON_SURFACE_VARIANT
        campos_pts = {}
        grade = [ft.Row([ft.Container(width=96)] + [txt(r, 12, True, expand=True, text_align=ft.TextAlign.CENTER) for r in DIFICULDADES.values()], spacing=6)]
        for tipo, rotulo in TIPOS.items():
            linha = [ft.Container(txt(rotulo, 13), width=96)]
            for dif in DIFICULDADES:
                tf = ft.TextField(value=str(cfg["pontos"][tipo][dif]), keyboard_type=ft.KeyboardType.NUMBER, dense=True, expand=True,
                                  text_align=ft.TextAlign.CENTER, key=f"pts_{tipo}_{dif}")
                campos_pts[(tipo, dif)] = tf
                linha.append(tf)
            grade.append(ft.Row(linha, spacing=6))
        inicio = ft.Dropdown(label="A semana começa na", value=str(cfg["inicio_semana"]), dense=True, key="inicio_semana",
                             options=[ft.DropdownOption(key=str(i), text=n) for i, n in enumerate(DIAS_SEMANA)])
        taxa = ft.TextField(label="1 ponto vale (R$)", value=fmt_num(cfg["taxa_ponto"]), keyboard_type=ft.KeyboardType.NUMBER, dense=True, key="taxa")
        seq = cfg["sequencia"]
        seq_ativa = ft.Switch(label="Bônus por sequência de dias", value=seq["ativa"], key="seq_ativa")
        seq_bonus = ft.TextField(label="Bônus por dia (pontos)", value=str(seq["bonus_por_dia"]), keyboard_type=ft.KeyboardType.NUMBER, dense=True, expand=True, key="seq_bonus")
        seq_teto = ft.TextField(label="Teto de dias", value=str(seq["teto_dias"]), keyboard_type=ft.KeyboardType.NUMBER, dense=True, expand=True, key="seq_teto")
        msg = ft.Text("", size=12)
        self.campos = {"pts": campos_pts, "inicio": inicio, "taxa": taxa, "seq_ativa": seq_ativa, "seq_bonus": seq_bonus, "seq_teto": seq_teto, "msg": msg}

        def salvar(e):
            try:
                novos = {t: {} for t in TIPOS}
                for (tipo, dif), tf in campos_pts.items():
                    v = int((tf.value or "").strip())
                    if v < 0:
                        raise ValueError
                    novos[tipo][dif] = v
                bonus, teto = int((seq_bonus.value or "").strip()), int((seq_teto.value or "").strip())
                if bonus < 0 or teto < 1:
                    raise ValueError
            except ValueError:
                msg.value, msg.color = "Use apenas números inteiros (teto de dias: 1 ou mais).", ft.Colors.ERROR
                self.page.update()
                return
            valor_taxa = parse_reais(taxa.value or "")
            if not valor_taxa:
                msg.value, msg.color = "Informe o valor do ponto em reais (por exemplo, 0,10).", ft.Colors.ERROR
                self.page.update()
                return
            self.dados.salvar_config(novos, int(inicio.value), {"ativa": bool(seq_ativa.value), "bonus_por_dia": bonus, "teto_dias": teto}, valor_taxa)
            self.render()
            self.aviso("Configurações salvas.")

        modo = ft.Dropdown(label="Modo", value=self.tema["modo"], dense=True, key="modo", on_select=self.trocar_modo,
                           options=[ft.DropdownOption(key=k, text=v) for k, v in MODOS.items()])
        cores = ft.Row([ft.Container(width=40, height=40, border_radius=20, bgcolor=hexa, key=f"cor_{nome}",
                                     border=ft.Border.all(3, ft.Colors.ON_SURFACE) if hexa.lower() == self.tema["cor"].lower() else None,
                                     on_click=lambda e, h=hexa: self.trocar_cor(h)) for nome, hexa in CORES.items()], spacing=10, wrap=True)
        return ft.Column([self.barra_sub("Configurações"), ft.ListView(expand=True, padding=ft.Padding.symmetric(horizontal=16, vertical=4), spacing=10, controls=[
            txt("Pontos por dificuldade", 15, True), *grade, inicio,
            txt("Valor do ponto em reais", 15, True), taxa,
            txt("Recompensas com preço em R$ acompanham este valor.", 11, cor=cinza),
            txt("Bônus por sequência de dias", 15, True), seq_ativa, ft.Row([seq_bonus, seq_teto], spacing=8),
            txt("A sequência sobe 1 dia quando você conclui todas as recorrentes do dia.", 11, cor=cinza),
            ft.FilledButton("Salvar", icon=ft.Icons.SAVE, on_click=salvar, key="salvar_config"), msg,
            ft.Divider(), txt("Aparência (só neste aparelho)", 15, True), modo, txt("Cor de destaque", 12, cor=cinza), cores,
            ft.Switch(label="Tema de Halloween em outubro", value=bool(self.tema.get("halloween", True)), key="halloween",
                      on_change=self.trocar_halloween),
            ft.Container(height=30)])], expand=True, spacing=0)

    def trocar_modo(self, e):
        self.dados.definir_tema(modo=e.control.value)
        self.render()

    def trocar_halloween(self, e):
        self.dados.definir_tema(halloween=bool(e.control.value))
        self.render()

    def trocar_cor(self, hexa):
        self.dados.definir_tema(cor=hexa)
        self.render()

    # ------------------------------------------------- dados e sincronização
    def v_dados(self):
        d = self.dados
        cinza = ft.Colors.ON_SURFACE_VARIANT
        resumo = (f"Neste aparelho: {len(d.d['tarefas'])} tarefas, {len(d.d['recompensas'])} recompensas, "
                  f"{len(d.d['eventos'])} registros de pontos.")
        self.campos = {"resumo": ft.Text("", size=12)}
        saida = self.campos["resumo"]

        async def exportar(e):
            destino = await self.seletor.save_file(
                dialog_title="Salvar cópia dos dados", file_name=pacote.NOME_PADRAO, file_type=ft.FilePickerFileType.CUSTOM,
                allowed_extensions=["zip"], src_bytes=pacote.criar_pacote(d))
            saida.value = "Cópia salva." if destino else "Cópia cancelada."
            saida.color = None
            self.page.update()

        async def importar(e):
            achados = await self.seletor.pick_files(
                dialog_title="Escolha o arquivo de dados do outro aparelho", file_type=ft.FilePickerFileType.CUSTOM,
                allowed_extensions=["zip", "json"], with_data=True)
            if not achados:
                return
            arq = achados[0]
            try:
                bruto = arq.bytes if arq.bytes else open(arq.path, "rb").read()
                saida.value = self.mesclar_bytes(bruto)
                saida.color = ft.Colors.GREEN_400
            except Exception as erro:
                saida.value = f"Não consegui usar esse arquivo: {erro}"
                saida.color = ft.Colors.ERROR
            self.render()

        ip_field = ft.TextField(label="IP do PC (opcional: em branco, o app procura sozinho)", value=self.wifi_config.get("ip", ""))
        token_field = ft.TextField(label="Código de pareamento", value=self.wifi_config.get("token", ""), password=True, can_reveal_password=True)
        status_wifi = ft.Text(self.resumo_sinc(), size=12, color=cinza)

        def salvar_wifi(e):
            cfg = {"ip": ip_field.value.strip(), "token": token_field.value.strip(), "ativa": True}
            wifi_cliente.salvar_config(self.wifi_config_path, cfg)
            self.wifi_config = cfg
            self._pedir_sync = True
            status_wifi.value = "Configuração salva. Sincronizando em instantes…"
            status_wifi.color = ft.Colors.GREEN_400
            self.page.update()

        async def sincronizar_agora(e):
            cfg = {"ip": ip_field.value.strip(), "token": token_field.value.strip(), "ativa": True}
            wifi_cliente.salvar_config(self.wifi_config_path, cfg)
            self.wifi_config = cfg
            status_wifi.value = "Conectando ao PC…"
            status_wifi.color = None
            self.page.update()
            ok, msg = await self.sincronizar_uma_vez(cfg["ip"], cfg["token"])
            if ok:
                status_wifi.value = "Sincronização concluída."
                status_wifi.color = ft.Colors.GREEN_400
            else:
                status_wifi.value = f"Não foi possível sincronizar: {msg}."
                status_wifi.color = ft.Colors.ERROR
            self.page.update()

        repo_field = ft.TextField(label="Repositório (dono/nome)", value=self.atualizacao_config.get("repo", ""), key="atu_repo")
        tok_atu_field = ft.TextField(label="Token do GitHub (só leitura)", value=self.atualizacao_config.get("token", ""),
                                     password=True, can_reveal_password=True, key="atu_token")
        status_atu = ft.Text(f"Versão instalada: {self.versao_app}", size=12, color=cinza)

        async def atualizar_app(e):
            repo = atualizador.normalizar_repo(repo_field.value)
            token = tok_atu_field.value.strip()
            if not repo or not token:
                status_atu.value = "Preencha o repositório (dono/nome) e o token."
                status_atu.color = ft.Colors.ERROR
                self.page.update()
                return
            atualizador.salvar_config(self.atualizacao_config_path, {"repo": repo, "token": token})
            self.atualizacao_config = {"repo": repo, "token": token}
            status_atu.value = "Procurando versão nova…"
            status_atu.color = None
            self.page.update()
            try:
                info, texto = await asyncio.to_thread(atualizador.procurar_atualizacao, repo, token, self.versao_app)
                if info:
                    link = await asyncio.to_thread(atualizador.link_do_apk, repo, token, info["asset_id"])
                    texto += " Baixando… quando terminar, toque no arquivo para instalar."
                    aberto = self.page.launch_url(link)
                    if asyncio.iscoroutine(aberto):
                        await aberto
                status_atu.value = texto
                status_atu.color = ft.Colors.GREEN_400
            except atualizador.ErroAtualizacao as erro:
                status_atu.value = f"Não foi possível atualizar: {erro}."
                status_atu.color = ft.Colors.ERROR
            except Exception as erro:
                logging.exception("Falha ao atualizar o app")
                status_atu.value = f"Não foi possível atualizar: {erro}."
                status_atu.color = ft.Colors.ERROR
            self.page.update()

        return ft.Column([self.barra_sub("Dados e sincronização"), ft.ListView(expand=True, padding=16, spacing=12, controls=[
            txt(resumo, 13),
            txt("Sincronização por Wi-Fi local. No PC, abra Configurações e copie o código de pareamento; o app acha o PC sozinho na rede "
                "(preencha o IP só se isso não funcionar). O programa do PC precisa estar rodando. O celular continua funcionando offline "
                "e sincroniza ao abrir, depois de cada alteração e a cada 30 segundos quando o PC estiver acessível.", 12, cor=cinza),
            ip_field, token_field,
            ft.Row([ft.FilledButton("Salvar configuração", icon=ft.Icons.SAVE, on_click=salvar_wifi), ft.OutlinedButton("Sincronizar agora", icon=ft.Icons.SYNC, on_click=sincronizar_agora)], wrap=True),
            status_wifi,
            ft.Divider(),
            txt("Alternativa por arquivo", 13, negrito=True),
            txt("Se necessário, também é possível exportar ou juntar uma cópia dos dados. Os registros dos dois lados se somam.", 12, cor=cinza),
            ft.FilledButton("Exportar cópia dos dados", icon=ft.Icons.UPLOAD_FILE, on_click=exportar, key="exportar"),
            ft.OutlinedButton("Importar e juntar dados de outro aparelho", icon=ft.Icons.DOWNLOAD, on_click=importar, key="importar"),
            saida,
            ft.Divider(),
            txt("Cópias de segurança", 13, negrito=True),
            txt("O app guarda sozinho uma cópia completa por dia (as 5 mais recentes) e outra antes de aplicar uma sincronização. "
                "Ao restaurar, os dados atuais são guardados antes, então dá para voltar atrás. A aparência deste aparelho não muda.",
                12, cor=cinza),
            ft.OutlinedButton("Fazer uma cópia agora", icon=ft.Icons.BACKUP, on_click=self.fazer_copia_agora, key="copia_agora"),
            *self._linhas_copias(cinza),
            ft.Divider(),
            txt("Atualizar o app", 13, negrito=True),
            txt("Procura no repositório do GitHub uma versão mais nova e, se houver, baixa o APK e abre a instalação (o Android "
                "pode pedir uma vez para permitir instalar do navegador). Como o repositório é privado, crie em GitHub > Settings > "
                "Developer settings > Fine-grained tokens um token só para este repositório, com a permissão Contents: somente leitura. "
                "Os dados são mantidos.", 12, cor=cinza),
            repo_field, tok_atu_field,
            ft.FilledButton("Buscar e baixar atualização", icon=ft.Icons.SYSTEM_UPDATE, on_click=atualizar_app, key="atualizar_app"),
            status_atu])], expand=True, spacing=0)

    def _linhas_copias(self, cinza):
        """Uma linha por cópia de segurança (as mais recentes), com o botão de restaurar."""
        copias = self.dados.listar_backups()
        if not copias:
            return [txt("Nenhuma cópia encontrada ainda.", 12, cor=cinza)]
        linhas = []
        for item in copias[:8]:
            linhas.append(ft.Row([
                ft.Column([txt(f"{item['quando']:%d/%m/%Y %H:%M}", 13),
                           txt(f"{item['tipo']} · {backups.tamanho_legivel(item['tamanho'])}", 11, cor=cinza)],
                          spacing=0, expand=True),
                ft.OutlinedButton("Restaurar", on_click=lambda e, c=item["caminho"], r=item["tipo"], q=item["quando"]: self.restaurar_copia(c, r, q)),
            ], vertical_alignment=ft.CrossAxisAlignment.CENTER))
        if len(copias) > 8:
            linhas.append(txt(f"(mostrando as 8 mais recentes de {len(copias)})", 11, cor=cinza))
        return linhas

    def fazer_copia_agora(self, e=None):
        try:
            self.dados.backup_manual()
        except OSError as erro:
            self.aviso(f"Não consegui salvar a cópia: {erro}")
            return
        self.aviso("Cópia guardada.")
        self.render()

    def restaurar_copia(self, caminho, rotulo, quando):
        """Pede confirmação e troca os dados pelos da cópia (os atuais ficam guardados antes)."""
        def executar():
            ok, msg = self.dados.restaurar_backup(caminho)
            self.aviso(msg)
            if ok:
                self.cache_imagens.clear()

        self.dialogo(
            "Restaurar esta cópia?",
            ft.Column([
                txt(f"Cópia de {quando:%d/%m/%Y %H:%M} ({rotulo}).", 13),
                txt("Os dados atuais (tarefas, recompensas e pontos) serão trocados pelos da cópia. Uma cópia dos dados atuais "
                    "é guardada antes, então dá para voltar atrás.", 12),
                txt("Atenção: se o PC tem dados mais novos, a próxima sincronização traz de volta o que a cópia não tem. "
                    "Para voltar mesmo no tempo, restaure também no PC.", 12, cor=ft.Colors.ORANGE_400),
            ], tight=True, spacing=8),
            executar, texto_ok="Restaurar",
        )

    def mesclar_bytes(self, conteudo):
        """Junta o pacote (.zip ou .json) com os dados deste aparelho; devolve uma frase de resumo."""
        return pacote.juntar_em(self.dados, conteudo)

    def mesclar_com(self, remoto):
        return self.mesclar_bytes(json.dumps(remoto).encode("utf-8"))
