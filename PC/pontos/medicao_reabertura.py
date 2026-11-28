"""Mede, na tela do Windows, como a janela reaparece depois de escondida (o quadro preto ao reabrir).

Uso (com o programa FECHADO, senão a cópia aberta é que reaparece):
    python main.py --medir-reabertura          (ou  "Lista de tarefas.exe" --medir-reabertura)

Por quê: as correções anteriores do quadro preto foram deduções que não deram para medir. Aqui o programa esconde e
reabre a própria janela de cinco jeitos, várias vezes cada, fotografa a região da janela na tela (como a gravação de
tela do Radeon faz) e conta, em cada reabertura, por quanto tempo a janela ficou à vista mas incompleta. No fim grava
medicao_reabertura.txt ao lado do log.txt e abre o arquivo. Nada disso roda no uso normal.

As estratégias:
  atual            o que o programa faz ao fechar para a bandeja e reabrir (cloak + fora da tela, ou withdraw se o cloak
                   não estiver disponível);
  withdraw         o jeito antigo: esconde (withdraw) e reabre fora da tela e depois na posição (comparação);
  so_fora_da_tela  não esconde: só leva a janela para fora da vista e traz de volta (diagnóstico: continua na barra);
  minimizar        iconify / deiconify (o minimizar do Windows: o do botão da barra de tarefas);
  minimizar_falso  o que o programa faz ao minimizar e restaurar pela barra de tarefas (fora da tela, sem minimizar);
  cloak            "esconde" pelo DWM (DWMWA_CLOAK): a janela segue existindo e pintada, mas some da tela;
  alfa             transparência (-alpha 0 e depois 0,99). Fica por último: liga o estilo de janela transparente.
"""
import logging
import os
import sys
import threading
import time

ESTRATEGIAS = ("atual", "withdraw", "so_fora_da_tela", "minimizar", "minimizar_falso", "cloak", "alfa")
RODADAS = 3
ESPERA_INICIAL_MS = 2500       # a janela precisa estar aberta e pintada antes de fotografar a referência
ESPERA_ESCONDIDA_MS = 700      # tempo com a janela escondida antes de reabrir
DURACAO_REABERTURA_MS = 1300   # tempo fotografando depois de pedir para reabrir
ESPERA_ENTRE_RODADAS_MS = 500
LIMITE_DIFERENCA = 8.0         # diferença média (0 a 255) abaixo da qual duas imagens contam como iguais
CLOAK = 13                     # DWMWA_CLOAK
FORA_DA_TELA = -20000
NOME_ARQUIVO = "medicao_reabertura.txt"


def classificar_quadro(dif_referencia, dif_fundo, limite=LIMITE_DIFERENCA):
    """'oculta' (só o fundo da tela), 'ok' (a janela completa) ou 'ruim' (à vista, mas preta ou meio pintada)."""
    if dif_fundo < limite:
        return "oculta"
    if dif_referencia < limite:
        return "ok"
    return "ruim"


def resumir_rodada(quadros, escondeu=True):
    """quadros: lista de (ms desde o pedido de reabrir, 'oculta'|'ok'|'ruim'), em ordem de tempo.
    escondeu: se a janela realmente sumiu da tela antes de ser reaberta (senão a rodada não prova nada)."""
    visiveis = [(t, e) for t, e in quadros if e != "oculta"]
    primeiro = visiveis[0][0] if visiveis else None
    pronto = None
    for i, (t, e) in enumerate(quadros):  # primeiro quadro 'ok' depois do qual todos os seguintes também são 'ok'
        if e == "ok" and all(x[1] == "ok" for x in quadros[i:]):
            pronto = t
            break
    ruins = sum(1 for _, e in quadros if e == "ruim")
    # Tempo à vista e incompleto: do primeiro quadro visível até o quadro estável (ou até o fim da captura).
    fim = pronto if pronto is not None else (quadros[-1][0] if quadros else 0)
    incompleta_ms = max(fim - primeiro, 0) if (primeiro is not None and ruins) else 0
    return {"primeiro_ms": primeiro, "pronto_ms": pronto, "ruins": ruins, "incompleta_ms": incompleta_ms,
            "quadros": len(quadros), "escondeu": escondeu}


def veredito(rodadas):
    """'sem pisca' só se nenhuma reabertura teve quadro ruim e todas chegaram a ficar prontas."""
    if not rodadas:
        return "sem dados"
    if any(not r.get("escondeu", True) for r in rodadas):
        return "NÃO ESCONDEU A JANELA (sem valor)"
    if any(r["pronto_ms"] is None for r in rodadas):
        return "não chegou a aparecer"
    if all(r["ruins"] == 0 for r in rodadas):
        return "SEM PISCA"
    return "pisca"


