"""Lista de tarefas para celular - Configurações, Dados e sincronização, cópias de segurança e atualização."""
import asyncio
import logging

import flet as ft

import atualizador
import backups
import fundos
import icone_app
import notificacoes
import pacote
import preferencias
import wifi_cliente
from dados import CORES, DIAS_SEMANA, DIFICULDADES, MODOS, TIPOS, fmt_num, parse_reais
from tela_base import TAMANHOS_TEXTO, bloco, interruptor, txt


class DadosTela:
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
        seq_tarefa = ft.Switch(label="Bônus pela sequência de cada recorrente (+10% com 7 dias seguidos, +20% com 30, "
                                     "+30% com 100)", value=bool(seq.get("bonus_tarefa", True)), key="seq_tarefa")
        seq_teto = ft.TextField(label="Teto de dias", value=str(seq["teto_dias"]), keyboard_type=ft.KeyboardType.NUMBER, dense=True, expand=True, key="seq_teto")
        msg = ft.Text("", size=12)
        self.campos = {"pts": campos_pts, "inicio": inicio, "taxa": taxa, "seq_ativa": seq_ativa, "seq_bonus": seq_bonus, "seq_teto": seq_teto, "seq_tarefa": seq_tarefa, "msg": msg}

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
            self.dados.salvar_config(novos, int(inicio.value), {"ativa": bool(seq_ativa.value), "bonus_por_dia": bonus, "teto_dias": teto, "bonus_tarefa": bool(seq_tarefa.value)}, valor_taxa)
            self.render()
            self.aviso("Configurações salvas.")

        modo = ft.Dropdown(label="Modo", value=self.tema["modo"], dense=True, key="modo", on_select=self.trocar_modo,
                           options=[ft.DropdownOption(key=k, text=v) for k, v in MODOS.items()])
        cores = ft.Row([ft.Container(width=40, height=40, border_radius=20, bgcolor=hexa, key=f"cor_{nome}",
                                     border=ft.Border.all(3, ft.Colors.ON_SURFACE) if hexa.lower() == self.tema["cor"].lower() else None,
                                     on_click=lambda e, h=hexa: self.trocar_cor(h)) for nome, hexa in CORES.items()], spacing=10, wrap=True)
        escolhido = fundos.fundo_valido(self.tema.get("fundo"))
        amostras = ft.Row([ft.Container(width=40, height=40, border_radius=20, bgcolor=fundos.amostra(chave), key=f"fundo_{chave}",
                                        tooltip=nome, border=ft.Border.all(3 if chave == escolhido else 1, ft.Colors.ON_SURFACE if chave == escolhido else ft.Colors.OUTLINE),
                                        on_click=lambda e, c=chave: self.trocar_fundo(c)) for chave, (nome, _) in fundos.FUNDOS.items()],
                          spacing=10, wrap=True)
        return ft.Column([self.barra_sub("Configurações"), ft.ListView(expand=True, padding=ft.Padding.symmetric(horizontal=16, vertical=4), spacing=10, controls=[
            txt("Pontos por dificuldade", 15, True), *grade, inicio,
            txt("Valor do ponto em reais", 15, True), taxa,
            txt("Recompensas com preço em R$ acompanham este valor.", 11, cor=cinza),
            txt("Bônus por sequência de dias", 15, True), interruptor(seq_ativa), ft.Row([seq_bonus, seq_teto], spacing=8),
            interruptor(seq_tarefa),
            txt("A sequência sobe 1 dia quando você conclui todas as recorrentes do dia.", 11, cor=cinza),
            ft.FilledButton("Salvar", icon=ft.Icons.SAVE, on_click=salvar, key="salvar_config"), msg,
            ft.Divider(), txt("Aparência (só neste aparelho)", 15, True),
            interruptor(ft.Switch(label="Tema Cyberpunk (amarelo e vermelho neon, pontos em €$)", key="cyberpunk",
                      value=self.tema.get("estilo") == "cyberpunk", on_change=self.trocar_cyberpunk)),
            *([txt("Com o tema Cyberpunk ligado, o modo, a cor e o fundo abaixo ficam guardados e voltam ao desligar.",
                   11, cor=cinza)] if self.tema.get("estilo") == "cyberpunk" else []),
            ft.Dropdown(label="Tamanho do texto", value=self.prefs.get("tamanho_texto", "normal"), dense=True,
                        key="tamanho_texto", on_select=self.trocar_tamanho_texto,
                        options=[ft.DropdownOption(key=k, text=n) for k, (n, _) in TAMANHOS_TEXTO.items()]),
            modo, txt("Cor de destaque", 12, cor=cinza), cores,
            txt(f"Fundo (modo escuro): {fundos.FUNDOS[escolhido][0]}", 12, cor=cinza), amostras,
            interruptor(ft.Switch(label="Resgatar os pontos ao marcar a tarefa (sem o segundo toque)", value=bool(self.prefs.get("resgate_automatico")),
                      key="resgate_automatico", on_change=self.trocar_resgate_automatico)),
            interruptor(ft.Switch(label="Deslizar o cartão da tarefa: para a direita marca, para a esquerda remove",
                      value=bool(self.prefs.get("deslizar_cartoes", True)), key="deslizar_cartoes",
                      on_change=self.trocar_deslizar)),
            interruptor(ft.Switch(label="Buscar tarefas enquanto digito (desligado: só ao confirmar no teclado)",
                      value=self.prefs.get("busca_ao_digitar") is not False, key="busca_ao_digitar",
                      on_change=self.trocar_busca_ao_digitar)),
            interruptor(ft.Switch(label="À noite, lembrar das tarefas que ainda aguardam resgate",
                      value=self.prefs.get("lembrete_resgate") is not False, key="lembrete_resgate",
                      on_change=self.trocar_lembrete_resgate)),
            *self._opcoes_lembrete(cinza),
            interruptor(ft.Switch(label="Som ao marcar tarefas e ao resgatar", value=bool(self.prefs.get("som")), key="som",
                      on_change=self.trocar_som, disabled=not self.som.disponivel)),
            *([] if self.som.disponivel else [txt("Só no app instalado no celular (APK).", 11, cor=cinza)]),
            interruptor(ft.Switch(label="Tema de Halloween em outubro", value=bool(self.tema.get("halloween", True)), key="halloween",
                      on_change=self.trocar_halloween)),
            *self._opcoes_icone(cinza),
            ft.Container(height=30)])], expand=True, spacing=0)

    def trocar_modo(self, e):
        self.dados.definir_tema(modo=e.control.value)
        self.render()

    def trocar_tamanho_texto(self, e):
        chave = e.control.value if e.control.value in TAMANHOS_TEXTO else "normal"
        self._guardar_pref(tamanho_texto=chave)
        self._esquecer_linha()
        self._campo_busca = None
        self.render()

    def trocar_som(self, e):
        self.som.ligado = bool(e.control.value)
        self._guardar_pref(som=self.som.ligado)
        self.som.tocar("marcar")  # amostra

    def trocar_deslizar(self, e):
        self._guardar_pref(deslizar_cartoes=bool(e.control.value))
        self._esquecer_linha()

    def trocar_resgate_automatico(self, e):
        self._guardar_pref(resgate_automatico=bool(e.control.value))

    def trocar_busca_ao_digitar(self, e):
        self._guardar_pref(busca_ao_digitar=bool(e.control.value))
        self._campo_busca = None

    def trocar_lembrete_resgate(self, e):
        self._guardar_pref(lembrete_resgate=bool(e.control.value))

    def _opcoes_icone(self, cinza):
        """Ícone do app na tela inicial: moeda, Cyberpunk, Halloween ou automático (segue o tema)."""
        controles = [ft.Divider(), txt("Ícone do app", 15, True)]
        if not self.icone.disponivel:
            return controles + [txt("Só no app instalado no celular (APK).", 11, cor=cinza)]
        escolha = self.prefs.get("icone", icone_app.PADRAO)
        if escolha != "auto" and escolha not in icone_app.APELIDOS:
            escolha = icone_app.PADRAO

        def opcao(chave):
            imagem = icone_app.icone_do_tema() if chave == "auto" else chave
            marcado = chave == escolha
            return ft.Container(
                ft.Column([ft.Image(src=f"icones/{imagem}.png", width=48, height=48),
                           txt(icone_app.NOMES[chave], 11, marcado)],
                          horizontal_alignment=ft.CrossAxisAlignment.CENTER, spacing=4),
                padding=6, border_radius=10, key=f"icone_{chave}", on_click=lambda e: self.escolher_icone(chave),
                border=ft.Border.all(2, ft.Colors.PRIMARY if marcado else ft.Colors.TRANSPARENT))

        pendente = icone_app.desejado(self.prefs) != self.icone.atual()
        controles += [
            ft.Row([opcao(c) for c in ("auto", "padrao", "cyberpunk", "halloween")],
                   alignment=ft.MainAxisAlignment.SPACE_AROUND),
            txt("Automático: Cyberpunk com o tema Cyberpunk, abóbora no Halloween, moeda no resto do ano.", 11, cor=cinza),
            txt(("O ícone troca quando você sair do app. " if pendente else "")
                + "Em alguns celulares (como os Samsung) a troca tira o atalho da tela inicial: o app continua na "
                "gaveta de apps, é só pôr o atalho de novo.", 11, cor=cinza),
        ]
        return controles

    def escolher_icone(self, chave):
        self._guardar_pref(icone=chave)
        if icone_app.desejado(self.prefs) != self.icone.atual():
            self.aviso("O ícone novo aparece quando você sair do app.")
        self.render()

    def _opcoes_lembrete(self, cinza):
        """Lembrete diário de verdade (notificação do Android, chega com o app fechado). Opcional."""
        if not self.notificador.disponivel:
            return [interruptor(ft.Switch(label="Lembrete diário por notificação", value=False, disabled=True, key="notificacoes")),
                    txt("Só no app instalado no celular (APK).", 11, cor=cinza)]
        ligado = bool(self.prefs.get("notificacoes"))
        hora = self.prefs.get("hora_notificacao", notificacoes.HORA_PADRAO)
        controles = [interruptor(ft.Switch(label="Lembrete diário por notificação (chega mesmo com o app fechado)", value=ligado,
                               key="notificacoes", on_change=self.trocar_notificacoes))]
        if ligado:
            controles += [
                ft.Dropdown(label="Hora do lembrete", value=str(hora), dense=True, key="hora_notificacao",
                            on_select=self.trocar_hora_notificacao,
                            options=[ft.DropdownOption(key=str(h), text=f"{h:02d}:00") for h in notificacoes.HORAS]),
                txt("Avisa quantas recorrentes faltam e se há pontos a resgatar. Se não faltar nada, não avisa.",
                    11, cor=cinza),
            ]
        return controles

    def trocar_notificacoes(self, e):
        if not e.control.value:
            self._guardar_pref(notificacoes=False)
            self.page.run_task(self.atualizar_lembretes)  # cancela os já agendados
            self.render()
            return

        async def ligar():
            if await self.notificador.pedir_permissao():
                self._guardar_pref(notificacoes=True)
                await self.atualizar_lembretes()
                self.aviso("Lembrete diário ligado.")
            else:
                self.aviso("O Android não deixou o app notificar. Libere as notificações do app nas configurações.")
            self.render()
        self.page.run_task(ligar)

    def trocar_hora_notificacao(self, e):
        try:
            hora = int(e.control.value)
        except (TypeError, ValueError):
            return
        self._guardar_pref(hora_notificacao=hora)
        self.page.run_task(self.atualizar_lembretes)

    def v_atualizando(self):
        """Tela mostrada enquanto o APK novo é baixado e instalado fora do app."""
        cinza = ft.Colors.ON_SURFACE_VARIANT
        versao = getattr(self, "versao_baixando", "")
        passos = [
            "O download abre no navegador.",
            "Quando terminar, toque na notificação do download e instale.",
            "Abra o app pelo botão “Abrir” do instalador. Se este app ainda aparecer nos recentes, pode fechá-lo.",
        ]
        return ft.Container(ft.Column([
            ft.Icon(ft.Icons.SYSTEM_UPDATE, size=56, color=ft.Colors.PRIMARY),
            txt(f"Atualizando para a versão {versao}" if versao else "Atualizando o app", 20, True,
                text_align=ft.TextAlign.CENTER),
            txt(f"Esta é a versão {self.versao_app}. Seus dados ficam guardados.", 13, cor=cinza,
                text_align=ft.TextAlign.CENTER),
            ft.Container(height=8),
            *[ft.Row([txt(f"{i}.", 14, True, cor=ft.Colors.PRIMARY), txt(p, 14, expand=True)],
                     vertical_alignment=ft.CrossAxisAlignment.START, spacing=8)
              for i, p in enumerate(passos, 1)],
            ft.Container(height=8),
            ft.OutlinedButton("Voltar ao app", icon=ft.Icons.ARROW_BACK, key="voltar_atualizacao",
                              on_click=lambda e: self.ir("dados")),
        ], spacing=10, horizontal_alignment=ft.CrossAxisAlignment.CENTER, scroll=ft.ScrollMode.AUTO),
            padding=24, expand=True, alignment=ft.Alignment.CENTER, key="tela_atualizando")

    def trocar_cyberpunk(self, e):
        self.dados.definir_tema(estilo="cyberpunk" if e.control.value else None)
        self._esquecer_linha()  # os cartões mudam de cor e de moeda: refeitos do zero
        self.render()

    def trocar_halloween(self, e):
        self.dados.definir_tema(halloween=bool(e.control.value))
        self.render()

    def trocar_fundo(self, chave):
        self.dados.definir_tema(fundo=fundos.fundo_valido(chave))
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
            self.pedir_sincronizacao()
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

        async def abrir_releases(e):
            repo = atualizador.normalizar_repo(repo_field.value)
            if not repo:
                status_atu.value = "Preencha o repositório (dono/nome)."
                status_atu.color = ft.Colors.ERROR
                self.page.update()
                return
            await self.abrir_endereco(atualizador.pagina_do_release(repo))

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
                    # Antes de ir para o navegador, a tela vira "Atualizando…". É a imagem que o Android guarda nos
                    # apps recentes: depois de instalar, o card antigo mostra isso, e não a versão velha do app.
                    self.versao_baixando = info["versao"]
                    self.sub = "atualizando"
                    self.render()
                    await self.abrir_endereco(link)
                    return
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
            ft.Row([ft.FilledButton("Salvar", icon=ft.Icons.SAVE, on_click=salvar_wifi, expand=True, key="salvar_wifi"),
                    ft.OutlinedButton("Sincronizar", icon=ft.Icons.SYNC, on_click=sincronizar_agora, expand=True,
                                      key="sincronizar_agora")], spacing=10),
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
            ft.OutlinedButton("Abrir a página de Releases no navegador", icon=ft.Icons.OPEN_IN_NEW, on_click=abrir_releases, key="abrir_releases"),
            status_atu,
            ft.Divider(),
            self._quadro_desempenho()])], expand=True, spacing=0)

    def _quadro_desempenho(self):
        """Tempos das últimas telas: dois números em destaque (montar e enviar) e uma tabela por tela."""
        cinza = ft.Colors.ON_SURFACE_VARIANT
        resumo = preferencias.resumo_desempenho(self.tempos_de_tela)
        titulo = txt("Desempenho", 13, negrito=True)
        if resumo is None:
            return ft.Column([titulo, txt("Ainda sem medidas nesta abertura do app.", 12, cor=cinza)],
                             spacing=4, key="desempenho")

        def destaque(rotulo, explicacao, faixa):
            tipico, pior = faixa
            return bloco(ft.Column([
                txt(rotulo, 12, cor=cinza),
                ft.Row([txt(tipico, 22, True), txt("ms", 12, cor=cinza)], spacing=4,
                       vertical_alignment=ft.CrossAxisAlignment.END),
                txt(f"pior: {pior} ms", 11, cor=cinza),
                txt(explicacao, 10, cor=cinza),
            ], spacing=2), expand=True, padding=12, border_radius=12, bgcolor=ft.Colors.SURFACE_CONTAINER_HIGH)

        def celula(valor, largura=None, negrito=False, cor=None, direita=True):
            texto = txt(valor, 12, negrito, cor=cor, max_lines=1, overflow=ft.TextOverflow.ELLIPSIS,
                        text_align=ft.TextAlign.RIGHT if direita else ft.TextAlign.LEFT)
            return ft.Container(texto, width=largura, expand=largura is None)

        cabecalho = ft.Row([celula("Tela", negrito=True, cor=cinza, direita=False),
                            celula("Vezes", 52, True, cinza), celula("Típico", 64, True, cinza),
                            celula("Pior", 64, True, cinza)], spacing=8)
        linhas = [ft.Row([celula(nome, direita=False), celula(f"{vezes}x", 52), celula(f"{tipico} ms", 64),
                          celula(f"{pior} ms", 64)], spacing=8)
                  for nome, vezes, tipico, pior in resumo["por_tela"]]
        tabela = bloco(ft.Column([cabecalho, ft.Divider(height=1)] + linhas, spacing=6),
                              padding=12, border_radius=12, bgcolor=ft.Colors.SURFACE_CONTAINER_HIGH)
        return ft.Column([
            titulo,
            txt(f"Últimas {resumo['telas']} telas desenhadas. “Típico” é o tempo do meio; o primeiro desenho "
                "costuma ser o pior.", 11, cor=cinza),
            ft.Row([destaque("Montar a tela", "no app", resumo["montar"]),
                    destaque("Enviar ao aparelho", "do app para a tela", resumo["enviar"])], spacing=10),
            txt("Por tela (montar + enviar)", 12, cor=cinza),
            tabela,
        ], spacing=8, key="desempenho")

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
