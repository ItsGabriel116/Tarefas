"""Lista de tarefas para celular - aba Recompensas."""
import os
from datetime import datetime

import flet as ft

from dados import ORDENACOES, custo_por_preco, fmt_num, fmt_reais, limite_valido, parse_reais
from tela_base import bloco, etiqueta, halloween_ativo, moeda, txt

COR_USADA = "#55808080"  # cinza translúcido (serve no tema claro e no escuro): limite do período já usado


class RecompensasTela:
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
        ordem = ft.Dropdown(value=cfg["ordenacao_recompensas"], expand=True, dense=True, text_size=13, key="ordenar",
                            # "Posições personalizadas" não cabe no seletor do celular: aqui é "Manual"
                            options=[ft.DropdownOption(key=k, text="Manual" if k == "personalizada" else v)
                                     for k, v in ORDENACOES.items()], on_select=self.trocar_ordem)
        itens = [ft.Container(ft.Row([ordem, visao], spacing=8), padding=ft.Padding.symmetric(horizontal=12, vertical=8))]
        if not personalizada:
            itens.append(ft.Container(txt("Para mover à mão, escolha “Posições personalizadas”.", 11, cor=ft.Colors.ON_SURFACE_VARIANT),
                                      padding=ft.Padding.only(left=16, bottom=4)))
        if not recs:
            itens.append(ft.Container(ft.Column([
                txt("Nenhuma recompensa na lista.", 16, True),
                txt("Cadastre algo que você quer ganhar e troque pelos seus pontos.", 13, cor=ft.Colors.ON_SURFACE_VARIANT,
                    text_align=ft.TextAlign.CENTER),
                ft.FilledButton("Criar recompensa", on_click=lambda e: self.dialogo_recompensa(), key="criar_recompensa"),
            ], spacing=8, horizontal_alignment=ft.CrossAxisAlignment.CENTER), padding=32, alignment=ft.Alignment.CENTER))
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
        limite = self.dados.texto_limite_recompensa(r)
        if limite:
            partes.append("limite " + limite)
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
        return ft.PopupMenuButton(items=itens, icon=ft.Icons.MORE_VERT, tooltip="Mais opções")

    def botao_resgatar(self, r, pode, largura=None):
        falta = r["custo"] - self.dados.pontos
        if self.dados.limite_esgotado(r):
            return ft.FilledButton("Resgatado", disabled=True, width=largura, key=f"resgatar_{r['nome']}")
        return ft.FilledButton("Resgatar" if pode else f"Faltam {falta}", disabled=not pode, width=largura, key=f"resgatar_{r['nome']}",
                               on_click=lambda e, i=r["id"]: self.resgatar(i))

    def linha_rec(self, r, meta_id, personalizada, i, total):
        pct, pode = self.progresso(r)
        foto = self.imagem_arquivo(r.get("imagem"), 48, 64) or ft.Container(
            width=48, height=64, border_radius=8, bgcolor=ft.Colors.SURFACE_CONTAINER_HIGHEST, alignment=ft.Alignment.CENTER,
            content=ft.Icon(ft.Icons.IMAGE_OUTLINED, color=ft.Colors.ON_SURFACE_VARIANT))
        det = self.detalhes(r)
        usado = self.dados.limite_esgotado(r)
        apagado = 0.45 if usado else 1.0
        meio = ft.Column(
            [ft.Row([txt(("★ " if meta_id == r["id"] else "") + r["nome"], 15, True, max_lines=1, overflow=ft.TextOverflow.ELLIPSIS, expand=True)]),
             ft.Row([etiqueta(moeda(14), txt(r["custo"], 12))] + ([txt(det, 11, cor=ft.Colors.ON_SURFACE_VARIANT)] if det else []), spacing=6, wrap=True),
             ft.Row([ft.ProgressBar(value=pct / 100, expand=True, bar_height=6, border_radius=3), txt(f"{pct}%", 12, True)], spacing=6)],
            spacing=4, expand=True)
        return bloco(
            margin=ft.Margin.symmetric(horizontal=12, vertical=4), padding=10, border_radius=12,
            bgcolor=COR_USADA if usado else ft.Colors.SURFACE_CONTAINER_HIGH,
            border=ft.Border.all(2, ft.Colors.PRIMARY) if meta_id == r["id"] else None,
            content=ft.Column([ft.Row([foto, meio], spacing=10, vertical_alignment=ft.CrossAxisAlignment.START, opacity=apagado),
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
        # duas linhas de altura fixa (dados e limite): todos os cartões ficam do mesmo tamanho
        limite = self.dados.texto_limite_recompensa(r)
        dados = self.detalhes(r).split(" · limite ")[0]
        linhas = [dados] + (["limite " + limite] if limite else [])
        usado = self.dados.limite_esgotado(r)
        if usado:
            foto.opacity = 0.35
        return bloco(
            expand=True, padding=8, border_radius=12, bgcolor=COR_USADA if usado else ft.Colors.SURFACE_CONTAINER_HIGH,
            border=ft.Border.all(2, ft.Colors.PRIMARY) if meta_id == r["id"] else None,
            content=ft.Column(
                [foto,
                 ft.Container(height=40, alignment=ft.Alignment.CENTER,
                              content=txt(r["nome"], 14, True, max_lines=2, overflow=ft.TextOverflow.ELLIPSIS, text_align=ft.TextAlign.CENTER)),
                 ft.Container(height=34, content=ft.Column(
                     [txt(l, 11, cor=ft.Colors.ON_SURFACE_VARIANT, max_lines=1, overflow=ft.TextOverflow.ELLIPSIS,
                          text_align=ft.TextAlign.CENTER) for l in linhas],
                     spacing=2, horizontal_alignment=ft.CrossAxisAlignment.CENTER)),
                 ft.Row([etiqueta(moeda(14), txt(r["custo"], 12))], alignment=ft.MainAxisAlignment.CENTER),
                 ft.Row([ft.ProgressBar(value=pct / 100, expand=True, bar_height=6, border_radius=3), txt(f"{pct}%", 12, True)], spacing=6),
                 ft.Row([self.botao_resgatar(r, pode)], alignment=ft.MainAxisAlignment.CENTER),
                 ft.Row([self.menu_rec(r, meta_id, personalizada, i, total)], alignment=ft.MainAxisAlignment.CENTER)],
                spacing=6, horizontal_alignment=ft.CrossAxisAlignment.CENTER))

    def linha_resgatada(self, r):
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
                            ft.IconButton(icon=ft.Icons.DELETE_OUTLINE, tooltip="Remover recompensa",
                                          on_click=lambda e, i=r["id"]: self.remover_recompensa(i))],
                           vertical_alignment=ft.CrossAxisAlignment.CENTER))

    def resgatar(self, id_):
        r = next((x for x in self.dados.d["recompensas"] if x["id"] == id_), None)
        if not r:
            return

        def fazer():
            ok, msg = self.dados.resgatar(id_)
            if ok:
                self.som.tocar("resgatar")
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
        lim0 = limite_valido((r or {}).get("limite")) or {}
        limite_vezes = ft.TextField(label="Limite (vezes)", value=str(lim0["vezes"]) if lim0 else "", hint_text="sem limite",
                                    keyboard_type=ft.KeyboardType.NUMBER, dense=True, width=130, key="campo_limite_rec")
        limite_por = ft.Dropdown(label="por", value=lim0.get("por", "semana"), dense=True, expand=True, key="campo_limite_por",
                                 options=[ft.DropdownOption(key="dia", text="dia"), ft.DropdownOption(key="semana", text="semana"),
                                          ft.DropdownOption(key="mes", text="mês")])
        linha_limite = ft.Row([limite_vezes, limite_por], spacing=8, visible=tipo.value == "repetivel")

        def tipo_mudou(e):
            linha_limite.visible = tipo.value == "repetivel"
            self.page.update()

        tipo.on_select = tipo_mudou
        arquivo = ft.Text("Sem imagem nova" if r else "Sem imagem", size=12, color=ft.Colors.ON_SURFACE_VARIANT, expand=True)

        async def escolher(e):
            achados = await self.seletor.pick_files(file_type=ft.FilePickerFileType.IMAGE)
            if achados:
                estado["imagem"] = achados[0].path
                arquivo.value = os.path.basename(achados[0].path or "imagem")
                self.page.update()

        erro = ft.Text("", color=ft.Colors.ERROR, size=12)
        self.campos = {"nome": nome, "pontos": pontos, "reais": reais, "tipo": tipo, "estado": estado, "arquivo": arquivo,
                       "limite_vezes": limite_vezes, "limite_por": limite_por}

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
            limite = None
            if tipo.value == "repetivel" and (limite_vezes.value or "").strip():
                limite = limite_valido({"vezes": limite_vezes.value.strip(), "por": limite_por.value or "semana"})
                if not limite:
                    erro.value = "O limite precisa ser um número de 1 a 99 (ou vazio, para não ter limite)."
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
                d.editar_recompensa(id_, texto, custo, preco, tipo.value == "repetivel", limite=limite)
                if rel:
                    d.definir_imagem_recompensa(id_, rel)
            else:
                d.adicionar_recompensa(texto, custo, rel, preco, tipo.value == "repetivel", limite=limite)

        conteudo = ft.Column([nome, ft.Row([pontos, ft.Text("="), reais], spacing=8), tipo, linha_limite,
                              txt("Única: vai para “Resgatadas” depois de resgatar. Repetível: continua na lista "
                                  "(com limite, por exemplo, só 1 vez por semana).", 11, cor=ft.Colors.ON_SURFACE_VARIANT),
                              ft.Row([ft.OutlinedButton("Imagem…", icon=ft.Icons.IMAGE, on_click=escolher, key="escolher_imagem"), arquivo], spacing=8), erro],
                             tight=True, spacing=12, width=340)
        self.dialogo("Editar recompensa" if r else "Nova recompensa", conteudo, salvar)
