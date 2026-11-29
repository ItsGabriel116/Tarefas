"""AppCoreMixin: métodos da interface separados por responsabilidade."""

import atalho_global
import atualizador_pc
import bandeja
import lembrete_pc
from janela_oculta import InterceptadorMinimizar, JanelaOculta
import som
import customtkinter as ctk
from ui_base import cor_destaque
import logging
import os
import queue
import sys
import tempfile
import threading
import time
import tkinter as tk
import ui_avisos as avisos
from PIL import Image, ImageOps
from dados import Dados
from icone import desenhar_chama, desenhar_icone_aba, desenhar_moeda
from ui_base import (
    ALTURA_BANNER, aplicar_tema, BarraLateral, caminho_icone, configurar_log, cor_do_modo,
    CYBER_PRETO, cyberpunk_ativo, desenhar_eurodolar, desenhar_icone_desfazer, desenhar_icone_edicao, desenhar_icone_simples,
    medir_tempo_ui, PainelAbas, quadro_leve, raio_ui,
    TITULO,
)
from ui_base import _escurecer
from fontes_app import aplicar_fontes_tk, STATUS_FONTES
from versao import VERSAO_PC as VERSAO

# Tempos da abertura (ms, exceto SILENCIO_JANELA_S). Eram 350 / 50 x 30 / 80 / 0,25 s antes da 1.3.0.
def ms_desde_o_processo():
    """Milissegundos desde que o Windows criou o processo (o clique, para quem abriu o .exe): inclui o carregador
    do PyInstaller, o antivírus conferindo os arquivos e o Python começando, que o resto do log não vê. None fora
    do Windows ou se não der para ler."""
    if not sys.platform.startswith("win"):
        return None
    try:
        import ctypes
        from ctypes import wintypes
        criado, saida, nucleo, usuario, agora = (wintypes.FILETIME() for _ in range(5))
        k32 = ctypes.WinDLL("kernel32", use_last_error=True)  # própria: não mexe nos tipos do ctypes.windll global
        # sem os tipos, o handle do processo (-1) era cortado para 32 bits e GetProcessTimes falhava
        k32.GetCurrentProcess.restype = wintypes.HANDLE
        ponteiro = ctypes.POINTER(wintypes.FILETIME)
        k32.GetProcessTimes.argtypes = (wintypes.HANDLE, ponteiro, ponteiro, ponteiro, ponteiro)
        k32.GetProcessTimes.restype = wintypes.BOOL
        k32.GetSystemTimeAsFileTime.argtypes = (ponteiro,)
        if not k32.GetProcessTimes(k32.GetCurrentProcess(), ctypes.byref(criado), ctypes.byref(saida),
                                   ctypes.byref(nucleo), ctypes.byref(usuario)):
            return None
        k32.GetSystemTimeAsFileTime(ctypes.byref(agora))
        valor = lambda ft: (ft.dwHighDateTime << 32) | ft.dwLowDateTime  # noqa: E731 (unidades de 100 ns)
        return (valor(agora) - valor(criado)) / 10_000
    except Exception:
        return None


def _texto_desde_o_processo():
    ms = ms_desde_o_processo()
    return "" if ms is None else f" ({ms:.0f} ms desde o clique)"


def fechar_tela_de_abertura():
    """Fecha a imagem de abertura que o .exe mostra ao clicar (PyInstaller --splash). Fora do .exe não há nada."""
    try:
        import pyi_splash  # só existe no .exe gerado com --splash
        pyi_splash.close()
    except Exception:
        pass


ATRASO_REVELAR_MS = 20       # espera antes de começar a revelar a janela
INTERVALO_REVELAR_MS = 25    # de quanto em quanto tempo confere se a janela já assentou
TENTATIVAS_REVELAR = 60      # limite (~1,5 s) para não deixar a janela invisível se algo travar
PINTURA_FINAL_MS = 40        # segunda pintura antes de pôr a janela na tela
AQUECER_ABAS_MS = 3000       # depois de montar a janela, espera isso para montar as outras abas em segundo plano
AQUECER_INTERVALO_MS = 400   # entre uma aba e outra (a janela responde no meio)
AQUECER_OCIOSO_S = 1.5       # só monta se o mouse/teclado ficou parado esse tempo (não atrapalha quem está usando)
SILENCIO_JANELA_S = 0.1      # tempo sem a janela ser exibida/escondida para considerá-la assentada
# (2.6.0 testou esperas mais curtas — 5 / 10 / 15 ms / 0,03 s, ~65 ms a menos na abertura —, mas com elas o Tk do
# Windows passou a cair (access violation dentro do próprio Tk) nos testes de interface do CI, sempre no mesmo
# ponto; com estes valores, não. Sem explicação segura, ficaram os valores antigos.)
# Enquanto a janela é montada, repintada ou reaberta da bandeja ela fica FORA DA TELA (não transparente). A
# transparência (-alpha) não serve: no Windows ela liga o estilo WS_EX_LAYERED, cuja superfície nasce preta e é repintada
# aos poucos (o quadro preto de ~0,25 s visto nas gravações da 1.3.2, mesmo com 0,99). Fora da tela a janela é uma janela
# comum: o Tk a pinta por inteiro e só então ela entra na posição, já pronta. Nada neste programa usa -alpha.
FORA_DA_TELA = -20000
VIGIA_ATIVACAO_MS = 30  # de quanto em quanto tempo se confere se a janela minimizada foi ativada
INTERVALO_FILA_MS = 100      # de quanto em quanto tempo a fila de pedidos (bandeja, 2ª execução, rede) é conferida


def _hoje_iso():
    from datetime import date
    return date.today().isoformat()