def montar_relatorio(resultados, info):
    linhas = ["Medição da reabertura da janela", ""]
    linhas += [f"{k}: {v}" for k, v in info.items()]
    linhas += ["", "Por estratégia (cada linha é uma reabertura):", ""]
    for nome in ESTRATEGIAS:
        rodadas = resultados.get(nome)
        if rodadas is None:
            continue
        linhas.append(f"{nome}: {veredito(rodadas)}")
        for i, r in enumerate(rodadas, 1):
            aparece = "-" if r["primeiro_ms"] is None else f"{r['primeiro_ms']:.0f} ms"
            pronto = "nunca" if r["pronto_ms"] is None else f"{r['pronto_ms']:.0f} ms"
            linhas.append(f"   {i}) aparece em {aparece}, completa em {pronto}, "
                          f"{r['ruins']} quadro(s) ruim(ns), {r['incompleta_ms']:.0f} ms incompleta "
                          f"({r['quadros']} quadros fotografados)")
        linhas.append("")
    linhas.append("Mande este arquivo (e o log.txt) para quem está corrigindo o quadro preto.")
    return "\n".join(linhas)


class _Capturador:
    """Fotografa a região da janela na tela, em uma linha de execução própria, e guarda as imagens pequenas."""

    def __init__(self, caixa):
        self.caixa = caixa
        self.quadros = []
        self._parar = threading.Event()
        self._thread = threading.Thread(target=self._laco, daemon=True, name="medicao-captura")

    def iniciar(self):
        self._thread.start()

    def _laco(self):
        from PIL import ImageGrab
        while not self._parar.is_set():
            try:
                t = time.perf_counter()
                img = ImageGrab.grab(bbox=self.caixa, include_layered_windows=True, all_screens=True).convert("L").resize((64, 48))
                self.quadros.append((t, img))
            except Exception:
                logging.debug("Falha ao fotografar a tela na medição", exc_info=True)
                time.sleep(0.01)

    def parar(self):
        self._parar.set()
        self._thread.join(timeout=2.0)
        return self.quadros


def _diferenca(a, b):
    from PIL import ImageChops, ImageStat
    return ImageStat.Stat(ImageChops.difference(a, b)).mean[0]


def _foto(caixa):
    from PIL import ImageGrab
    return ImageGrab.grab(bbox=caixa, include_layered_windows=True, all_screens=True).convert("L").resize((64, 48))


