"""RecompensasMixin: métodos da interface separados por responsabilidade."""

import customtkinter as ctk
from ui_base import cor_destaque
import logging
import os
import time
import tkinter as tk
import ui_avisos as avisos
from PIL import Image, ImageEnhance, ImageOps
from dados import fmt_reais, ORDENACOES
from datetime import datetime
from tkinter import filedialog
from ui_base import (
    CARTAO_IMG, CARTAO_L, chave_por_rotulo, FILTRO_IMAGENS, medir_tempo_ui, TAM_MINIATURA, TEXTO, TITULO,
)
from ui_dialogos import CampoCusto, DialogoAjusteImagem, DialogoRecompensa
from collections import deque


class RecompensasMixin:
    def _montar_aba_recompensas(self, aba):
        aba.grid_columnconfigure(0, weight=1)
        aba.grid_rowconfigure(2, weight=1)

        barra = ctk.CTkFrame(aba, fg_color="transparent")
        barra.grid(row=0, column=0, sticky="ew", pady=(0, 8))
        barra.grid_remove()  # o formulário abre pelo botão "+ Nova recompensa"
        self.barra_nova_rec = barra
        self.ent_rec_nome = ctk.CTkEntry(barra, placeholder_text="Nova recompensa...")
        self.ent_rec_nome.pack(side="left", fill="x", expand=True, padx=(0, 6))
        self.campo_custo = CampoCusto(barra, self.dados.taxa, self.moeda(22))
        self.campo_custo.pack(side="left", padx=3)
        self.menu_tipo_rec = ctk.CTkOptionMenu(barra, values=["Única", "Repetível"], width=105)
        self.menu_tipo_rec.pack(side="left", padx=3)
        caixa_img = ctk.CTkFrame(barra, fg_color="transparent")
        caixa_img.pack(side="left", padx=3)
        self.btn_rec_img = ctk.CTkButton(
            caixa_img, text="Imagem…", width=110, fg_color="transparent", border_width=1,
            text_color=TEXTO, command=self._escolher_imagem_nova_rec,
        )
        self.btn_rec_img.pack(side="left")
        # o ✕ só aparece depois que uma imagem é escolhida
        self.btn_rec_img_x = ctk.CTkButton(
            caixa_img, text="", image=self.icone_glifo("✕"), width=28, fg_color="transparent", hover_color="#7a2b2b",
            text_color=TEXTO, command=self._limpar_imagem_nova_rec,
        )
        ctk.CTkButton(barra, text="Adicionar", width=90, command=self._add_recompensa).pack(side="left", padx=(3, 0))

        ordem = ctk.CTkFrame(aba, fg_color="transparent")
        ordem.grid(row=1, column=0, sticky="ew", pady=(0, 6))
        ctk.CTkButton(ordem, text="+ Nova recompensa", width=160,
                      command=self._alternar_form_recompensa).pack(side="left", padx=(0, 12))
        ctk.CTkLabel(ordem, text="Ordenar por:", text_color="gray").pack(side="left", padx=(4, 6))
        self.menu_ordem = ctk.CTkOptionMenu(
            ordem, values=list(ORDENACOES.values()), width=270, command=self._mudar_ordenacao
        )
        self.menu_ordem.set(ORDENACOES[self.dados.d["config"]["ordenacao_recompensas"]])
        self.menu_ordem.pack(side="left")
        self.lbl_dica_ordem = ctk.CTkLabel(ordem, text="", text_color="gray")
        self.lbl_dica_ordem.pack(side="left", padx=12)
        visao = ctk.CTkSegmentedButton(ordem, values=["Lista", "Cartões"], command=self._mudar_visao)
        visao.set("Cartões" if self.dados.d["config"]["visao_recompensas"] == "cartoes" else "Lista")
        visao.pack(side="right", padx=(0, 4))

        self.lista_rec = ctk.CTkScrollableFrame(aba)
        self.lista_rec.grid(row=2, column=0, sticky="nsew")
        self.lista_rec._parent_canvas.bind("<Configure>", self._ao_redimensionar_rec, add="+")

    def _escolher_imagem_nova_rec(self):
        caminho = filedialog.askopenfilename(title="Imagem da recompensa", filetypes=FILTRO_IMAGENS)
        if not caminho:
            return
        caixa = self._ajustar_arquivo(caminho)
        if caixa is None:
            return
        self._imagem_nova_rec = caminho
        self._caixa_nova_rec = caixa
        self.btn_rec_img.configure(text=("✔ " + os.path.basename(caminho))[:15])
        self.btn_rec_img_x.pack(side="left", padx=(2, 0))

    def _limpar_imagem_nova_rec(self):
        self._imagem_nova_rec = None
        self._caixa_nova_rec = None
        self.btn_rec_img.configure(text="Imagem…")
        self.btn_rec_img_x.pack_forget()

    def _ajustar_arquivo(self, caminho, caixa=None, pai=None):
        """Abre o ajuste da imagem. Retorna a caixa escolhida (frações) ou None se cancelou/não abriu."""
        try:
            dialogo = DialogoAjusteImagem(pai or self, caminho, caixa)
        except Exception:
            logging.exception("Não foi possível abrir a ferramenta de ajuste de imagem: %s", caminho)
            avisos.aviso(TITULO, "Não foi possível abrir essa imagem.", parent=pai or self)
            return None
        (pai or self).wait_window(dialogo)
        if pai is not None:  # voltando para uma janelinha: ela retoma o foco
            try:
                pai.grab_set()
            except tk.TclError:
                pass
        return dialogo.resultado if dialogo.confirmado else None

    def _alternar_form_recompensa(self):
        if self.barra_nova_rec.winfo_manager():
            self.barra_nova_rec.grid_remove()
        else:
            self.barra_nova_rec.grid()
            self.ent_rec_nome.focus_set()

    def _estilo_resgate(self, botao, pode, falta):
        """Bloqueado fica cinza, para não parecer clicável."""
        botao.configure(
            fg_color=ctk.ThemeManager.theme["CTkButton"]["fg_color"] if pode else ("gray75", "gray28"),
            image=self.moeda(14) if falta else None, compound="right")

    def _add_recompensa(self):
        nome = self.ent_rec_nome.get().strip()
        custo, preco = self.campo_custo.valores()
        if not nome or not custo:
            avisos.aviso(TITULO, "Informe o nome e o custo (em pontos ou em R$).")
            return
        foto = original = caixa = None
        if self._imagem_nova_rec:
            try:
                foto, original, caixa = self.dados.importar_foto(self._imagem_nova_rec, self._caixa_nova_rec)
            except Exception:
                logging.exception("Não foi possível importar a foto da nova recompensa")
                avisos.aviso(TITULO, "Não foi possível abrir essa imagem.")
                return
        self.dados.adicionar_recompensa(
            nome, custo, foto, preco, self.menu_tipo_rec.get() == "Repetível", original, caixa
        )
        self._limpar_imagem_nova_rec()
        self.ent_rec_nome.delete(0, "end")
        self.campo_custo.limpar()
        self.barra_nova_rec.grid_remove()
        self.atualizar()

    def _trocar_imagem(self, id_):
        caminho = filedialog.askopenfilename(title="Imagem da recompensa", filetypes=FILTRO_IMAGENS)
        if not caminho:
            return
        caixa = self._ajustar_arquivo(caminho)
        if caixa is None:
            return
        try:
            foto, original, caixa = self.dados.importar_foto(caminho, caixa)
        except Exception:
            logging.exception("Não foi possível importar a foto %s", caminho)
            avisos.aviso(TITULO, "Não foi possível abrir essa imagem.")
            return
        self.dados.definir_imagem_recompensa(id_, foto, original, caixa)
        self._cache_mini.clear()
        self._cache_poster.clear()
        self.atualizar()

    def _ajustar_imagem(self, id_, pai=None):
        """Reajusta o recorte da foto que a recompensa já tem (usa o original guardado, se houver)."""
        r = next((x for x in self.dados.d["recompensas"] if x["id"] == id_), None)
        if not r or not r.get("imagem"):
            return False
        fonte, caixa = self.dados.fonte_do_recorte(r["imagem"], r.get("imagem_original"), r.get("recorte"))
        nova = self._ajustar_arquivo(self.dados.caminho_imagem(fonte), caixa, pai)
        if nova is None:
            return False
        try:
            self.dados.reajustar_foto(id_, nova)
        except Exception:
            logging.exception("Não foi possível reajustar a imagem da recompensa %s", id_)
            avisos.aviso(TITULO, "Não foi possível ajustar essa imagem.", parent=pai or self)
            return False
        self._cache_mini.clear()
        self._cache_poster.clear()
        self.atualizar()
        return True

    def _editar_recompensa(self, id_):
        r = next((x for x in self.dados.d["recompensas"] if x["id"] == id_), None)
        if not r:
            return
        dialogo = DialogoRecompensa(self, r, self.dados.taxa, self.moeda(22), self._ajustar_imagem)
        self.wait_window(dialogo)
        if dialogo.confirmado:
            res = dialogo.resultado
            self.dados.editar_recompensa(id_, res["nome"], res["custo"], res["preco"], res["repetivel"],
                                         limite=res.get("limite"))
            self.atualizar()

    def _resgatar(self, id_):
        rec = next((r for r in self.dados.d["recompensas"] if r["id"] == id_), None)
        if not rec:
            return
        if avisos.confirmar(TITULO, f"Resgatar \"{rec['nome']}\" por {rec['custo']} pontos?"):
            ok, msg = self.dados.resgatar(id_)
            if not ok:
                avisos.aviso(TITULO, msg)
            self.atualizar()
            if ok:
                self.som.tocar("resgatar")
                self._avisar(f"Resgatado: {rec['nome']}")

    def _desfazer_resgate(self, id_):
        rec = next((r for r in self.dados.d["recompensas"] if r["id"] == id_), None)
        if not rec:
            return
        if avisos.confirmar(
            TITULO, f"Desfazer o resgate de \"{rec['nome']}\"?\nOs {rec['custo_pago']} pontos voltam ao seu saldo."
        ):
            self.dados.desfazer_resgate(id_)
            self.atualizar()

    def _alternar_meta(self, id_):
        self.dados.definir_meta(id_)
        self.atualizar()

    def _remover_recompensa(self, id_):
        if avisos.confirmar(TITULO, "Remover esta recompensa?"):
            self.dados.remover_recompensa(id_)
            self.atualizar()

    def _mudar_visao(self, rotulo):
        self.dados.definir_visao("cartoes" if rotulo == "Cartões" else "lista")
        self._render_recompensas()

    def _mover_rec(self, id_, delta):
        """Move a recompensa uma posição (usado nos cartões, onde não há arrastar)."""
        ids = [r["id"] for r in self.dados.recompensas_ordenadas()]
        if id_ in ids:
            self.dados.mover_recompensa(id_, ids.index(id_) + delta)
            self.atualizar()

    def _colunas_cartoes(self):
        largura = self.lista_rec.winfo_width()
        if largura < 100:
            largura = 900
        return max(1, (largura - 24) // (CARTAO_L + 12))

    def _ao_redimensionar_rec(self, _evento=None):
        if self.dados.d["config"]["visao_recompensas"] != "cartoes" or self._colunas_cartoes() == self._cols_cartoes:
            return
        if self._rec_job:
            self.after_cancel(self._rec_job)
        self._rec_job = self.after(150, self._render_recompensas)

    def _mudar_ordenacao(self, rotulo):
        self.dados.definir_ordenacao(chave_por_rotulo(ORDENACOES, rotulo))
        self._render_recompensas()

    def _miniatura(self, rel):
        if not rel:
            return None
        if rel not in self._cache_mini:
            try:
                with Image.open(self.dados.caminho_imagem(rel)) as im:
                    im = ImageOps.fit(im.convert("RGBA"), (TAM_MINIATURA[0] * 2, TAM_MINIATURA[1] * 2), method=Image.Resampling.LANCZOS)
                self._cache_mini[rel] = ctk.CTkImage(light_image=im, dark_image=im, size=TAM_MINIATURA)
            except Exception:
                logging.exception("Não foi possível carregar a miniatura da imagem %s", rel)
                self._cache_mini[rel] = None
        return self._cache_mini[rel]

    def _cancelar_cargas_imagem(self):
        if self._imagens_job:
            try:
                self.after_cancel(self._imagens_job)
            except Exception:
                logging.debug("Ignorado em _cancelar_cargas_imagem (ui_recompensas.py)", exc_info=True)
            self._imagens_job = None
        if hasattr(self._imagens_pendentes, "clear"):
            self._imagens_pendentes.clear()

    def _agendar_imagem_diferida(self, widget, rel, tipo="mini", apagado=False, botao=False):
        """Carrega fotos aos poucos para não decodificar todas durante a montagem da aba."""
        if not rel:
            return
        # A inicialização antiga usava list, mas o processador consome com popleft().
        # Normalize sempre para deque, inclusive se a fila já existir como lista.
        if not isinstance(self._imagens_pendentes, deque):
            self._imagens_pendentes = deque(self._imagens_pendentes or ())
        self._imagens_pendentes.append((widget, rel, tipo, apagado, botao))
        if self._imagens_job is None:
            self._imagens_job = self.after(1, self._processar_imagens_diferidas)

    def _processar_imagens_diferidas(self):
        self._imagens_job = None
        # Proteção adicional caso uma versão antiga tenha deixado uma lista pendente.
        if not isinstance(self._imagens_pendentes, deque):
            self._imagens_pendentes = deque(self._imagens_pendentes or ())
        processadas = 0
        while self._imagens_pendentes and processadas < 2:
            widget, rel, tipo, apagado, botao = self._imagens_pendentes.popleft()
            try:
                if not widget.winfo_exists():
                    continue
                imagem = self._miniatura(rel) if tipo == "mini" else self._poster(rel, apagado)
                if botao:
                    widget.configure(
                        image=imagem,
                        text="" if imagem else ("+ foto" if tipo == "poster" else "+ foto"),
                        fg_color="transparent" if imagem else ("gray75", "gray30"),
                    )
                else:
                    widget.configure(
                        image=imagem,
                        text="" if imagem else "sem foto",
                        fg_color="transparent" if imagem else ("gray75", "gray30"),
                    )
                processadas += 1
            except Exception:
                logging.exception("Falha ao aplicar imagem diferida %s", rel)
        if self._imagens_pendentes:
            self._imagens_job = self.after(15, self._processar_imagens_diferidas)

    def _limpar_cache_imagens_obsoletas(self):
        usados = {
            r.get("imagem") for r in self.dados.d["recompensas"]
            if r.get("imagem")
        }
        for chave in list(self._cache_mini):
            if chave not in usados:
                self._cache_mini.pop(chave, None)
        for chave in list(self._cache_poster):
            rel = chave[0] if isinstance(chave, tuple) else chave
            if rel not in usados:
                self._cache_poster.pop(chave, None)

    def _assinatura_recompensas(self):
        """Assinatura do conteúdo visual, excluindo o saldo que muda com tarefas."""
        cfg = self.dados.d["config"]
        campos = (
            "id", "nome", "custo", "imagem", "imagem_original", "preco_reais", "repetivel",
            "posicao", "criada_em", "resgates", "ultimo_resgate", "custo_pago", "finalizada", "resgates_periodo",
        )
        itens = []
        for r in self.dados.d["recompensas"]:
            itens.append(tuple(r.get(c) for c in campos) + (tuple(r.get("recorte") or ()), str(r.get("limite"))))
        # O critério de progresso mantém a ordenação relativa estável pelo custo:
        # recompensas mais baratas ficam primeiro mesmo quando o saldo muda.
        return (
            cfg.get("visao_recompensas"), cfg.get("ordenacao_recompensas"),
            cfg.get("meta_recompensa"), cor_destaque(self.dados.d["config"]["tema"]),
            self._colunas_cartoes() if cfg.get("visao_recompensas") == "cartoes" else None,
            tuple(itens),
        )

    def _atualizar_pontos_recompensas(self):
        """Atualiza botões e barras existentes sem recriar cartões quando só o saldo mudou."""
        pontos = self.dados.pontos
        # A ordenação não importa para localizar os controles; evita ordenar a lista outra vez.
        ativas = {r["id"]: r for r in self.dados.d["recompensas"] if not r["finalizada"]}
        if set(ativas) != set(self._rec_widgets):
            return False
        for id_, widgets in self._rec_widgets.items():
            r = ativas[id_]
            try:
                if not widgets["botao"].winfo_exists() or not widgets["barra"].winfo_exists():
                    return False
                usado = self.dados.limite_esgotado(r)
                pode = pontos >= r["custo"] and not usado
                pct = max(0, min(100, int(pontos * 100 / r["custo"])))
                widgets["botao"].configure(
                    text="Resgatado" if usado else "Resgatar" if pode else f"Faltam {r['custo'] - pontos}",
                    state="normal" if pode else "disabled",
                )
                self._estilo_resgate(widgets["botao"], pode, not pode and not usado)
                widgets["barra"].set(pct / 100)
                if widgets.get("pct") is not None:
                    widgets["pct"].configure(text=f"{pct}%")
            except Exception:
                return False
        return True

    # Tempo máximo (segundos) por fatia de montagem das recompensas: a primeira, na hora de abrir a aba,
    # e as seguintes, entre uma pausa e outra para a janela continuar respondendo.
    REC_ORCAMENTO_INICIAL = 0.15
    REC_ORCAMENTO_LOTE = 0.08

    def _cancelar_render_rec(self):
        if self._rec_job_lote:
            try:
                self.after_cancel(self._rec_job_lote)
            except Exception:
                logging.debug("Ignorado em _cancelar_render_rec (ui_recompensas.py)", exc_info=True)
        self._rec_job_lote = None
        gerador, self._rec_gerador = self._rec_gerador, None
        if gerador is not None:
            gerador.close()

    def _continuar_render_rec(self, orcamento=None):
        """Monta mais cartões/linhas até acabar o tempo da fatia; o resto fica para o próximo lote."""
        self._rec_job_lote = None
        gerador = self._rec_gerador
        if gerador is None:
            return
        limite = self.REC_ORCAMENTO_LOTE if orcamento is None else orcamento
        inicio = time.perf_counter()
        try:
            while time.perf_counter() - inicio < limite:
                next(gerador)
        except StopIteration:
            self._rec_gerador = None
            self._rec_render_signature = self._rec_build_assinatura
            self._atualizar_pontos_recompensas()  # o saldo pode ter mudado enquanto a lista era montada
            self._rec_render_points = self.dados.pontos
            total = (time.perf_counter() - self._rec_inicio_build) * 1000
            if total >= 150:
                logging.info("Desempenho UI: recompensas montadas em lotes, %.0f ms no total", total)
            return
        except Exception:
            logging.exception("Falha ao montar a lista de recompensas")
            self._rec_gerador = None
            return
        self._rec_job_lote = self.after(1, self._continuar_render_rec)

    @medir_tempo_ui
    def _render_recompensas(self):
        self._rec_job = None
        assinatura = self._assinatura_recompensas()
        if self._rec_gerador is not None and self._rec_build_assinatura == assinatura:
            return  # já está sendo montada com estes mesmos dados (o saldo é acertado ao terminar)
        pontos = self.dados.pontos
        if self._rec_render_signature == assinatura and self._rec_render_points is not None:
            if pontos == self._rec_render_points:
                return
            if self._atualizar_pontos_recompensas():
                self._rec_render_points = pontos
                return
        self._cancelar_render_rec()
        self._cancelar_cargas_imagem()
        self._limpar_cache_imagens_obsoletas()
        self._limpar(self.lista_rec)
        self._linhas_rec = []
        self._rec_widgets = {}
        self._drag = None
        personalizada = self.dados.d["config"]["ordenacao_recompensas"] == "personalizada"
        self.lbl_dica_ordem.configure(
            text="" if personalizada else "Para reordenar à mão, escolha “Posições personalizadas”."
        )
        recs = self.dados.recompensas_ordenadas()
        meta_id = self.dados.d["config"]["meta_recompensa"]
        montar = self._render_rec_cartoes if self.dados.d["config"]["visao_recompensas"] == "cartoes" else self._render_rec_lista
        # Os dois são geradores: montam um cartão/linha por vez e _continuar_render_rec decide quantos
        # cabem em cada fatia de tempo. A aba aparece com os primeiros itens e o resto vem logo em seguida.
        self._rec_render_signature = None
        self._rec_render_points = None
        self._rec_build_assinatura = assinatura
        self._rec_gerador = montar(recs, personalizada, meta_id)
        self._rec_inicio_build = time.perf_counter()
        self._continuar_render_rec(self.REC_ORCAMENTO_INICIAL)

    def _poster(self, rel, apagado=False):
        """Imagem do cartão (proporção de pôster). 'apagado' = cinza e escurecido (resgatadas)."""
        if not rel:
            return None
        chave = (rel, apagado)
        if chave not in self._cache_poster:
            try:
                with Image.open(self.dados.caminho_imagem(rel)) as im:
                    im = ImageOps.fit(im.convert("RGB"), (CARTAO_IMG[0] * 2, CARTAO_IMG[1] * 2), method=Image.Resampling.LANCZOS)
                if apagado:
                    im = ImageEnhance.Brightness(ImageOps.grayscale(im).convert("RGB")).enhance(0.55)
                self._cache_poster[chave] = ctk.CTkImage(light_image=im, dark_image=im, size=CARTAO_IMG)
            except Exception:
                logging.exception("Não foi possível carregar a imagem do cartão %s", rel)
                self._cache_poster[chave] = None
        return self._cache_poster[chave]

    def _render_rec_cartoes(self, recs, personalizada, meta_id):
        cols = self._cols_cartoes = self._colunas_cartoes()
        cor = cor_destaque(self.dados.d["config"]["tema"])
        if not recs:
            self._vazio_recompensas()
        grade = ctk.CTkFrame(self.lista_rec, fg_color="transparent")
        grade.pack(fill="x")
        total = len(recs)
        for i, r in enumerate(recs):
            id_ = r["id"]
            pontos = self.dados.pontos
            pct = max(0, min(100, int(pontos * 100 / r["custo"])))
            cartao = ctk.CTkFrame(
                grade, corner_radius=10, border_width=2 if meta_id == id_ else 0, border_color=cor
            )
            cartao.grid(row=i // cols, column=i % cols, padx=6, pady=6, sticky="nsew")
            usado = self.dados.limite_esgotado(r)
            if usado:
                cartao.configure(fg_color=("gray70", "gray30"))
            pode = pontos >= r["custo"] and not usado
            acoes = ctk.CTkFrame(cartao, fg_color="transparent")
            acoes.pack(side="bottom", pady=(0, 8))

            def botao(texto, comando, estado="normal", cor_texto=TEXTO, hover=("gray75", "gray30"), acoes=acoes):
                icone = self.icone_glifo(texto, apagado=estado == "disabled", destaque=cor_texto == "#f5c518")
                ctk.CTkButton(
                    acoes, text="" if icone else texto, image=icone,
                    width=28, fg_color="transparent", hover_color=hover, text_color=cor_texto,
                    state=estado, command=comando,
                ).pack(side="left")

            if personalizada:  # sem arrastar nos cartões: setas movem uma posição
                botao("◀", lambda x=id_: self._mover_rec(x, -1), "normal" if i > 0 else "disabled")
                botao("▶", lambda x=id_: self._mover_rec(x, +1), "normal" if i < total - 1 else "disabled")
            botao("★" if meta_id == id_ else "☆", lambda x=id_: self._alternar_meta(x),
                  cor_texto="#f5c518" if meta_id == id_ else TEXTO)
            botao("✎", lambda x=id_: self._editar_recompensa(x))
            botao("✕", lambda x=id_: self._remover_recompensa(x), hover="#7a2b2b")
            btn_resgatar = ctk.CTkButton(
                cartao, text="Resgatado" if usado else "Resgatar" if pode else f"Faltam {r['custo'] - pontos}",
                width=CARTAO_IMG[0], state="normal" if pode else "disabled",
                command=lambda x=id_: self._resgatar(x),
            )
            self._estilo_resgate(btn_resgatar, pode, not pode and not usado)
            btn_resgatar.pack(side="bottom", padx=8, pady=(8, 2))
            btn_poster = ctk.CTkButton(
                cartao, text="+ foto", image=None, width=CARTAO_IMG[0], height=CARTAO_IMG[1],
                fg_color=("gray75", "gray30"),
                hover_color=("gray70", "gray35"), text_color=TEXTO, command=lambda x=id_: self._trocar_imagem(x),
            )
            btn_poster.pack(padx=8, pady=(8, 6))
            self._agendar_imagem_diferida(btn_poster, r.get("imagem"), "poster", botao=True, apagado=usado)
            ctk.CTkLabel(
                cartao, text=r["nome"], font=ctk.CTkFont(family="Roboto", weight="bold"), wraplength=CARTAO_IMG[0], justify="center",
            ).pack(padx=8)
            detalhes = []
            if r.get("preco_reais"):
                detalhes.append(fmt_reais(r["preco_reais"]))
            if r.get("repetivel"):
                detalhes.append(self.dados.texto_limite_recompensa(r)
                                or "repetível" + (f" · {r['resgates']}×" if r.get("resgates") else ""))
            if detalhes:
                ctk.CTkLabel(
                    cartao, text=" · ".join(detalhes), text_color="gray", font=ctk.CTkFont(family="Roboto", size=11),
                    wraplength=CARTAO_IMG[0], justify="center",
                ).pack(padx=8)
            # pontos em cima, porcentagem de conclusão embaixo
            self._etiqueta(cartao, str(r["custo"]), self.moeda(14), tamanho=12, cor_texto=TEXTO).pack(pady=(6, 4))
            linha_pct = ctk.CTkFrame(cartao, fg_color="transparent")
            linha_pct.pack(padx=8)
            barra = ctk.CTkProgressBar(linha_pct, width=CARTAO_IMG[0] - 52)
            barra.set(pct / 100)
            barra.pack(side="left")
            lbl_pct = ctk.CTkLabel(
                linha_pct, text=f"{pct}%", width=44, anchor="e", font=ctk.CTkFont(family="Roboto", size=12, weight="bold"),
            )
            lbl_pct.pack(side="left")
            self._rec_widgets[id_] = {"botao": btn_resgatar, "barra": barra, "pct": lbl_pct}
            yield  # pausa: o laço de montagem cede a vez para a janela responder

        resgatadas = self.dados.recompensas_resgatadas()
        if resgatadas:
            ctk.CTkLabel(
                self.lista_rec, text=f"Resgatadas ({len(resgatadas)})", anchor="w", text_color="gray70",
                font=ctk.CTkFont(family="Roboto", size=12, weight="bold"),
            ).pack(fill="x", padx=4, pady=(16, 4))
            grade2 = ctk.CTkFrame(self.lista_rec, fg_color="transparent")
            grade2.pack(fill="x")
            for i, r in enumerate(resgatadas):
                id_ = r["id"]
                cartao = ctk.CTkFrame(grade2, corner_radius=10)
                cartao.grid(row=i // cols, column=i % cols, padx=6, pady=6, sticky="nsew")
                acoes = ctk.CTkFrame(cartao, fg_color="transparent")
                acoes.pack(side="bottom", pady=(6, 8))
                ctk.CTkButton(
                    acoes, text="Desfazer", width=84, fg_color="transparent", border_width=1, text_color=TEXTO,
                    command=lambda x=id_: self._desfazer_resgate(x),
                ).pack(side="left", padx=2)
                ctk.CTkButton(
                    acoes, text="", image=self.icone_glifo("✕"), width=28, fg_color="transparent",
                    hover_color="#7a2b2b", text_color=TEXTO, command=lambda x=id_: self._remover_recompensa(x),
                ).pack(side="left")
                lbl_poster = ctk.CTkLabel(
                    cartao, text="sem foto", image=None, width=CARTAO_IMG[0],
                    height=CARTAO_IMG[1], text_color="gray", fg_color=("gray75", "gray30"),
                )
                lbl_poster.pack(padx=8, pady=(8, 6))
                self._agendar_imagem_diferida(lbl_poster, r.get("imagem"), "poster", apagado=True)
                ctk.CTkLabel(
                    cartao, text=r["nome"], text_color="gray", font=ctk.CTkFont(family="Roboto", weight="bold"),
                    wraplength=CARTAO_IMG[0], justify="center",
                ).pack(padx=8)
                self._etiqueta(cartao, str(r["custo_pago"]), self.moeda(14), tamanho=12).pack(pady=(6, 2))
                try:
                    quando = datetime.fromisoformat(r["ultimo_resgate"]).astimezone().strftime("%d/%m/%Y")
                except (TypeError, ValueError):
                    quando = ""
                ctk.CTkLabel(cartao, text=f"resgatada em {quando}", text_color="gray", font=ctk.CTkFont(family="Roboto", size=11)).pack()
                yield  # pausa: o laço de montagem cede a vez para a janela responder

    def _vazio_recompensas(self):
        """Lista vazia: diz o próximo passo e já abre o formulário."""
        quadro = ctk.CTkFrame(self.lista_rec, fg_color="transparent")
        quadro.pack(pady=40)
        ctk.CTkLabel(quadro, text="Nenhuma recompensa na lista.",
                     font=ctk.CTkFont(family="Roboto", size=16, weight="bold")).pack()
        ctk.CTkLabel(quadro, text="Cadastre algo que você quer ganhar e troque pelos seus pontos.",
                     text_color="gray").pack(pady=(4, 12))
        ctk.CTkButton(quadro, text="Criar recompensa", width=160, command=self._alternar_form_recompensa).pack()

    def _render_rec_lista(self, recs, personalizada, meta_id):
        if not recs:
            self._vazio_recompensas()
        for pos, r in enumerate(recs, start=1):
            id_ = r["id"]
            linha = ctk.CTkFrame(self.lista_rec, border_width=0)
            linha.pack(fill="x", pady=3, padx=2)
            linha.grid_columnconfigure(3, weight=1)
            self._linhas_rec.append((id_, linha))

            if personalizada:  # alça e número só existem na ordem personalizada
                alca = ctk.CTkLabel(linha, text="≡", font=ctk.CTkFont(family="Roboto", size=26), width=34, text_color="gray")
                alca.grid(row=0, column=0, rowspan=3, padx=(8, 0))
                try:
                    alca._label.configure(cursor="fleur")
                except Exception:
                    logging.debug("Ignorado em _render_rec_lista (ui_recompensas.py)", exc_info=True)
                alca.bind("<ButtonPress-1>", lambda e, i=id_: self._arrastar_inicio(e, i))
                alca.bind("<B1-Motion>", self._arrastar_mover)
                alca.bind("<ButtonRelease-1>", self._arrastar_fim)

                var = ctk.StringVar(value=str(pos))
                campo = ctk.CTkEntry(linha, textvariable=var, width=44, justify="center")
                campo.grid(row=0, column=1, rowspan=3, padx=6)
                campo.bind("<Return>", lambda e, i=id_, v=var: self._definir_posicao(i, v))
                campo.bind("<FocusOut>", lambda e, i=id_, v=var: self._definir_posicao(i, v))

            btn_mini = ctk.CTkButton(
                linha, text="+ foto", image=None,
                width=TAM_MINIATURA[0], height=TAM_MINIATURA[1],
                fg_color=("gray75", "gray30"),
                hover_color=("gray70", "gray35"), text_color=TEXTO,
                command=lambda i=id_: self._trocar_imagem(i),
            )
            btn_mini.grid(row=0, column=2, rowspan=3, padx=(4, 4), pady=8)
            self._agendar_imagem_diferida(btn_mini, r.get("imagem"), "mini", botao=True)

            ctk.CTkLabel(linha, text=r["nome"], anchor="w", font=ctk.CTkFont(family="Roboto", weight="bold")).grid(
                row=0, column=3, sticky="sw", padx=10, pady=(8, 0)
            )
            subtitulo = ctk.CTkFrame(linha, fg_color="transparent")
            subtitulo.grid(row=1, column=3, sticky="w", padx=10)
            self._etiqueta(subtitulo, str(r["custo"]), self.moeda(14), tamanho=12, cor_texto=TEXTO).pack(side="left")
            detalhes = []
            if r.get("preco_reais"):
                detalhes.append(fmt_reais(r["preco_reais"]))
            if r.get("repetivel"):
                detalhes.append("repetível" + (f" · resgatada {r['resgates']}×" if r.get("resgates") else ""))
                if self.dados.texto_limite_recompensa(r):
                    detalhes.append("limite " + self.dados.texto_limite_recompensa(r))
            if detalhes:
                ctk.CTkLabel(subtitulo, text="  " + " · ".join(detalhes), text_color="gray", anchor="w").pack(side="left")
            barra = ctk.CTkProgressBar(linha)
            barra.set(max(0.0, min(1.0, self.dados.pontos / r["custo"])))
            barra.grid(row=2, column=3, sticky="new", padx=10, pady=(4, 8))

            usado = self.dados.limite_esgotado(r)
            if usado:
                linha.configure(fg_color=("gray70", "gray30"))
            pode = self.dados.pontos >= r["custo"] and not usado
            btn_resgatar = ctk.CTkButton(
                linha, text="Resgatado" if usado else "Resgatar" if pode else f"Faltam {r['custo'] - self.dados.pontos}",
                width=120, state="normal" if pode else "disabled",
                command=lambda i=id_: self._resgatar(i),
            )
            self._estilo_resgate(btn_resgatar, pode, not pode and not usado)
            btn_resgatar.grid(row=0, column=4, rowspan=3, padx=6)
            e_meta = meta_id == id_
            ctk.CTkButton(
                linha, text="", image=self.icone_glifo("★" if e_meta else "☆", destaque=e_meta), width=28,
                fg_color="transparent",
                hover_color=("gray75", "gray30"), text_color="#f5c518" if e_meta else TEXTO,
                command=lambda i=id_: self._alternar_meta(i),
            ).grid(row=0, column=5, rowspan=3)
            ctk.CTkButton(
                linha, text="", image=self._icone_edicao, width=28, fg_color="transparent", hover_color=("gray75", "gray30"),
                text_color=TEXTO, command=lambda i=id_: self._editar_recompensa(i),
            ).grid(row=0, column=6, rowspan=3)
            ctk.CTkButton(
                linha, text="", image=self.icone_glifo("✕"), width=28, fg_color="transparent", hover_color="#7a2b2b",
                text_color=TEXTO, command=lambda i=id_: self._remover_recompensa(i),
            ).grid(row=0, column=7, rowspan=3, padx=(0, 8))
            self._rec_widgets[id_] = {"botao": btn_resgatar, "barra": barra, "pct": None}
            yield  # pausa: o laço de montagem cede a vez para a janela responder

        resgatadas = self.dados.recompensas_resgatadas()
        if resgatadas:
            ctk.CTkLabel(
                self.lista_rec, text=f"Resgatadas ({len(resgatadas)})", anchor="w", text_color="gray70",
                font=ctk.CTkFont(family="Roboto", size=12, weight="bold"),
            ).pack(fill="x", padx=4, pady=(16, 4))
        for r in resgatadas:
            id_ = r["id"]
            linha = ctk.CTkFrame(self.lista_rec, fg_color="transparent")
            linha.pack(fill="x", pady=2, padx=2)
            self._botao_tarefa(linha, "✕", lambda i=id_: self._remover_recompensa(i))
            ctk.CTkButton(
                linha, text="Desfazer", width=84, fg_color="transparent", border_width=1,
                text_color=TEXTO, command=lambda i=id_: self._desfazer_resgate(i),
            ).pack(side="right", padx=4)
            try:
                quando = datetime.fromisoformat(r["ultimo_resgate"]).astimezone().strftime("%d/%m/%Y")
            except (TypeError, ValueError):
                quando = ""
            info = ctk.CTkFrame(linha, fg_color="transparent")
            info.pack(side="left", padx=(8, 0))
            ctk.CTkLabel(info, text=r["nome"], anchor="w", text_color="gray").pack(anchor="w")
            sub = ctk.CTkFrame(info, fg_color="transparent")
            sub.pack(anchor="w")
            self._etiqueta(sub, str(r["custo_pago"]), self.moeda(14), tamanho=12).pack(side="left", pady=(2, 0))
            ctk.CTkLabel(sub, text=f"  resgatada em {quando}", text_color="gray", anchor="w").pack(side="left")
            yield  # pausa: o laço de montagem cede a vez para a janela responder

    def _posicao_atual_rec(self, id_):
        return next((i for i, (rid, _) in enumerate(self._linhas_rec) if rid == id_), None)

    def _definir_posicao(self, id_, var):
        """Chamado ao confirmar o número da posição (Enter ou ao sair do campo)."""
        atual = self._posicao_atual_rec(id_)
        if atual is None:
            return
        try:
            nova = int(var.get().strip())
        except ValueError:
            var.set(str(atual + 1))
            return
        nova = max(1, min(nova, len(self._linhas_rec)))
        if nova - 1 == atual:
            var.set(str(atual + 1))
            return
        self.dados.mover_recompensa(id_, nova - 1)
        self.after(10, self.atualizar)

    def _destacar_alvo(self, alvo):
        cor = cor_destaque(self.dados.d["config"]["tema"])
        for i, (_, quadro) in enumerate(self._linhas_rec):
            quadro.configure(border_width=2 if i == alvo else 0, border_color=cor)

    def _arrastar_inicio(self, evento, id_):
        idx = self._posicao_atual_rec(id_)
        if idx is None:
            return
        self._drag = {"id": id_, "idx": idx, "alvo": idx}
        self._destacar_alvo(idx)

    def _arrastar_mover(self, evento):
        if not self._drag or not self._linhas_rec:
            return
        alvo = len(self._linhas_rec) - 1
        for i, (_, quadro) in enumerate(self._linhas_rec):
            if evento.y_root < quadro.winfo_rooty() + quadro.winfo_height():
                alvo = i
                break
        if alvo != self._drag["alvo"]:
            self._drag["alvo"] = alvo
            self._destacar_alvo(alvo)
        try:  # rola a lista quando o mouse chega perto da borda
            area = self.lista_rec._parent_canvas
            topo = area.winfo_rooty()
            if evento.y_root < topo + 24:
                area.yview_scroll(-1, "units")
            elif evento.y_root > topo + area.winfo_height() - 24:
                area.yview_scroll(1, "units")
        except Exception:
            logging.debug("Ignorado em _arrastar_mover (ui_recompensas.py)", exc_info=True)

    def _arrastar_fim(self, _evento=None):
        arrasto, self._drag = self._drag, None
        if not arrasto:
            return
        self._destacar_alvo(-1)
        if arrasto["alvo"] != arrasto["idx"]:
            self.dados.mover_recompensa(arrasto["id"], arrasto["alvo"])
            self.after(10, self.atualizar)