class AppCoreMixin:
    def __init__(self):
        super().__init__()
        # Aplicar as fontes Tk antes de criar qualquer widget da interface.
        aplicar_fontes_tk(self)
        self._inicio_abertura = time.perf_counter()
        self._ms_antes_do_programa = ms_desde_o_processo()  # vai para o log assim que ele estiver aberto
        self._ultimo_mapa = self._inicio_abertura
        self._mapas = 0
        self.bind("<Map>", self._anotar_mapa, add="+")  # cada vez que a janela é (re)exibida
        self.bind("<Unmap>", self._anotar_mapa, add="+")  # ... ou escondida
        self._posicao_janela = None  # (x, y) de quando foi escondida na bandeja; None = centralizar
        self._janela_oculta = JanelaOculta(self)  # esconder na bandeja sem descartar o desenho (sem o quadro preto)
        self._ativacao_pendente = False  # ligada pelo WNDPROC (sem tocar no Tk); a vigia abaixo faz a restauração
        self._vigia_ligada = False
        self._minimizada_falsa = False  # minimizada por _minimizar_sem_preto: fora da tela, ainda "normal" para o Windows
        self._interceptador = InterceptadorMinimizar(self, self._minimizar_sem_preto, self._ao_ativar_janela)
        self._esconder_ate_pronta()
        self.title(TITULO)
        self.geometry("1080x720")  # só o tamanho; a posição é de _na_tela
        self.minsize(940, 580)
        self._definir_icone_janela()

        self.dados = Dados()
        self.dados.gravar_em_segundo_plano()  # o clique não espera o disco (dados_persistencia.GravadorDisco)
        configurar_log(self.dados.pasta)
        if self._ms_antes_do_programa is not None:  # carregador do .exe, antivírus, Python e importações
            logging.info("Programa começando %.0f ms depois do clique", self._ms_antes_do_programa)
        logging.info("Roboto: %s", STATUS_FONTES)
        self._aviso_recuperacao_dados = self.dados.aviso_recuperacao
        if self._aviso_recuperacao_dados:
            logging.warning("Aviso de recuperação dos dados: %s", self._aviso_recuperacao_dados)
        self.dados.verificar_resets()
        self._fila_ui = queue.Queue()
        self._encerrando = False
        self._abas_sujas = set()
        self._abas_visiveis = set()
        self._historico_limite = 50
        from wifi_sync import (ControleLocal, ServidorSinc, configuracao, explicar_erro_servidor, ip_local,
                               salvar_configuracao)
        self._wifi_cfg_caminho = os.path.join(self.dados.pasta, "wifi_sync.json")
        self.som = som.Som(self.dados.pasta)
        self._atalho_global = None
        self._atualizacao_cfg_caminho = os.path.join(self.dados.pasta, atualizador_pc.ARQUIVO_CONFIG)
        self._atualizacao_cfg = atualizador_pc.carregar_config(self._atualizacao_cfg_caminho)
        self._info_atualizacao = None  # Release mais novo encontrado (dict) ou None
        self._texto_atualizacao = ""
        self._atualizando = False
        self._wifi_cfg = configuracao(self._wifi_cfg_caminho)
        self.som.ligado = bool(self._wifi_cfg.get("som"))
        self._wifi_ip = ip_local()
        self._var_contato = ctk.StringVar(value="nenhum contato do celular ainda")
        self._bandeja = None
        if os.environ.get("LISTA_TAREFAS_SEM_REDE"):  # usado pelos testes automáticos: não abre portas nem avisa o celular
            self._wifi_server = None
            self._wifi_erro = "rede desativada (LISTA_TAREFAS_SEM_REDE)"
        else:
            try:
                if not isinstance(self._wifi_cfg.get("chaves"), dict):
                    self._wifi_cfg["chaves"] = {}
                self._wifi_server = ServidorSinc(
                    self, self._wifi_cfg["token"], chaves=self._wifi_cfg["chaves"],
                    ao_mudar_chaves=lambda: salvar_configuracao(self._wifi_cfg_caminho, self._wifi_cfg))
                self._wifi_server.acordar_celulares()  # celular com o app aberto sincroniza assim que o PC abre
                self._wifi_erro = ""
            except OSError as erro:
                self._wifi_server = None
                logging.warning("Servidor de sincronização não abriu a porta", exc_info=True)
                self._wifi_erro = explicar_erro_servidor(erro)
        self._controle = ControleLocal(lambda: self.agendar_ui(self._mostrar))
        self.protocol("WM_DELETE_WINDOW", self._fechar)
        self.after(200, self._iniciar_bandeja)
        self.after(5000, self._conferir_lembrete)  # lembrete diário (se ligado); depois, a cada minuto
        if self._wifi_cfg.get("atalho_global"):
            self.after(300, self._ligar_atalho_global)
        self.after(20000, self._conferir_atualizacao_do_dia)  # com o token salvo: uma vez por dia
        self.after(5000, self._backup_diario_seguro)  # depois de a janela aparecer: a cópia não atrasa a abertura

        self._banner_job = None
        self._aviso_job = None
        self._banner_pil = None
        self._banner_ctk = None
        self._banner_largura = 0
        self._cache_mini = {}
        self._cache_icones = {}
        self._cache_poster = {}
        self._rec_widgets = {}
        self._rec_gerador = None  # montagem em lotes da aba Recompensas (ver ui_recompensas)
        self._aquecer_job = None
        self._ultima_interacao = time.perf_counter()
        for evento in ("<Motion>", "<ButtonPress>", "<KeyPress>", "<MouseWheel>"):
            self.bind_all(evento, self._marcar_interacao, add="+")
        self._rec_job_lote = None
        self._rec_build_assinatura = None
        self._rec_inicio_build = 0.0
        self._rec_render_signature = None
        self._rec_render_points = None
        self._rec_job = None
        self._cols_cartoes = 0
        self._cache_moeda = {}
        self._imagens_pendentes = []
        self._imagens_job = None
        img_edicao = desenhar_icone_edicao(48)
        self._icone_edicao = ctk.CTkImage(light_image=img_edicao, dark_image=img_edicao, size=(16, 16))
        img_desfazer = desenhar_icone_desfazer(48)
        self._icone_desfazer = ctk.CTkImage(light_image=img_desfazer, dark_image=img_desfazer, size=(16, 16))
        self._linhas_rec = []
        self._drag = None
        self._imagem_nova_rec = None
        self._caixa_nova_rec = None
        self._dias_nova = []
        self._intervalo_nova = None
        self._limite_nova = None
        self._stats_modo = "Semanas"

        # Iniciado com o Windows (--minimizado) e com a bandeja ligada: o celular só precisa do servidor,
        # então a janela nem é montada até a primeira vez que for aberta (o início fica bem mais leve).
        self._ui_construida = False
        self._ui_adiada = (
            "--minimizado" in sys.argv and bool(self._wifi_cfg.get("bandeja")) and bandeja.disponivel()
            and not self._aviso_recuperacao_dados
        )
        if self._ui_adiada:
            self.withdraw()
            self._revelar_janela(pintar=False)  # escondida de qualquer jeito; a transparência não pode ficar para quando abrir
            fechar_tela_de_abertura()
            logging.info("Iniciado na bandeja: a janela será montada só quando for aberta")
        else:
            self._construir()
            logging.info("Interface montada em %.0f ms", (time.perf_counter() - self._inicio_abertura) * 1000)
            # O CustomTkinter esconde e redesenha a janela ~200 ms depois de criada (para pintar a barra de título).
            # Com a interface cheia isso aparecia como um quadro escuro por cerca de 1 s; transparente, ninguém vê.
            self.after(ATRASO_REVELAR_MS, self._revelar_janela)
        self.after(200, self._processar_fila_ui)
        self.after(60_000, self._checar_reset)
        if self._aviso_recuperacao_dados:
            self.after(350, self._mostrar_aviso_recuperacao_dados)

    def _fora_da_tela(self):
        """Tira a janela da vista sem torná-la transparente: ela segue 'visível' para o Windows e é pintada."""
        try:
            self.wm_geometry(f"+{FORA_DA_TELA}+{FORA_DA_TELA}")
        except tk.TclError:
            logging.debug("Não foi possível mover a janela para fora da tela", exc_info=True)

    def _esta_fora_da_tela(self):
        try:
            return self.winfo_x() <= FORA_DA_TELA // 2
        except tk.TclError:
            return False

    def _na_tela(self):
        """Põe a janela, já pintada, na posição de antes de ir para a bandeja ou, na primeira vez, centralizada."""
        try:
            if self._posicao_janela is None:
                self.update_idletasks()
                x = max((self.winfo_screenwidth() - self.winfo_width()) // 2, 0)
                y = max((self.winfo_screenheight() - self.winfo_height()) // 2, 0)
                self._posicao_janela = (x, y)
            self.wm_geometry("+%d+%d" % self._posicao_janela)
        except tk.TclError:
            logging.debug("Não foi possível colocar a janela na tela", exc_info=True)

    def _esconder_ate_pronta(self):
        """A janela nasce fora da tela enquanto a interface é montada e o CustomTkinter redesenha a barra de título."""
        self._fora_da_tela()

    def _anotar_mapa(self, evento):
        """Guarda quando a janela foi exibida/escondida pela última vez (os widgets filhos também disparam <Map>)."""
        if evento.widget is self:
            self._ultimo_mapa = time.perf_counter()
            self._mapas += 1

    def _janela_calma(self, silencio=SILENCIO_JANELA_S):
        """True quando faz pelo menos `silencio` s que a janela não é escondida nem reexibida (o ajuste da barra de
        título do CustomTkinter, o ícone ou a bandeja podem refazê-la depois de a interface estar pronta)."""
        return time.perf_counter() - self._ultimo_mapa >= silencio

    def _windows_set_titlebar_color(self, color_mode):
        """Cor escura/clara da barra de título no Windows SEM esconder e reexibir a janela.

        O CustomTkinter faz isso escondendo a janela (withdraw), mudando a cor e reexibindo (deiconify); cada
        ciclo descarta o desenho e obrigava a abertura a esperar a janela "assentar" (~0,6 a 1,3 s medidos no
        log). Aqui só se muda o atributo do DWM e se pede ao Windows que redesenhe a moldura. Se algo falhar,
        cai no ajuste original do CustomTkinter."""
        if sys.platform.startswith("win") and self._pintar_barra_de_titulo(color_mode):
            return None
        return super()._windows_set_titlebar_color(color_mode)

    def _pintar_barra_de_titulo(self, color_mode):
        valor = {"dark": 1, "light": 0}.get(str(color_mode).lower())
        if valor is None:
            return True  # modo desconhecido: nada a fazer (o original também não faz)
        try:
            import ctypes
            hwnd = ctypes.windll.user32.GetParent(self.winfo_id())
            dado = ctypes.c_int(valor)
            dwm = ctypes.windll.dwmapi
            for atributo in (20, 19):  # DWMWA_USE_IMMERSIVE_DARK_MODE (Windows 10 20H1+ e anteriores)
                if dwm.DwmSetWindowAttribute(hwnd, atributo, ctypes.byref(dado), ctypes.sizeof(dado)) == 0:
                    break
            # SWP_NOSIZE | SWP_NOMOVE | SWP_NOZORDER | SWP_NOACTIVATE | SWP_FRAMECHANGED: só redesenha a moldura
            ctypes.windll.user32.SetWindowPos(hwnd, 0, 0, 0, 0, 0, 0x0001 | 0x0002 | 0x0004 | 0x0010 | 0x0020)
            self._titulo_pintado_sem_esconder = True
            return True
        except Exception:
            logging.debug("Não foi possível pintar a barra de título sem esconder a janela", exc_info=True)
            return False

    def _barra_de_titulo_pronta(self):
        """No Windows o CustomTkinter pinta a barra de título por volta de 200 ms depois de criar a janela: ele a
        esconde, muda a cor e a reexibe. Quando termina, guarda o estado em que ela estava. Fora do Windows (ou se
        esse ajuste estiver desligado) não há o que esperar."""
        if not sys.platform.startswith("win") or getattr(self, "_deactivate_windows_window_header_manipulation", True):
            return True
        if getattr(self, "_titulo_pintado_sem_esconder", False):  # ver _windows_set_titlebar_color: nada a esperar
            return True
        return getattr(self, "_state_before_windows_set_titlebar_color", None) is not None

    def _revelar_janela(self, pintar=True, tentativas=0):
        """Torna a janela visível, já completa, em duas etapas. 1) espera o CustomTkinter terminar de pintar a barra
        de título e a janela ficar 0,25 s sem ser escondida/reexibida (até ~1,5 s), garante a transparência e deixa o Tk pintar a interface inteira; 2) 80 ms depois, pinta
        de novo (o que foi agendado com atraso curto pelos widgets) e só então revela. Revelar antes disso mostrava a
        janela meio desenhada (caixas escuras sem texto) por até ~1 s, só às vezes."""
        try:
            if not pintar:  # início na bandeja: a janela fica escondida, só a transparência é desfeita
                self.update_idletasks()  # escondida e fora da tela; _exibir_pintada a pinta e a coloca na tela ao abrir
            else:
                if tentativas < TENTATIVAS_REVELAR and not (self._barra_de_titulo_pronta() and self._janela_calma()):
                    self.after(INTERVALO_REVELAR_MS, lambda: self._revelar_janela(True, tentativas + 1))
                    return
                self._registrar_estado_da_abertura()
                self._fora_da_tela()  # a janela já nasce fora da tela; garante antes de pintar
                if self.state() == "withdrawn":  # o ajuste da barra de título a deixou escondida
                    self.deiconify()
                self.update()
                self.after(PINTURA_FINAL_MS, self._terminar_revelacao)
                return
        except tk.TclError:
            logging.debug("Não foi possível preparar a janela", exc_info=True)
        fechar_tela_de_abertura()
        logging.info("Janela visível %.0f ms depois de iniciar%s", (time.perf_counter() - self._inicio_abertura) * 1000,
                     _texto_desde_o_processo())

    def _terminar_revelacao(self):
        try:
            self.update()
        except tk.TclError:
            logging.debug("Não foi possível terminar de pintar a janela", exc_info=True)
        self._na_tela()
        fechar_tela_de_abertura()
        logging.info("Janela visível %.0f ms depois de iniciar%s", (time.perf_counter() - self._inicio_abertura) * 1000,
                     _texto_desde_o_processo())
        self._instalar_interceptador()

    def _registrar_estado_da_abertura(self):
        """Linha de diagnóstico no log: se a transparência ainda estava ligada e quantas tarefas do Tk estavam à espera."""
        try:
            pendentes = len(self.tk.splitlist(self.tk.call("after", "info")))
            logging.info("Abertura: posição %s, %d tarefas do Tk agendadas, estado %s, %d exibir/esconder da janela "
                         "(o último há %.0f ms), %.0f ms desde o início",
                         (self.winfo_x(), self.winfo_y()), pendentes, self.state(), self._mapas,
                         (time.perf_counter() - self._ultimo_mapa) * 1000,
                         (time.perf_counter() - self._inicio_abertura) * 1000)
        except Exception:
            logging.debug("Não foi possível registrar o estado da abertura", exc_info=True)

    def _mostrar_aviso_recuperacao_dados(self):
        """Informa ao usuário se o JSON principal precisou ser recuperado ou não pôde ser lido."""
        if self._aviso_recuperacao_dados:
            fechar_tela_de_abertura()  # não pode ficar por cima do aviso
            avisos.aviso(
                "Verificação dos dados", self._aviso_recuperacao_dados, parent=self
            )

    def agendar_ui(self, callback):
        """Solicita trabalho para a thread da interface sem chamar Tkinter de outra thread."""
        if not self._encerrando:
            self._fila_ui.put(callback)

    def _processar_fila_ui(self):
        """Executa na thread principal os callbacks enfileirados por rede, bandeja e controle local."""
        if self._encerrando:
            return
        for _ in range(100):  # evita que uma fila grande monopolize a interface
            try:
                callback = self._fila_ui.get_nowait()
            except queue.Empty:
                break
            try:
                callback()
            except Exception:
                logging.exception("Falha ao executar uma solicitação enfileirada para a interface")
            if self._encerrando:
                return
        self.after(self._intervalo_fila_ui(), self._processar_fila_ui)

    def _intervalo_fila_ui(self):
        """Confere a fila a cada 100 ms, com a janela visível ou escondida na bandeja. Era 200/500 ms: abrir o
        programa de novo (ou clicar no ícone da bandeja) esperava até meio segundo só para ser notado. Cada conferência
        é só uma leitura de fila vazia, sem custo perceptível."""
        return INTERVALO_FILA_MS

    def report_callback_exception(self, exc, val, tb):
        """Tratamento do Tkinter: erros de comandos da interface vão para log.txt."""
        logging.error("Erro em callback do Tkinter", exc_info=(exc, val, tb))

    def _iniciar_bandeja(self):
        """Com a opção ligada, mostra o ícone na bandeja; iniciado com o Windows (--minimizado), já abre escondido."""
        if self._wifi_cfg.get("bandeja") and bandeja.disponivel() and self._bandeja is None:
            try:
                self._bandeja = bandeja.Bandeja(
                    TITULO, desenhar_moeda(64),
                    lambda: self.agendar_ui(self._mostrar), lambda: self.agendar_ui(self._sair),
                    ao_nova_tarefa=lambda: self.agendar_ui(self._nova_tarefa_pela_bandeja),
                    ao_sincronizar=(lambda: self.agendar_ui(self._atalho_sincronizar)) if self._wifi_server else None,
                )
                self._bandeja.iniciar()
            except Exception:
                logging.exception("Não foi possível iniciar o ícone da bandeja")
                self._bandeja = None
            self._atualizar_bandeja()
        if "--minimizado" in sys.argv and self._bandeja is not None:
            self.withdraw()
        elif self._ui_adiada and not self._ui_construida:
            self._mostrar()  # a bandeja não iniciou: sem ela não haveria como abrir a janela

    INTERVALO_LEMBRETE_MS = 60_000

    def _conferir_lembrete(self):
        """Uma vez por minuto: está na hora do lembrete diário? (Também refaz o texto do ícone da bandeja.)"""
        if self._encerrando:
            return
        try:
            self._atualizar_bandeja()
            if lembrete_pc.esta_na_hora(self._wifi_cfg):
                self._mostrar_lembrete()
            self._lembrar_tarefas()
            self._conferir_resumo_semana()
        except Exception:
            logging.exception("Falha ao conferir o lembrete diário")
        self.after(self.INTERVALO_LEMBRETE_MS, self._conferir_lembrete)

    def _mostrar_lembrete(self):
        """Mostra o lembrete de hoje (se faltar algo) e anota o dia, para não repetir."""
        from datetime import date
        from wifi_sync import salvar_configuracao
        hoje = date.today()
        self._wifi_cfg["lembrete_dia"] = hoje.isoformat()
        salvar_configuracao(self._wifi_cfg_caminho, self._wifi_cfg)
        mensagem = lembrete_pc.texto(self.dados, hoje)
        if not mensagem:
            return None
        if self._bandeja is not None and self._bandeja.notificar(TITULO, mensagem):
            return "bandeja"
        if self._ui_construida and self._visivel_para_o_usuario():
            self._avisar(mensagem, ms=15000)
            self.bell()
            return "janela"
        return None

    # ---- atualização do programa (atualizador_pc.py) ----

    def _mostrar_estado_atualizacao(self, texto, info=None):
        self._texto_atualizacao = texto
        self._info_atualizacao = info
        var = getattr(self, "var_atualizacao", None)
        if var is not None:
            try:
                var.set(texto)
                botao = self.btn_instalar_atualizacao
                if info:
                    botao.configure(text=f"Baixar e instalar {info['versao']}", state="normal")
                    botao.pack(side="left", padx=(8, 0))
                else:
                    botao.pack_forget()
            except Exception:
                logging.debug("A tela de configurações não está montada", exc_info=True)

    def _ler_campos_atualizacao(self):
        repo = atualizador_pc.normalizar_repo(self.ent_atu_repo.get())
        token = self.ent_atu_token.get().strip()
        if not repo or not token:
            self._mostrar_estado_atualizacao("Preencha o repositório (dono/nome) e o token.")
            return None
        if {"repo": repo, "token": token} != {k: self._atualizacao_cfg.get(k) for k in ("repo", "token")}:
            self._atualizacao_cfg.update(repo=repo, token=token)
            atualizador_pc.salvar_config(self._atualizacao_cfg_caminho, self._atualizacao_cfg)
        return repo, token

    def _buscar_atualizacao(self, automatico=False):
        if automatico:
            repo, token = self._atualizacao_cfg.get("repo"), self._atualizacao_cfg.get("token")
            if not repo or not token:
                return
        else:
            campos = self._ler_campos_atualizacao()
            if not campos:
                return
            repo, token = campos
            self._mostrar_estado_atualizacao("Procurando…")

        def trabalho():
            try:
                info, texto = atualizador_pc.procurar_atualizacao(repo, token, VERSAO)
            except atualizador_pc.ErroAtualizacao as erro:
                info, texto = None, f"Não consegui procurar: {erro}."
            except Exception as erro:
                logging.exception("Falha ao procurar atualização")
                info, texto = None, f"Não consegui procurar ({erro})."
            self.agendar_ui(lambda: self._resultado_busca(info, texto, automatico))
        threading.Thread(target=trabalho, daemon=True, name="procurar-atualizacao").start()

    def _resultado_busca(self, info, texto, automatico):
        if automatico and not info:
            return  # a conferência diária só fala quando há novidade
        self._mostrar_estado_atualizacao(texto, info)
        if automatico and info:
            aviso = f"Versão nova do programa: {info['versao']}. Instale em Configurações > Atualização do programa."
            if self._bandeja is not None and self._bandeja.notificar(TITULO, aviso):
                return
            if self._ui_construida:
                self._avisar(aviso, ms=15000)

    def _conferir_atualizacao_do_dia(self):
        from datetime import date
        hoje = date.today().isoformat()
        if self._encerrando or self._atualizacao_cfg.get("conferido_em") == hoje:
            return
        if self._atualizacao_cfg.get("token"):
            self._atualizacao_cfg["conferido_em"] = hoje
            atualizador_pc.salvar_config(self._atualizacao_cfg_caminho, self._atualizacao_cfg)
            self._buscar_atualizacao(automatico=True)

    def _instalar_atualizacao(self):
        info = self._info_atualizacao
        if not info or self._atualizando:
            return
        if not atualizador_pc.instalacao_possivel():
            self._mostrar_estado_atualizacao(
                "A instalação automática só funciona no .exe. Abrindo a página do Release no navegador.", info)
            if info.get("pagina"):
                import webbrowser
                webbrowser.open(info["pagina"])
            return
        campos = self._ler_campos_atualizacao()
        if not campos:
            return
        repo, token = campos
        self._atualizando = True
        self.btn_instalar_atualizacao.configure(state="disabled")
        destino = tempfile.gettempdir()

        def progresso(feito, total):
            if total:
                pct = int(feito * 100 / total)
                self.agendar_ui(lambda: self.var_atualizacao.set(f"Baixando a versão {info['versao']}… {pct}%"))

        def trabalho():
            try:
                zips = atualizador_pc.baixar_atualizacao(repo, token, info, destino,
                                                         atualizador_pc.pasta_instalada(), progresso)
                atualizador_pc.iniciar_instalacao(zips)
            except Exception as erro:
                logging.exception("Falha ao baixar/instalar a atualização")
                texto = str(erro) if isinstance(erro, atualizador_pc.ErroAtualizacao) else repr(erro)

                def falhou():
                    self._atualizando = False
                    self._mostrar_estado_atualizacao(f"Não consegui atualizar: {texto}.", info)
                self.agendar_ui(falhou)
                return
            self.agendar_ui(self._fechar_para_atualizar)
        threading.Thread(target=trabalho, daemon=True, name="baixar-atualizacao").start()

    def _fechar_para_atualizar(self):
        logging.info("Fechando para instalar a atualização")
        self._sair()

    def _lembrar_tarefas(self):
        """Lembretes das tarefas que têm hora própria (uma vez por dia cada uma)."""
        from datetime import date
        from wifi_sync import salvar_configuracao
        tarefas = lembrete_pc.tarefas_na_hora(self.dados, self._wifi_cfg)
        if not tarefas:
            return None
        lembrete_pc.anotar_avisados(self._wifi_cfg, tarefas, date.today())
        salvar_configuracao(self._wifi_cfg_caminho, self._wifi_cfg)
        mensagem = lembrete_pc.texto_tarefas(tarefas)
        if self._bandeja is not None and self._bandeja.notificar(TITULO, mensagem):
            return "bandeja"
        if self._ui_construida and self._visivel_para_o_usuario():
            self._avisar(mensagem, ms=15000)
            self.bell()
            return "janela"
        return None

    def _alternar_lembretes_tarefas(self):
        from wifi_sync import salvar_configuracao
        self._wifi_cfg["lembretes_tarefas"] = bool(self.var_lembretes_tarefas.get())
        salvar_configuracao(self._wifi_cfg_caminho, self._wifi_cfg)

    # ---- atalho global (Ctrl+Alt+T) e sons ----

    def _ligar_atalho_global(self):
        """Registra o Ctrl+Alt+T. Devolve None se deu certo ou o motivo de não ter dado."""
        if self._atalho_global is not None:
            return None
        atalho = atalho_global.AtalhoGlobal(lambda: self.agendar_ui(self._nova_tarefa_pela_bandeja))
        if atalho.iniciar():
            self._atalho_global = atalho
            return None
        logging.warning("Atalho global indisponível: %s", atalho.erro)
        return atalho.erro

    def _desligar_atalho_global(self):
        if self._atalho_global is not None:
            self._atalho_global.parar()
            self._atalho_global = None

    def _alternar_atalho_global(self):
        from wifi_sync import salvar_configuracao
        ligar = bool(self.var_atalho_global.get())
        if ligar:
            erro = self._ligar_atalho_global()
            if erro:
                self.var_atalho_global.set(False)
                avisos.aviso(TITULO, f"Não deu para ligar o atalho: {erro}.")
                return
        else:
            self._desligar_atalho_global()
        self._wifi_cfg["atalho_global"] = ligar
        salvar_configuracao(self._wifi_cfg_caminho, self._wifi_cfg)

    def _alternar_som(self):
        from wifi_sync import salvar_configuracao
        self.som.ligado = bool(self.var_som.get())
        self._wifi_cfg["som"] = self.som.ligado
        salvar_configuracao(self._wifi_cfg_caminho, self._wifi_cfg)
        self.som.tocar("marcar")  # amostra

    def _nova_tarefa_pela_bandeja(self):
        self._mostrar()
        self.after(50, self._atalho_nova_tarefa)

    def _atualizar_bandeja(self):
        """Pontos e o que falta hoje no texto do ícone da bandeja."""
        if getattr(self, "_bandeja", None) is None:
            return
        try:
            from datetime import date
            hoje = date.today()
            faltam = sum(1 for t in self.dados._diarias_do_dia(hoje)
                         if not t.get("concluida") and not t.get("resgate_pendente") and not t.get("arquivada"))
            texto = bandeja.resumo(TITULO, self.dados.pontos, faltam, self.dados.quantas_aguardando_resgate())
        except Exception:
            logging.debug("Não consegui montar o resumo da bandeja", exc_info=True)
            texto = TITULO
        try:
            self._bandeja.definir_titulo(texto)
        except Exception:
            logging.debug("Não consegui mudar o texto do ícone da bandeja", exc_info=True)

    def _parar_bandeja(self):
        if self._bandeja is not None:
            self._bandeja.parar()
            self._bandeja = None

    def _mostrar(self):
        if self._wifi_server:  # reabrir a janela (ex.: pela bandeja) também chama o celular para sincronizar
            self._wifi_server.acordar_celulares()
        if not self._ui_construida:
            self._construir()
        self._exibir_pintada()
        self._instalar_interceptador()
        self.lift()
        try:
            self.focus_force()
        except Exception:
            logging.debug("Ignorado em _mostrar (ui_core.py)", exc_info=True)

    def _exibir_pintada(self):
        """Reabre a janela escondida (bandeja) sem mostrar o quadro preto: o Windows descarta o desenho da janela
        escondida, e reexibi-la à vista deixava ~0,25 s de caixas pretas enquanto o Tk repintava tudo. Então ela volta
        fora da tela, o Tk pinta, e só depois entra na posição. Janela já visível: nada a fazer."""
        if self._minimizada_falsa:  # minimizada por _minimizar_sem_preto: segue pintada, só falta voltar para a posição
            self._restaurar_minimizacao_falsa()
            return
        if self._janela_oculta.escondida:  # escondida por _esconder_na_bandeja: segue pintada, só falta aparecer
            self._na_tela()
            self.update_idletasks()  # a posição vale antes de a janela aparecer
            self._janela_oculta.mostrar()
            return
        if self.state() != "withdrawn":
            self.deiconify()
            if self._esta_fora_da_tela():  # reaberta no meio da abertura: não deixar a janela fora da vista
                self._na_tela()
            return
        try:
            self._fora_da_tela()
            self.deiconify()
            self.update()
            self.after(60, self._terminar_revelacao)
        except tk.TclError:
            logging.debug("Não foi possível reabrir a janela fora da tela", exc_info=True)
            self._na_tela()
            self.deiconify()

    def _esconder_na_bandeja(self):
        """Esconde a janela com a bandeja ligada. O withdraw() faz o Windows descartar o desenho, e reabrir a janela
        mostrava ~1 s de quadro preto e meio pintado (medido em 26/11/2026). Por isso ela só é encoberta (cloak do
        DWM) e levada para fora da tela, sem deixar de existir; reabrir é instantâneo. Sem cloak (outro sistema,
        --sem-cloak, falha do DWM), volta ao withdraw() de sempre."""
        if self._janela_oculta.esconder():
            self._fora_da_tela()
        else:
            self.withdraw()

    def _instalar_interceptador(self):
        """Passa a tratar o minimizar (botão da janela e da barra de tarefas) sem descartar o desenho da janela."""
        self._interceptador.instalar()
        if self._interceptador.instalado and not self._vigia_ligada:
            self._vigia_ligada = True
            self.after(VIGIA_ATIVACAO_MS, self._vigiar_ativacao)

    def _vigiar_ativacao(self):
        """Faz a restauração pedida pelo WNDPROC. O procedimento da janela roda DENTRO do laço de eventos do Tcl, e
        qualquer chamada ao Tk de lá (como o after_idle que havia aqui) zera o estado interno do _tkinter; o próximo
        retorno do Tcl para o Python na mesma rodada falha e o Python aborta (0xc0000409 em ucrtbase.dll, sem
        traceback). Por isso o WNDPROC só levanta esta bandeira, e quem mexe no Tk é este laço, fora dele."""
        if self._encerrando:
            return
        try:
            if self._ativacao_pendente:
                self._ativacao_pendente = False
                self._restaurar_minimizacao_falsa()
        except tk.TclError:
            logging.debug("Não foi possível restaurar a janela ativada", exc_info=True)
        except Exception:
            logging.exception("Erro ao restaurar a janela minimizada")
        self.after(VIGIA_ATIVACAO_MS, self._vigiar_ativacao)

    def _minimizar_sem_preto(self):
        """Chamado quando a janela vai ser minimizada. Minimizar de verdade faz o Windows descartar o desenho, e
        restaurar mostrava ~0,25 s de janela preta e pintada aos pedaços (vídeo de 28/11/2026). Então ela só vai para
        fora da tela, sem deixar de existir. True = tratado aqui (o Windows não minimiza); False = deixe o Windows."""
        if self._minimizada_falsa:
            return True
        try:
            if self.state() != "normal":  # maximizada ou já minimizada/escondida: vale o comportamento do Windows
                return False
            if not self._esta_fora_da_tela():
                self._posicao_janela = (self.winfo_x(), self.winfo_y())
        except tk.TclError:
            logging.debug("Não foi possível guardar a posição da janela ao minimizar", exc_info=True)
            return False
        self._fora_da_tela()
        self._minimizada_falsa = True
        logging.info("Janela minimizada sem descartar o desenho (fora da tela); posição guardada %s, tamanho %sx%s",
                     self._posicao_janela, self.winfo_width(), self.winfo_height())
        return True

    def _restaurar_minimizacao_falsa(self):
        if not self._minimizada_falsa:
            return
        self._minimizada_falsa = False
        logging.info("Restaurando a janela minimizada para %s", self._posicao_janela)
        self._na_tela()
        logging.info("Posição pedida; esperando o Tk aplicá-la")
        self.update_idletasks()  # a posição vale antes de a janela aparecer
        logging.info("Janela restaurada da minimização, já pintada")

    def _ao_ativar_janela(self):
        """A janela foi ativada (clique no botão da barra, Alt+Tab): se estava minimizada sem descartar, volta."""
        if self._minimizada_falsa:
            logging.info("Janela ativada enquanto minimizada: restauração pedida")
            self._ativacao_pendente = True  # só isto: nenhuma chamada ao Tk aqui (veja _vigiar_ativacao)
            return True
        return False

    def _visivel_para_o_usuario(self):
        """winfo_viewable() com a janela encoberta continua verdadeiro; para avisos e animações ela está escondida."""
        return bool(self.winfo_viewable()) and not self._janela_oculta.escondida and not self._minimizada_falsa

    def _fechar(self):
        """O X da janela: com a bandeja ligada só esconde (o programa segue sincronizando); senão encerra."""
        logging.info("Pedido para fechar a janela (X): bandeja %s, minimizada sem descartar=%s",
                     "ligada" if self._bandeja is not None and self._bandeja.ativa else "desligada", self._minimizada_falsa)
        if self._bandeja is not None and self._bandeja.ativa:
            # Guarda onde a janela estava para reabri-la no mesmo lugar (se ainda não saiu de fora da tela, centraliza).
            try:
                if not self._esta_fora_da_tela():
                    self._posicao_janela = (self.winfo_x(), self.winfo_y())
            except tk.TclError:
                logging.debug("Não foi possível guardar a posição da janela", exc_info=True)
            self._esconder_na_bandeja()
            return
        self._sair()

    def _sair(self):
        # Quem chamou fica no log: um encerramento sem esta linha foi uma queda, não um "sair" do programa.
        logging.info("Encerrando o programa", stack_info=True)
        self._encerrando = True
        self._interceptador.remover()
        self._desligar_atalho_global()
        try:
            if self._wifi_server:
                self._wifi_server.fechar()
            self._controle.fechar()
            self._parar_bandeja()
        finally:
            self._esperar_disco_ao_fechar()
            self.destroy()

    def _esperar_disco_ao_fechar(self, limite_s=30.0):
        """O que ainda está a caminho do disco termina antes de fechar. Espera em pedaços e deixa o Tk trabalhar no
        meio: se a coleta de lixo do Python cair na linha do gravador e precisar do Tk (que só roda nesta linha),
        as duas não ficam esperando uma pela outra."""
        import gc
        gc.collect()  # o lixo do Tk morre aqui, na linha principal
        fim = time.monotonic() + limite_s
        while not self.dados.esperar_disco(0.05):
            if time.monotonic() > fim:
                logging.warning("Gravação dos dados ainda não tinha terminado ao fechar")
                return
            try:
                self.update()
            except tk.TclError:
                self.dados.esperar_disco(max(0.0, fim - time.monotonic()))
                return

    def _alternar_bandeja(self):
        ligado = bool(self.var_bandeja.get())
        self._wifi_cfg["bandeja"] = ligado
        from wifi_sync import salvar_configuracao
        salvar_configuracao(self._wifi_cfg_caminho, self._wifi_cfg)
        if ligado:
            self._iniciar_bandeja()
        else:
            self._parar_bandeja()
            if self.var_autostart.get():
                self.var_autostart.set(False)
                bandeja.definir_inicio_automatico(False)

    def _alternar_lembrete(self):
        from wifi_sync import salvar_configuracao
        self._wifi_cfg["lembrete"] = bool(self.var_lembrete.get())
        if self._wifi_cfg["lembrete"] and lembrete_pc.esta_na_hora(self._wifi_cfg):
            self._wifi_cfg["lembrete_dia"] = _hoje_iso()  # ligado depois da hora: começa amanhã
        salvar_configuracao(self._wifi_cfg_caminho, self._wifi_cfg)

    def _trocar_hora_lembrete(self, rotulo):
        from wifi_sync import salvar_configuracao
        self._wifi_cfg["hora_lembrete"] = int(str(rotulo).split(":")[0])
        salvar_configuracao(self._wifi_cfg_caminho, self._wifi_cfg)

    def _alternar_autostart(self):
        ligado = bool(self.var_autostart.get())
        if ligado and not self.var_bandeja.get():
            self.var_bandeja.set(True)
            self._alternar_bandeja()
        if not bandeja.definir_inicio_automatico(ligado):
            self.var_autostart.set(not ligado)
            avisos.aviso(TITULO, "Não foi possível alterar o início com o Windows.")

    def moeda(self, tam=16, sobre_destaque=False):
        """Imagem da moeda de pontos no tamanho pedido (com cache). No tema Cyberpunk, "€$" em amarelo, como no
        celular (trocar o tema remonta a janela e esvazia o cache). `sobre_destaque`: vai num botão pintado com a
        cor de destaque; no Cyberpunk (botões amarelos) o "€$" sai preto para não sumir."""
        chave = (tam, sobre_destaque)
        if chave not in self._cache_moeda:
            if cyberpunk_ativo():
                img, larg = desenhar_eurodolar(tam, cor=CYBER_PRETO if sobre_destaque else None)
                self._cache_moeda[chave] = ctk.CTkImage(light_image=img, dark_image=img, size=(larg, tam))
            else:
                img = desenhar_moeda(tam * 3)
                self._cache_moeda[chave] = ctk.CTkImage(light_image=img, dark_image=img, size=(tam, tam))
        return self._cache_moeda[chave]

    def icone_glifo(self, glifo, apagado=False, destaque=False, tam=16):
        """Imagem suave para os símbolos de texto dos botões (★ ☆ ✕ ✎ ◀ ▶ ↶), ou None se `glifo` não for um deles.
        `apagado` = botão desativado; `destaque` = cor de meta (dourado) na estrela. Claro e escuro ficam certos."""
        if glifo == "✎":
            return self._icone_edicao
        if glifo == "↶":
            return self._icone_desfazer
        nomes = {"★": "estrela", "☆": "estrela_vazia", "✕": "x", "◀": "seta_esq", "▶": "seta_dir", "ⓘ": "info"}
        nome = nomes.get(glifo)
        if nome is None:
            return None
        cache = self.__dict__.setdefault("_cache_glifos", {})
        chave = (nome, apagado, destaque, tam)
        if chave not in cache:
            if destaque:
                claro = escuro = (245, 197, 24)
            elif apagado:
                claro, escuro = (150, 150, 150), (100, 100, 100)
            else:
                claro, escuro = (35, 35, 35), (229, 229, 229)
            img_claro = desenhar_icone_simples(nome, claro, tam * 3)
            img_escuro = desenhar_icone_simples(nome, escuro, tam * 3)
            cache[chave] = ctk.CTkImage(light_image=img_claro, dark_image=img_escuro, size=(tam, tam))
        return cache[chave]

    def chama(self, tam=18):
        """Imagem da chama da sequência no tamanho pedido (com cache)."""
        cache = self.__dict__.setdefault("_cache_chama", {})
        if tam not in cache:
            img = desenhar_chama(tam * 3)
            cache[tam] = ctk.CTkImage(light_image=img, dark_image=img, size=(tam, tam))
        return cache[tam]

    def icone_aba(self, nome, tam=18, selecionada=False):
        """Ícone da aba na cor de destaque (mais escura quando a aba está selecionada)."""
        cor = cor_destaque(self.dados.d["config"]["tema"])
        if selecionada:
            cor = _escurecer(cor, 0.6)
        chave = (nome, cor, tam)
        if chave not in self._cache_icones:
            img = desenhar_icone_aba(nome, cor, tam * 3)
            self._cache_icones[chave] = ctk.CTkImage(light_image=img, dark_image=img, size=(tam, tam))
        return self._cache_icones[chave]

    def _menu_na_lateral(self):
        """Menu principal à esquerda (padrão) ou em cima, como nas versões antigas (preferência deste aparelho)."""
        return getattr(self, "_wifi_cfg", {}).get("menu", "esquerda") != "topo"

    def _atualizar_icones_abas(self, *_):
        """Atualiza os ícones da barra de navegação (entre o cabeçalho e o painel de conteúdo)."""
        try:
            atual = self.abas.get()
            barra = getattr(self, "_nav_abas", None)
            if barra is not None:
                escurece = getattr(barra, "ICONE_ESCURO_NA_SELECAO", True)
                tam = 20 if isinstance(barra, BarraLateral) else 18
                for nome, botao in barra._buttons_dict.items():
                    botao.configure(image=self.icone_aba(nome, tam, escurece and nome == atual), compound="left")
        except Exception:
            logging.exception("Não foi possível atualizar os ícones da navegação")

    def _selecionar_aba_navegacao(self, nome):
        """Liga a barra de navegação externa à aba de conteúdo correspondente."""
        try:
            self.abas.set(nome)
            barra = getattr(self, "_nav_abas", None)
            if barra is not None and barra.get() != nome:  # aberta por atalho/código: o menu também marca a aba
                barra.set(nome)
            self._aba_mudou()
        except Exception:
            logging.exception("Não foi possível abrir a aba %s", nome)

    def _aba_mudou(self):
        """Atualiza os ícones e só desenha o conteúdo da aba que o usuário acabou de abrir."""
        self._atualizar_icones_abas()
        try:
            nome = self.abas.get()
        except Exception:
            return
        self._garantir_aba(nome)
        self._renderizar_aba(nome)

    @medir_tempo_ui
    def _garantir_aba(self, nome):
        """Monta o conteúdo da aba na primeira vez que ela é aberta (as abas são criadas vazias)."""
        if nome in self._abas_montadas or nome not in self._abas_visiveis:
            return
        construtor = self._construtores_abas.get(nome)
        if construtor is None:
            return
        construtor(self.abas.tab(nome))
        self._abas_montadas.add(nome)
        self._abas_sujas.add(nome)

    def _renderizar_aba(self, nome):
        if nome not in self._abas_sujas:
            return
        try:
            if nome == "Tarefas" and self.lista_tarefas is not None:
                self._render_tarefas(self.lista_tarefas, self._filtro_tipo_tarefas)
            elif nome == "Recompensas" and self.lista_rec is not None:
                self._render_recompensas()
            elif nome == "Estatísticas" and self.frm_stats is not None:
                self._render_estatisticas()
            elif nome == "Histórico" and self.lista_hist is not None:
                self._render_historico()
            # Configurações mantém os campos editáveis; não os destrói num refresh geral.
            self._abas_sujas.discard(nome)
        except Exception:
            logging.exception("Falha ao atualizar a aba %s", nome)
            # Permite tentar novamente quando a aba for aberta outra vez.
            self._abas_sujas.add(nome)

    def _definir_icone_janela(self):
        """Troca o ícone padrão do CustomTkinter pela moeda (só tem efeito no Windows)."""
        try:
            caminho = caminho_icone()
            self.iconbitmap(caminho)
            self.after(300, lambda: self._reaplicar_icone(caminho))
        except Exception:
            logging.debug("Ignorado em _definir_icone_janela (ui_core.py)", exc_info=True)

    def _reaplicar_icone(self, caminho):
        try:
            self.iconbitmap(caminho)
        except Exception:
            logging.debug("Ignorado em _reaplicar_icone (ui_core.py)", exc_info=True)

    @staticmethod
    def _cor(par):
        """Escolhe a cor do modo atual (claro/escuro) de um par (claro, escuro)."""
        return cor_do_modo(par)

    @medir_tempo_ui
    def _construir(self, aba_atual=None):
        """(Re)cria a interface inteira com o tema e a ordem de abas atuais."""
        self._cache_moeda = {}  # moeda ou "€$" (Cyberpunk): segue o tema que está sendo aplicado
        if self._aquecer_job:
            self.after_cancel(self._aquecer_job)
            self._aquecer_job = None
        if self._banner_job:
            self.after_cancel(self._banner_job)
            self._banner_job = None
        if self._aviso_job:
            self.after_cancel(self._aviso_job)
            self._aviso_job = None
        if self._rec_job:
            self.after_cancel(self._rec_job)
            self._rec_job = None
        # Cancela imagens agendadas antes de destruir os widgets antigos durante
        # a troca de tema ou reconstrução da janela.
        try:
            self._cancelar_cargas_imagem()
        except Exception:
            logging.exception("Falha ao cancelar carregamentos de imagem antes de reconstruir a interface")
        for w in self.winfo_children():
            w.destroy()
        self._imagem_nova_rec = None
        self._caixa_nova_rec = None
        self._dias_nova = []
        self._intervalo_nova = None
        self._limite_nova = None
        aplicar_tema(self.dados.d["config"]["tema"])
        self.configure(fg_color=self._fg_color)  # a janela repinta o fundo (o modo pode não ter mudado, só o fundo)
        self._montar_cabecalho()
        self._montar_abas(aba_atual)
        self._ui_construida = True
        self.atualizar()
        self._aquecer_job = self.after(AQUECER_ABAS_MS, self._aquecer_proxima_aba)

    def _marcar_interacao(self, _evento=None):
        self._ultima_interacao = time.perf_counter()

    def _aquecer_proxima_aba(self):
        """Monta (e desenha) em segundo plano uma aba que ainda não foi aberta, para o primeiro clique nela ser
        imediato. Uma por vez, com pausa entre elas, e só com o mouse e o teclado parados."""
        self._aquecer_job = None
        if self._encerrando or not self._ui_construida:
            return
        try:
            atual = self.abas.get()
        except Exception:
            return
        pendentes = [n for n in self.dados.d["config"]["ordem_abas"]
                     if n in self._abas_visiveis and n != atual
                     and (n not in self._abas_montadas or n in self._abas_sujas)]
        if not pendentes:
            return
        if (time.perf_counter() - self._ultima_interacao < AQUECER_OCIOSO_S
                or self._rec_gerador is not None):  # alguém usando, ou recompensas ainda em lotes: depois
            self._aquecer_job = self.after(AQUECER_INTERVALO_MS, self._aquecer_proxima_aba)
            return
        nome = pendentes[0]
        try:
            self._garantir_aba(nome)
            self._renderizar_aba(nome)
        except Exception:
            logging.exception("Falha ao preparar a aba %s em segundo plano", nome)
            return
        self._aquecer_job = self.after(AQUECER_INTERVALO_MS, self._aquecer_proxima_aba)

    def _reconstruir(self, aba_atual=None):
        # adiado para não destruir o widget que acabou de disparar o comando
        self.after(10, lambda: self._construir(aba_atual))

    def _montar_cabecalho(self):
        self.topo = ctk.CTkFrame(self, height=ALTURA_BANNER)
        self.topo.pack(fill="x", padx=12, pady=(12, 6))
        self.topo.pack_propagate(False)

        self._banner_pil = None
        self._lbl_banner = None
        self._banner_largura = 0
        banner = self.dados.d["config"]["tema"].get("banner")
        if banner:
            try:
                with Image.open(self.dados.caminho_imagem(banner)) as im:
                    self._banner_pil = im.convert("RGB")
            except Exception:
                logging.exception("Não foi possível carregar a imagem do cabeçalho")
                self._banner_pil = None
        com_banner = self._banner_pil is not None
        if com_banner:
            self._lbl_banner = ctk.CTkLabel(self.topo, text="")
            self._lbl_banner.place(x=0, y=0, relwidth=1, relheight=1)
            self.topo.bind("<Configure>", self._ao_redimensionar_topo)

        chip = ctk.CTkFrame(self.topo, corner_radius=raio_ui(12), fg_color=("gray85", "gray17") if com_banner else "transparent")
        chip.place(x=10, rely=0.5, anchor="w")
        ctk.CTkLabel(chip, text="Seus pontos", font=ctk.CTkFont(family="Roboto", size=14)).pack(side="left", padx=(14, 6), pady=8)
        ctk.CTkLabel(chip, text="", image=self.moeda(32)).pack(side="left", padx=(0, 6))
        self.lbl_pontos = ctk.CTkLabel(chip, text="0", font=ctk.CTkFont(family="Roboto", size=28, weight="bold"))
        self.lbl_pontos.pack(side="left", padx=(0, 14))

        # Sequência, meta e aviso só são montados na primeira vez que aparecem (com o bônus desligado, sem meta e
        # sem aviso, o cabeçalho fica só com o essencial); os quadros sem cor própria são tk.Frame comuns.
        self._chip_pontos = chip
        self._com_banner = com_banner
        self.frm_seq = self.meta_box = self.aviso = None
        self._seq_visivel = False
        self._meta_falta_visivel = False
        self._meta_imagem_atual = None

    def _garantir_sequencia(self):
        if self.frm_seq is not None:
            return
        self.frm_seq = quadro_leve(self._chip_pontos)
        self.lbl_seq = ctk.CTkLabel(self.frm_seq, text="", font=ctk.CTkFont(family="Roboto", size=14, weight="bold"), anchor="w")
        self.lbl_seq.pack(anchor="w")
        box_info = quadro_leve(self.frm_seq)
        box_info.pack(anchor="w")
        self.lbl_seq_info = ctk.CTkLabel(box_info, text="", font=ctk.CTkFont(family="Roboto", size=12), text_color=("gray30", "gray72"), anchor="w")
        self.lbl_seq_info.pack(side="left")
        self.lbl_seq_moeda = ctk.CTkLabel(box_info, text="", image=self.moeda(14))  # só aparece com "bônus +N"
        self.barra_seq = ctk.CTkProgressBar(self.frm_seq, width=170, height=6)  # recorrentes de hoje já feitas

    def _garantir_meta(self):
        """Meta em destaque (lado direito do cabeçalho; some quando não há meta)."""
        if self.meta_box is not None:
            return
        self.meta_box = ctk.CTkFrame(
            self.topo, corner_radius=raio_ui(12), fg_color=("gray85", "gray17") if self._com_banner else ("gray88", "gray22"),
        )
        # Miniatura da recompensa-meta à esquerda; nome e progresso ficam à direita.
        self.meta_conteudo = quadro_leve(self.meta_box)
        self.meta_conteudo.pack(fill="both", expand=True, padx=10, pady=4)
        self.lbl_meta_imagem = ctk.CTkLabel(
            self.meta_conteudo, text="", width=1, height=1, fg_color="transparent",
        )
        self.lbl_meta_imagem.pack(side="left", padx=0)
        self.meta_textos = quadro_leve(self.meta_conteudo)
        self.meta_textos.pack(side="left", fill="both", expand=True)
        self.lbl_meta_nome = ctk.CTkLabel(
            self.meta_textos, text="", font=ctk.CTkFont(family="Roboto", size=12, weight="bold"), anchor="w",
            height=18,
        )
        self.lbl_meta_nome.pack(fill="x", pady=(0, 1))
        linha_meta = quadro_leve(self.meta_textos)
        linha_meta.pack(fill="x")
        self.barra_meta = ctk.CTkProgressBar(linha_meta, width=190)
        self.barra_meta.pack(side="left")
        self.lbl_meta_txt = ctk.CTkLabel(
            linha_meta, text="", font=ctk.CTkFont(family="Roboto", size=12), image=self.moeda(14), compound="right"
        )
        self.lbl_meta_txt.pack(side="left", padx=(8, 0))
        # "faltam N · ~X semanas": o que falta para a meta e uma estimativa pelo ritmo das últimas 4 semanas
        self.lbl_meta_falta = ctk.CTkLabel(
            self.meta_textos, text="", font=ctk.CTkFont(family="Roboto", size=11), text_color=("gray30", "gray70"),
            anchor="w", height=16,
        )

    def _garantir_aviso(self):
        """Aviso temporário (bônus ganho etc.), no lado direito do cabeçalho."""
        if self.aviso is not None:
            return
        self.aviso = ctk.CTkFrame(self.topo, corner_radius=raio_ui(12), fg_color=("gray85", "gray17"))
        self.lbl_aviso = ctk.CTkLabel(self.aviso, text="", font=ctk.CTkFont(family="Roboto", size=13, weight="bold"))
        self.lbl_aviso.pack(side="left", padx=14, pady=8)
        self.lbl_aviso_moeda = ctk.CTkLabel(self.aviso, text="", image=self.moeda(18))

    def _ao_redimensionar_topo(self, _evento=None):
        largura = self.topo.winfo_width()
        if largura < 50 or largura == self._banner_largura:
            return
        if self._banner_job:
            self.after_cancel(self._banner_job)
        self._banner_job = self.after(120, self._render_banner)

    def _render_banner(self):
        self._banner_job = None
        if self._banner_pil is None or self._lbl_banner is None:
            return
        largura = self.topo.winfo_width()
        if largura < 50:
            return
        self._banner_largura = largura
        try:
            escala = ctk.ScalingTracker.get_window_scaling(self)
        except Exception:
            escala = 1.0
        img = ImageOps.fit(self._banner_pil, (largura, int(ALTURA_BANNER * escala)))
        self._banner_ctk = ctk.CTkImage(
            light_image=img, dark_image=img, size=(int(largura / escala), ALTURA_BANNER)
        )
        self._lbl_banner.configure(image=self._banner_ctk)

    def _montar_abas(self, aba_atual=None):
        self.lista_rec = self.lista_hist = None
        self.lista_tarefas = None
        self.frm_stats = None
        self._abas_montadas = set()
        self._rec_render_signature = None
        self._rec_render_points = None
        self._cancelar_render_rec()  # a lista antiga foi destruída: abandona a montagem em andamento
        self._rec_widgets = {}
        construtores = {
            "Tarefas": self._montar_aba_tarefas,
            "Recompensas": self._montar_aba_recompensas,
            "Estatísticas": self._montar_aba_estatisticas,
            "Histórico": self._montar_aba_historico,
            "Configurações": self._montar_aba_config,
        }
        ocultas = self.dados.d["config"]["abas_ocultas"]
        visiveis = [n for n in self.dados.d["config"]["ordem_abas"] if n not in ocultas]
        self._abas_visiveis = set(visiveis)
        self._abas_sujas = set(visiveis)

        # A navegação é um widget independente no fundo da janela: assim os botões
        # ficam inteiramente no intervalo entre o cabeçalho e o painel de conteúdo.
        self._nav_abas = None
        lateral = self._menu_na_lateral()
        if lateral:
            # Menu principal à esquerda (ícone + nome) e o conteúdo ao lado, abaixo do cabeçalho.
            corpo = ctk.CTkFrame(self, fg_color="transparent")
            corpo.pack(fill="both", expand=True, padx=12, pady=(6, 12))
            if visiveis:
                self._nav_abas = BarraLateral(
                    corpo, visiveis, self._selecionar_aba_navegacao, cor_destaque(self.dados.d["config"]["tema"]),
                )
                self._nav_abas.pack(side="left", fill="y", anchor="n", padx=(0, 10), pady=(2, 0))
            self.abas = PainelAbas(corpo)
            self.abas.pack(side="left", fill="both", expand=True)
        else:
            if visiveis:
                self._nav_abas = ctk.CTkSegmentedButton(
                    self, values=visiveis, command=self._selecionar_aba_navegacao, height=30,
                )
                self._nav_abas.pack(anchor="center", padx=12, pady=(3, 4))
            # Folga curta entre a barra de abas e o painel (antes eram 18 px + 24 px dentro do painel).
            self.abas = PainelAbas(self)
            self.abas.pack(fill="both", expand=True, padx=12, pady=(6, 12))
        self._construtores_abas = construtores
        for nome in visiveis:
            self.abas.add(nome)
        # Só a aba que vai aparecer é montada agora; as outras, na primeira vez que forem abertas.
        inicial = aba_atual if aba_atual in visiveis else (visiveis[0] if visiveis else None)
        if inicial is not None:
            self._garantir_aba(inicial)

        if aba_atual in visiveis:
            self.abas.set(aba_atual)
        try:
            if self._nav_abas is not None:
                self._nav_abas.set(self.abas.get())
        except Exception:
            logging.exception("Não foi possível sincronizar a seleção da barra de navegação")
        self._atualizar_icones_abas()

    def _titulo(self, parent, texto, primeiro=False, moeda=False):
        ctk.CTkLabel(
            parent, text=texto, font=ctk.CTkFont(family="Roboto", size=15, weight="bold"), anchor="w",
            image=self.moeda(18) if moeda else None, compound="right",
        ).pack(fill="x", pady=(0 if primeiro else 22, 8))

    def _backup_diario_seguro(self):
        """Uma cópia completa por dia; qualquer falha só vai para o log (nunca atrapalha o programa)."""
        try:
            self.dados.backup_diario()
        except Exception:
            logging.exception("Falha ao guardar a cópia diária dos dados")

    def _checar_reset(self):
        if self.dados.verificar_resets():
            self.atualizar()
        self._backup_diario_seguro()
        self.after(60_000, self._checar_reset)

    @staticmethod
    def _limpar(frame):
        for w in frame.winfo_children():
            w.destroy()

    def atualizar(self):
        """Atualiza os indicadores globais e invalida abas; desenha apenas a aba visível."""
        self._atualizar_bandeja()
        if not self._ui_construida:  # iniciado na bandeja: a janela ainda não existe
            return
        self.lbl_pontos.configure(text=str(self.dados.pontos))
        self._render_sequencia()
        self._render_meta()
        self._abas_sujas.update(self._abas_visiveis)
        try:
            ativa = self.abas.get()
        except Exception:
            return
        self._renderizar_aba(ativa)

    def atualizar_tarefas(self):
        """Atualiza os indicadores e a lista de tarefas (a lista é única, com filtros de estado e categoria)."""
        self._atualizar_bandeja()
        if not self._ui_construida:
            return
        self.lbl_pontos.configure(text=str(self.dados.pontos))
        self._render_sequencia()
        self._render_meta()
        self._abas_sujas.update(self._abas_visiveis)
        try:
            ativa = self.abas.get()
        except Exception:
            return
        if ativa != "Tarefas":
            return
        # A nova interface usa uma lista única com filtros de estado e categoria.
        # Redesenha uma vez só, e não uma vez para cada categoria alterada.
        if getattr(self, "lista_tarefas", None) is not None:
            self._render_tarefas(self.lista_tarefas, self._filtro_tipo_tarefas)
        self._abas_sujas.discard("Tarefas")