class Medicao:
    def __init__(self, app):
        self.app = app
        self.plano = []
        self.resultados = {}
        self.caixa = None
        self.posicao = None
        self.ref_cheia = None
        self.ref_fundo = None
        self.escondeu = True
        self.estrategia = None
        self.captura = None
        self.t0 = 0.0
        self.fps = []

    # --- janela -------------------------------------------------------------------------------------------------
    def _hwnd(self):
        import ctypes
        return ctypes.windll.user32.GetParent(self.app.winfo_id()) or self.app.winfo_id()

    def _cloak(self, ligado):
        import ctypes
        valor = ctypes.c_int(1 if ligado else 0)
        resultado = ctypes.windll.dwmapi.DwmSetWindowAttribute(self._hwnd(), CLOAK, ctypes.byref(valor), 4)
        if resultado:
            logging.info("Medição: o DWM recusou o cloak (HRESULT %#x)", resultado & 0xFFFFFFFF)

    def _esconder(self):
        app, est = self.app, self.estrategia
        if est == "atual":
            app._posicao_janela = self.posicao
            app._esconder_na_bandeja()
        elif est == "withdraw":
            app._posicao_janela = self.posicao
            app.withdraw()
        elif est == "so_fora_da_tela":
            app.wm_geometry(f"+{FORA_DA_TELA}+{FORA_DA_TELA}")
        elif est == "minimizar":
            app.iconify()
        elif est == "minimizar_falso":
            app._minimizar_sem_preto()
        elif est == "cloak":
            self._cloak(True)
        elif est == "alfa":
            app.attributes("-alpha", 0.0)
            app.withdraw()

    def _exibir(self):
        app, est = self.app, self.estrategia
        x, y = self.posicao
        if est in ("atual", "withdraw"):
            app._exibir_pintada()
        elif est == "so_fora_da_tela":
            app.wm_geometry(f"+{x}+{y}")
        elif est == "minimizar":
            app.deiconify()
        elif est == "minimizar_falso":
            app._ao_ativar_janela()
            app.update_idletasks()
            app.update()
        elif est == "cloak":
            self._cloak(False)
        elif est == "alfa":
            app.deiconify()
            app.update()
            app.after(150, lambda: app.attributes("-alpha", 0.99))

    def _restaurar(self):
        app = self.app
        try:
            if app._minimizada_falsa:  # sobra da estratégia "minimizar_falso"
                app._restaurar_minimizacao_falsa()
            if app._janela_oculta.escondida:  # a estratégia "atual" encobriu a janela: reabre pelo caminho do programa
                app._na_tela()
                app._janela_oculta.mostrar()
        except Exception:
            logging.debug("Medição: não foi possível reabrir a janela encoberta", exc_info=True)
        try:
            self._cloak(False)
        except Exception:
            logging.debug("Medição: não foi possível tirar o cloak", exc_info=True)
        try:
            if app.state() in ("withdrawn", "iconic"):
                app.deiconify()
            app.wm_geometry("+%d+%d" % self.posicao)
            app.update()
        except Exception:
            logging.debug("Medição: não foi possível restaurar a janela", exc_info=True)

    # --- roteiro ------------------------------------------------------------------------------------------------
    def iniciar(self):
        self.app.after(ESPERA_INICIAL_MS, self._preparar)

    def _preparar(self):
        app = self.app
        try:
            app.deiconify()
            app.lift()
            app.attributes("-topmost", True)
            app.update()
            self.posicao = (app.winfo_x(), app.winfo_y())
            x, y = app.winfo_rootx(), app.winfo_rooty()
            self.caixa = (x, y, x + app.winfo_width(), y + app.winfo_height())
            self.ref_cheia = _foto(self.caixa)
        except Exception:
            logging.exception("Medição: não foi possível preparar")
            return self._terminar(erro="não foi possível fotografar a janela (veja o log.txt)")
        self.plano = [(e, r) for e in ESTRATEGIAS for r in range(RODADAS)]
        self._proxima()

    def _proxima(self):
        if not self.plano:
            return self._terminar()
        self.estrategia, _ = self.plano.pop(0)
        try:
            self._esconder()
            self.app.update()
        except Exception:
            logging.exception("Medição: falha ao esconder (%s)", self.estrategia)
        self.app.after(ESPERA_ESCONDIDA_MS, self._reabrir)

    def _reabrir(self):
        try:
            self.ref_fundo = _foto(self.caixa)
            self.escondeu = _diferenca(self.ref_fundo, self.ref_cheia) >= LIMITE_DIFERENCA
            self.captura = _Capturador(self.caixa)
            self.captura.iniciar()
            time.sleep(0.05)
            self.t0 = time.perf_counter()
            self._exibir()
        except Exception:
            logging.exception("Medição: falha ao reabrir (%s)", self.estrategia)
        self.app.after(DURACAO_REABERTURA_MS, self._fim_da_rodada)

    def _fim_da_rodada(self):
        quadros = []
        try:
            for t, img in self.captura.parar():
                if t < self.t0:
                    continue
                estado = classificar_quadro(_diferenca(img, self.ref_cheia), _diferenca(img, self.ref_fundo))
                quadros.append(((t - self.t0) * 1000.0, estado))
        except Exception:
            logging.exception("Medição: falha ao analisar (%s)", self.estrategia)
        if len(quadros) > 1:
            self.fps.append(len(quadros) / ((quadros[-1][0] - quadros[0][0]) / 1000.0 or 1.0))
        self.resultados.setdefault(self.estrategia, []).append(resumir_rodada(quadros, self.escondeu))
        self._restaurar()
        self.app.after(ESPERA_ENTRE_RODADAS_MS, self._proxima)

    def _terminar(self, erro=None):
        app = self.app
        try:
            app.attributes("-topmost", False)
            if "alfa" in self.resultados:  # o teste deixou a janela transparente: volta à opacidade normal do programa
                app.attributes("-alpha", 0.99)
        except Exception:
            logging.debug("Medição: não foi possível desfazer o topmost", exc_info=True)
        info = self._informacoes()
        if erro:
            info["Erro"] = erro
        texto = montar_relatorio(self.resultados, info)
        caminho = os.path.join(getattr(getattr(app, "dados", None), "pasta", "") or ".", NOME_ARQUIVO)
        try:
            with open(caminho, "w", encoding="utf-8") as f:
                f.write(texto + "\n")
        except OSError:
            logging.exception("Medição: não foi possível gravar %s", caminho)
        logging.info("Medição da reabertura:\n%s", texto)
        print(texto)
        try:
            os.startfile(caminho)  # abre no Bloco de Notas
        except Exception:
            logging.debug("Medição: não foi possível abrir o relatório", exc_info=True)

    def _informacoes(self):
        from versao import VERSAO_PC
        info = {"Versão do programa": VERSAO_PC, "Windows": sys.getwindowsversion().build if hasattr(sys, "getwindowsversion") else "?"}
        try:
            info["Tela"] = f"{self.app.winfo_screenwidth()}x{self.app.winfo_screenheight()}"
            info["Região fotografada"] = f"{self.caixa}"
        except Exception:
            logging.debug("Medição: sem informações da tela", exc_info=True)
        if self.fps:
            media = sum(self.fps) / len(self.fps)
            info["Quadros fotografados por segundo"] = f"{media:.0f}" + (" (baixo: medidas grosseiras)" if media < 25 else "")
        return info


def agendar(app):
    """Chamado por main.py com --medir-reabertura: roda a medição assim que a janela abrir."""
    if not sys.platform.startswith("win"):
        print("A medição só funciona no Windows.")
        return
    Medicao(app).iniciar()
