"""Servidor de sincronização local. Acessível apenas na rede local e protegido por token.

Protocolo (o celular sempre inicia):
  POST /sync    {"dados": {...}, "tenho": [fotos que o celular já tem]}
                -> {"dados": {...juntados...}, "imagens": {foto: base64}, "preciso": [fotos que o PC não tem]}
                (um celular de versão antiga manda só os dados e recebe só os dados)
  POST /imagens {"imagens": {foto: base64}}  -> o celular envia as fotos que o PC pediu em "preciso"
  POST /rev     {}  -> {"rev": "<revisão dos dados do PC>", "gzip": true}
                Consulta barata: o celular guarda a "rev" da última sincronização completa e, se nem ela nem os
                dados dele mudaram, pula a troca de dados. "gzip": true avisa que o PC aceita envio compactado.
                (PC antigo responde 404 e o celular continua sincronizando como antes.)
  /sync também devolve "rev" (a revisão depois de aplicar o que o celular mandou).
  Incremental (sync_incremental.py): /rev avisa "incremental": true. O celular então manda em /sync só os eventos que
  não estão na base (os dois lados sabiam ter os mesmos eventos na última troca) e o resumo da base; o PC devolve só
  os eventos que o celular não tem. Se o resumo não bater com o do PC (ou a base sumiu dos dados), o PC responde
  {"refazer": true} e o celular manda tudo, como antes. Celular antigo (sem "incremental") recebe tudo, como antes.
  Versões: /rev e /sync (formato novo) devolvem também "protocolo" e "app_versao" do PC, e o celular manda os dele no
  corpo do pedido. Quem recebe um protocolo diferente do seu mostra um aviso ("atualize os dois"); nada é bloqueado.
"""
import gzip, json, logging, os, secrets, socket, threading, time, zlib
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pacote
import sync_assinatura
from dados import PROTOCOLO, texto_versao_remota
from versao import VERSAO_PC

PORTA = 8765
PORTA_DESCOBERTA = 8766  # o celular pergunta "quem é o PC?" por broadcast UDP nesta porta
PORTA_CONTROLE = 8767  # só local: uma segunda cópia do programa pede para a primeira abrir a janela
PERGUNTA = b"LISTA-DE-TAREFAS?"
PORTA_ACORDAR = 8768  # o PC avisa por broadcast UDP, nesta porta, que acabou de abrir: o celular aberto sincroniza na hora
ACORDAR = b"LISTA-DE-TAREFAS-ACORDAR"
# Dados compactos do celular; 32 MB oferece folga para históricos de muitos anos.
LIMITE_SYNC = 32_000_000
LIMITE_IMAGENS = 40_000_000
TIMEOUT_CONEXAO = 30  # segundos sem receber/enviar nada numa conexão HTTP antes de ela ser encerrada


def _gravar_json_atomico(caminho, objeto):
    """Grava o JSON num arquivo temporário e só então troca pelo definitivo: se o programa fechar (ou a energia
    cair) no meio, fica o arquivo antigo inteiro, nunca um pela metade. Tolera bloqueios breves do Windows."""
    tmp = caminho + ".tmp"
    try:
        with open(tmp, 'w', encoding='utf-8', newline='\n') as f:
            json.dump(objeto, f)
            f.flush()
            os.fsync(f.fileno())
        esperas = (0.10, 0.25, 0.50, 1.0)
        for espera in (*esperas, None):
            try:
                os.replace(tmp, caminho)
                return
            except PermissionError:
                if espera is None:
                    raise
                time.sleep(espera)
    finally:
        try:
            if os.path.exists(tmp):
                os.remove(tmp)
        except OSError:
            pass


def configuracao(caminho):
    cfg = {}
    if os.path.exists(caminho):
        try:
            with open(caminho, 'r', encoding='utf-8') as f:
                cfg = json.load(f)
        except (OSError, ValueError):
            cfg = {}
    if not isinstance(cfg, dict):
        cfg = {}

    # Mantém códigos válidos de 6 dígitos; migra tokens antigos automaticamente.
    token = str(cfg.get("token", ""))
    if len(token) != 6 or not token.isdigit():
        cfg["token"] = f"{secrets.randbelow(1_000_000):06d}"
        salvar_configuracao(caminho, cfg)
    return cfg


def salvar_configuracao(caminho, cfg):
    """Grava a configuração (código, bandeja...) de forma atômica. Devolve True se gravou; se não deu, registra
    o motivo no log e devolve False (o programa segue com a configuração em memória)."""
    try:
        _gravar_json_atomico(caminho, cfg)
        return True
    except (OSError, TypeError, ValueError):
        logging.warning("Não consegui gravar a configuração em %s", caminho, exc_info=True)
        return False


def novo_codigo(atual=None):
    """Código de pareamento novo (6 dígitos), sempre diferente do atual."""
    while True:
        codigo = f"{secrets.randbelow(1_000_000):06d}"
        if codigo != str(atual):
            return codigo


def explicar_erro_servidor(erro, porta=PORTA):
    """Texto em português para quando o servidor de sincronização não consegue abrir a porta."""
    numero = getattr(erro, 'winerror', None) or getattr(erro, 'errno', None)
    firewall = (
        "Como resolver: no Windows, abra \"Firewall e proteção de rede\" > \"Permitir um aplicativo pelo firewall\" "
        "e marque este programa (ou o Python) em \"Privada\"; se aparecer a janela de aviso do Firewall ao abrir o "
        f"programa, clique em \"Permitir acesso\". Se usa antivírus com firewall próprio, libere a porta {porta} (TCP) "
        "e a porta 8766 (UDP) para a rede local."
    )
    if numero in (98, 10048, 48):  # EADDRINUSE
        return (f"A porta {porta} já está em uso: provavelmente há outra cópia deste programa aberta (veja a bandeja "
                f"do Windows) ou outro programa usa essa porta. Feche a outra cópia e reabra este programa. "
                f"Detalhe técnico: {erro}")
    if numero in (13, 10013, 10054):  # EACCES: bloqueada pelo firewall/antivírus ou reservada
        return (f"O Windows (firewall ou antivírus) não deixou o programa abrir a porta {porta}. {firewall} "
                f"Detalhe técnico: {erro}")
    return (f"Não foi possível abrir a porta {porta} para o celular sincronizar. {firewall} Detalhe técnico: {erro}")


def ip_local():
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(('192.0.2.1', 80)); return s.getsockname()[0]
    except OSError: return 'IP não detectado'
    finally: s.close()


class LimiteTentativas:
    """Freia quem chuta o código de pareamento (6 dígitos, por HTTP, na rede local): depois de `maximo` erros dentro
    de `janela` segundos, o endereço fica `bloqueio` segundos recebendo 429 (mesmo com o código certo). Acertar zera a conta.
    O celular que só digitou errado uma ou duas vezes não é afetado."""

    def __init__(self, maximo=5, janela=300, bloqueio=300, relogio=time.monotonic):
        self.maximo, self.janela, self.bloqueio, self.relogio = maximo, janela, bloqueio, relogio
        self._estado = {}  # endereço -> {'erros': [instantes], 'ate': instante}
        self._trava = threading.Lock()

    def bloqueado(self, ip):
        """Segundos que faltam para o endereço poder tentar de novo (0 = livre)."""
        agora = self.relogio()
        with self._trava:
            e = self._estado.get(ip)
            if not e:
                return 0
            if e['ate'] > agora:
                return int(e['ate'] - agora) + 1
            if not e['erros'] or agora - e['erros'][-1] > self.janela:
                self._estado.pop(ip, None)
            return 0

    def falhou(self, ip):
        agora = self.relogio()
        with self._trava:
            if len(self._estado) > 1000:  # nunca cresce sem limite: esquece os mais antigos
                for velho in sorted(self._estado, key=lambda k: self._estado[k]['erros'][-1] if self._estado[k]['erros'] else 0)[:500]:
                    self._estado.pop(velho, None)
            e = self._estado.setdefault(ip, {'erros': [], 'ate': 0})
            e['erros'] = [t for t in e['erros'] if agora - t <= self.janela] + [agora]
            if len(e['erros']) >= self.maximo:
                e['ate'], e['erros'] = agora + self.bloqueio, []

    def acertou(self, ip):
        with self._trava:
            self._estado.pop(ip, None)


class _ServidorHTTP(ThreadingHTTPServer):
    """No Windows, o padrão do Python (SO_REUSEADDR) deixa DOIS programas abrirem a mesma porta sem erro: o aviso de
    "porta já em uso" nunca aparecia e os pedidos podiam ir para o programa errado. Lá a porta é pedida com uso
    exclusivo; nos outros sistemas o padrão já recusa a segunda abertura."""
    allow_reuse_address = os.name != 'nt'

    def server_bind(self):
        if os.name == 'nt':
            self.socket.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        super().server_bind()


class ServidorSinc:
    def __init__(self, app, token, porta=PORTA, limite=None, chaves=None, ao_mudar_chaves=None):
        """chaves: {id do aparelho: chave} dos celulares já pareados (sync_assinatura); ao_mudar_chaves(): chamada
        quando esse dicionário muda, para quem criou o servidor gravar a configuração."""
        self.app, self.token = app, token
        limite_ref = limite or LimiteTentativas()
        chaves_ref = self.chaves = chaves if isinstance(chaves, dict) else {}
        avisar_chaves = ao_mudar_chaves or (lambda: None)
        pendentes = {}       # id -> (chave, prazo): pareamentos esperando a prova de que o celular sabe o código
        ultimo_momento = self._ultimo_momento = {}  # id -> maior "momento" já aceito (pedido repetido não vale)
        trava_chaves = threading.Lock()
        app_ref = app
        token_ref = self._token_atual = {'valor': token}  # mutável: "Gerar novo código" vale sem reiniciar
        # Muda a cada abertura do programa: uma "rev" de uma execução anterior nunca vale na seguinte.
        inicio_ref = secrets.token_hex(4)

        def rev_atual():
            return f"{inicio_ref}:{app_ref.dados.alteracoes}"

        info_pc = {'protocolo': PROTOCOLO, 'app': 'pc', 'app_versao': VERSAO_PC}
        estado_inc = {'base': None}  # base da última troca incremental concluída (ids, quantidade e resumo)
        estado_contato = {'hora': None}

        def texto_contato():
            base = ('último contato do celular às ' + estado_contato['hora']) if estado_contato['hora'] \
                else 'celular conectado'
            aviso = getattr(app_ref, '_aviso_versao_celular', '')
            return f"{base} · atenção: {aviso}" if aviso else base

        def registrar_versao(corpo):
            """Guarda o aviso de versão do celular (vazio se está igual). Se mudou, atualiza o texto na tela."""
            corpo = corpo if isinstance(corpo, dict) else {}
            aviso = texto_versao_remota(corpo.get('protocolo'), corpo.get('app_versao'), 'celular')
            mudou = aviso != getattr(app_ref, '_aviso_versao_celular', '')
            app_ref._aviso_versao_celular = aviso
            return mudou

        def mostrar_contato():
            contato = getattr(app_ref, '_var_contato', None)
            if contato is not None:
                contato.set(texto_contato())

        def atualizar_tela():
            """Fotos novas chegaram: esquece as miniaturas que falharam e redesenha."""
            try:
                for nome in ('_cache_mini', '_cache_poster'):
                    getattr(app_ref, nome).clear()
                # A imagem física mudou; força reconstruir os widgets que poderiam estar
                # mantendo um placeholder após uma tentativa anterior de carregamento.
                app_ref._rec_render_signature = None
                app_ref._rec_render_points = None
                app_ref.atualizar()
            except Exception:
                logging.exception("Falha ao atualizar a interface após receber imagens do celular")

        Handler = self._criar_handler(
            app_ref=app_ref,
            atualizar_tela=atualizar_tela,
            avisar_chaves=avisar_chaves,
            chaves_ref=chaves_ref,
            estado_contato=estado_contato,
            estado_inc=estado_inc,
            info_pc=info_pc,
            limite_ref=limite_ref,
            mostrar_contato=mostrar_contato,
            pendentes=pendentes,
            registrar_versao=registrar_versao,
            rev_atual=rev_atual,
            token_ref=token_ref,
            trava_chaves=trava_chaves,
            ultimo_momento=ultimo_momento,
        )
        self._udp = None
        self._iniciar_descoberta(porta)
        self.server = _ServidorHTTP(('0.0.0.0', porta), Handler)
        self.server.daemon_threads = True
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()

    def _criar_handler(
            self, *,
            app_ref,
            atualizar_tela,
            avisar_chaves,
            chaves_ref,
            estado_contato,
            estado_inc,
            info_pc,
            limite_ref,
            mostrar_contato,
            pendentes,
            registrar_versao,
            rev_atual,
            token_ref,
            trava_chaves,
            ultimo_momento,
    ):
        """Monta a classe que atende os pedidos do celular. Fica separada do __init__ só para ele não passar de 300
        linhas: tudo o que ela usa do servidor chega por argumento (os mesmos objetos criados no __init__)."""
        class Handler(BaseHTTPRequestHandler):
            # Tempo máximo de espera por dados em cada leitura/gravação da conexão. Sem isso, um celular que
            # abre a conexão e para (sinal fraco, Wi-Fi caiu) prenderia uma thread do servidor para sempre.
            timeout = TIMEOUT_CONEXAO

            def log_message(self, *_): pass

            _bruto = None      # corpo já lido (pedido assinado: a assinatura é conferida antes de interpretar)
            _assinatura = None  # (chave, momento) do pedido assinado: a resposta é assinada com eles
            _cifrado = False    # o pedido veio cifrado: a resposta também vai

            def _ler_bruto(self, limite):
                tamanho = int(self.headers.get('Content-Length', '0'))
                if tamanho < 2 or tamanho > limite:
                    self.send_error(413); return None
                return self.rfile.read(tamanho)

            def _ler_json(self, limite):
                bruto, self._bruto = self._bruto, None
                if bruto is None:
                    bruto = self._ler_bruto(limite)
                    if bruto is None: return None
                elif len(bruto) > limite:
                    self.send_error(413); return None
                if self.headers.get('Content-Encoding', '').strip().lower() == 'gzip':
                    try:
                        bruto = zlib.decompressobj(16 + zlib.MAX_WBITS).decompress(bruto, limite + 1)
                    except zlib.error:
                        self.send_error(400, 'Compactação inválida'); return None
                    if len(bruto) > limite:  # limite vale também depois de descompactar
                        self.send_error(413); return None
                return json.loads(bruto.decode('utf-8'))

            def _aceita_gzip(self):
                aceitos = [p.split(';')[0].strip().lower() for p in self.headers.get('Accept-Encoding', '').split(',')]
                return 'gzip' in aceitos

            def _responder_corpo(self, corpo):
                self.send_response(200); self.send_header('Content-Type', 'application/json; charset=utf-8')
                if len(corpo) > 2048 and self._aceita_gzip():
                    corpo = gzip.compress(corpo, compresslevel=4, mtime=0)
                    self.send_header('Content-Encoding', 'gzip')
                if self._assinatura:
                    chave, momento = self._assinatura
                    if self._cifrado:  # compacta, cifra e só então assina
                        corpo = sync_assinatura.cifrar(chave, 'resposta', momento, self.path, corpo)
                        self.send_header('X-Lista-Cifra', '1')
                    self.send_header('X-Lista-Assinatura',
                                     sync_assinatura.assinar(chave, momento, 'resposta:' + self.path, corpo))
                self.send_header('Content-Length', str(len(corpo))); self.end_headers(); self.wfile.write(corpo)

            def _responder(self, objeto):
                corpo = json.dumps(objeto, ensure_ascii=False).encode('utf-8')
                self._responder_corpo(corpo)

            def _parear(self, ip):
                """Pareamento em dois passos (veja sync_assinatura): troca de números públicos e, depois, a prova
                de que o celular conhece o código. Código errado conta para o limite de tentativas."""
                try:
                    corpo = self._ler_json(4000)
                    if corpo is None: return
                    id_ = str(corpo.get('id', ''))
                    if not 8 <= len(id_) <= 64:
                        self.send_error(400); return
                    agora = time.monotonic()
                    with trava_chaves:
                        for velho in [k for k, (_, prazo) in pendentes.items() if prazo < agora]:
                            pendentes.pop(velho, None)
                        if self.path == '/parear':
                            if len(pendentes) >= 50:
                                self.send_error(503); return
                            privado, publico = sync_assinatura.novo_par()
                            pendentes[id_] = (sync_assinatura.chave_comum(privado, corpo.get('a')), agora + 60)
                            resposta = {'b': publico}
                        else:
                            chave, _ = pendentes.pop(id_, (None, 0))
                            if chave is None:
                                self.send_error(409); return
                            esperado = sync_assinatura.prova(chave, 'celular', token_ref['valor'])
                            if not sync_assinatura.confere(esperado, corpo.get('prova')):
                                limite_ref.falhou(ip)
                                self.send_error(403); return
                            limite_ref.acertou(ip)
                            chaves_ref[id_] = chave
                            ultimo_momento.pop(id_, None)
                            resposta = {'ok': True, 'cifra': True,
                                        'prova': sync_assinatura.prova(chave, 'pc', token_ref['valor'])}
                    if 'ok' in resposta:
                        avisar_chaves()
                    self._responder(resposta)
                except ValueError:
                    self.send_error(400)

            def _autenticar(self, ip):
                """True se o pedido pode seguir. Celular pareado: assinatura (o código não trafega). Celular antigo:
                o código no cabeçalho, como sempre foi."""
                id_ = self.headers.get('X-Lista-Id', '')
                if not id_:
                    if not secrets.compare_digest(self.headers.get('X-Lista-Token', '').encode('utf-8'),
                                                  token_ref['valor'].encode('utf-8')):
                        limite_ref.falhou(ip)
                        self.send_error(403); return False
                    limite_ref.acertou(ip)
                    return True
                chave = chaves_ref.get(id_)
                limite = {'/rev': 1000, '/imagens': LIMITE_IMAGENS}.get(self.path, LIMITE_SYNC)
                bruto = self._ler_bruto(limite)
                if bruto is None: return False
                momento = self.headers.get('X-Lista-Momento', '')
                valido = bool(chave) and momento.isdigit() and sync_assinatura.confere(
                    sync_assinatura.assinar(chave, momento, self.path, bruto), self.headers.get('X-Lista-Assinatura'))
                if valido:
                    with trava_chaves:  # momento sempre crescente: um pedido copiado da rede não vale de novo
                        valido = int(momento) > ultimo_momento.get(id_, 0)
                        if valido:
                            ultimo_momento[id_] = int(momento)
                if not valido:  # 401 = "pareie de novo" (chave desconhecida, código trocado ou pedido repetido)
                    limite_ref.falhou(ip)
                    self.send_error(401); return False
                limite_ref.acertou(ip)
                if self.headers.get('X-Lista-Cifra') == '1':  # assinatura conferida: agora decifra
                    try:
                        bruto = sync_assinatura.decifrar(chave, 'pedido', momento, self.path, bruto)
                    except ValueError:
                        self.send_error(400); return False
                    self._cifrado = True
                self._bruto, self._assinatura = bruto, (chave, momento)
                return True

            def do_POST(self):
                if self.path not in ('/sync', '/imagens', '/rev', '/parear', '/parear/confirmar'):
                    self.send_error(404); return
                ip = self.client_address[0]
                espera = limite_ref.bloqueado(ip)
                if espera:  # muitas tentativas com o código errado: nem confere o código enquanto durar o bloqueio
                    self.send_response(429); self.send_header('Retry-After', str(espera))
                    self.send_header('Content-Length', '0'); self.end_headers(); return
                if self.path.startswith('/parear'):
                    self._parear(ip); return
                if not self._autenticar(ip): return
                try:
                    if self.path == '/rev':
                        pergunta = self._ler_json(1000)
                        if pergunta is None: return
                        if registrar_versao(pergunta) and estado_contato['hora']:
                            app_ref.agendar_ui(mostrar_contato)
                        self._responder({'rev': rev_atual(), 'gzip': True, 'incremental': True, 'cifra': True, **info_pc}); return
                    if self.path == '/imagens':
                        corpo = self._ler_json(LIMITE_IMAGENS)
                        if corpo is None: return
                        gravadas = pacote.salvar_imagens_b64(app_ref.dados, corpo.get('imagens'))
                        if gravadas:
                            app_ref.agendar_ui(atualizar_tela)
                        self._responder({'gravadas': gravadas}); return

                    pedido = self._ler_json(LIMITE_SYNC)
                    if pedido is None: return
                    novo_formato = 'dados' in pedido and 'versao_dados' not in pedido
                    registrar_versao(pedido if novo_formato else {})  # celular antigo: sem "protocolo" = versão antiga
                    remoto = pedido['dados'] if novo_formato else pedido
                    tenho = set(pedido.get('tenho') or []) if novo_formato else set()
                    pedido_inc = pedido.get('incremental') if novo_formato else None
                    import sync
                    import sync_incremental
                    conhecidos = None  # ids que o celular já tem (só na troca incremental)
                    resultado = {}
                    juntados = None
                    dados_json = None
                    usadas = set()
                    enviar = []
                    # A mesclagem e a reconstrução do histórico executam na thread da
                    # requisição HTTP. Só capturar/aplicar o snapshot acessa a interface.
                    # Se o usuário alterar os dados nesse intervalo, a operação é repetida
                    # com uma cópia atualizada em vez de sobrescrever a ação mais recente.
                    for tentativa in range(3):
                        base = {}
                        evento = threading.Event()

                        def capturar():
                            try:
                                base["dados"] = sync.copiar_para_mesclar(app_ref.dados.d)
                                base["revisao"] = app_ref.dados.alteracoes
                            except Exception as exc:
                                base["erro"] = str(exc)
                            finally:
                                evento.set()

                        app_ref.agendar_ui(capturar)
                        if not evento.wait(20):
                            self.send_error(503, 'Interface ocupada'); return
                        if 'erro' in base:
                            self.send_error(400, base['erro']); return

                        conhecidos = None
                        if isinstance(pedido_inc, dict):
                            ids_pc = sync_incremental.ids_dos_eventos(base["dados"])
                            if pedido_inc.get('n') == 0:
                                conhecidos_base = frozenset()  # celular sem base: mandou tudo
                            elif sync_incremental.base_confere(estado_inc['base'], pedido_inc, ids_pc):
                                conhecidos_base = estado_inc['base']['ids']
                            else:  # a base do celular não é a minha (ou sumiu dos meus dados): ele manda tudo
                                self._responder({'refazer': True, 'rev': rev_atual(), **info_pc}); return
                            conhecidos = conhecidos_base | sync_incremental.ids_dos_eventos(remoto)

                        inicio_mesclagem = time.perf_counter()
                        mesclado, mudou = sync.mesclar(
                            base["dados"], remoto, retornar_alteracao=True
                        )
                        duracao_mesclagem = time.perf_counter() - inicio_mesclagem
                        if duracao_mesclagem >= 0.15:
                            logging.info("Desempenho sync: mesclagem em %.0f ms", duracao_mesclagem * 1000)
                        inicio_serializacao = time.perf_counter()
                        saida = mesclado if conhecidos is None else sync_incremental.sem_conhecidos(mesclado, conhecidos)
                        dados_json = json.dumps(saida, ensure_ascii=False).encode('utf-8')
                        if time.perf_counter() - inicio_serializacao >= 0.15:
                            logging.info("Desempenho sync: preparar resposta JSON levou %.0f ms", (time.perf_counter() - inicio_serializacao) * 1000)
                        if novo_formato:
                            usadas = pacote.imagens_usadas(mesclado)
                            enviar = [r for r in usadas if r not in tenho]
                        resultado = {}
                        evento_aplicar = threading.Event()

                        def aplicar():
                            try:
                                if app_ref.dados.alteracoes != base["revisao"]:
                                    resultado['conflito'] = True
                                    return
                                if mudou:
                                    app_ref.dados.copia_antes_de_mesclar()  # cópia COMPLETA (com o histórico), uma por dia
                                    app_ref.dados.d = mesclado
                                    app_ref.dados.salvar()
                                    app_ref.atualizar()
                                estado_contato['hora'] = datetime.now().strftime('%H:%M')
                                mostrar_contato()
                                resultado['dados'] = app_ref.dados.d
                                resultado['mudou'] = mudou
                                resultado['rev'] = rev_atual()  # depois de salvar o que veio do celular
                            except Exception as exc:
                                logging.exception("Falha ao aplicar dados sincronizados do celular")
                                resultado['erro'] = str(exc)
                            finally:
                                evento_aplicar.set()

                        app_ref.agendar_ui(aplicar)
                        if not evento_aplicar.wait(20):
                            self.send_error(503, 'Interface ocupada'); return
                        if resultado.get('conflito'):
                            continue
                        juntados = resultado.get('dados')
                        break
                    if 'erro' in resultado:
                        self.send_error(400, resultado['erro']); return
                    if juntados is None:
                        self.send_error(503, 'Os dados mudaram durante a sincronização; tente novamente'); return
                    juntados = resultado['dados']
                    if conhecidos is not None:  # troca incremental concluída: esta é a nova base dos dois lados
                        estado_inc['base'] = sync_incremental.nova_base(sync_incremental.ids_dos_eventos(mesclado))
                    if not novo_formato:
                        self._responder_corpo(dados_json); return
                    # O JSON de dados foi preparado antes de publicar a alteração na interface,
                    # evitando serializar um dicionário que o usuário possa alterar em paralelo.
                    imagens_json = json.dumps(
                        pacote.codificar_imagens(app_ref.dados, enviar), ensure_ascii=False
                    ).encode('utf-8')
                    preciso_json = json.dumps(
                        sorted(pacote.imagens_ausentes(app_ref.dados, usadas)), ensure_ascii=False
                    ).encode('utf-8')
                    rev_json = json.dumps(resultado.get('rev')).encode('utf-8')
                    versao_json = json.dumps(info_pc, ensure_ascii=False)[1:-1].encode('utf-8')  # "protocolo":2,"app":...
                    corpo = (b'{"dados":' + dados_json + b',"imagens":' + imagens_json + b',"preciso":' + preciso_json
                             + b',"rev":' + rev_json
                             + (b',"incremental":true' if conhecidos is not None else b'') + b',' + versao_json + b'}')
                    self._responder_corpo(corpo)
                except (TimeoutError, ConnectionError):
                    # Conexão parada ou derrubada pelo celular: não há mais a quem responder; só libera a thread.
                    logging.warning("Sincronização: conexão do celular parou ou caiu (%s)", self.path)
                    self.close_connection = True
                except Exception:
                    logging.exception("Requisição de sincronização inválida")
                    self.send_error(400, 'Dados inválidos')
        return Handler
    def acordar_celulares(self, alvos=None, porta_acordar=PORTA_ACORDAR, pausas=(0.0, 1.0, 2.0)):
        """Avisa os celulares da rede (que estejam com o app aberto) para sincronizar agora. Repete algumas vezes,
        porque pacotes de broadcast podem se perder. Roda em segundo plano; falhas de rede são ignoradas."""
        if alvos is None:
            alvos = ['255.255.255.255']
            meu = ip_local()
            if meu.count('.') == 3:
                alvos.append(meu.rsplit('.', 1)[0] + '.255')
        def enviar():
            s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            try:
                s.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
                atraso_anterior = 0.0
                for pausa in pausas:
                    time.sleep(max(0.0, pausa - atraso_anterior))
                    atraso_anterior = pausa
                    for alvo in alvos:
                        try: s.sendto(ACORDAR, (alvo, porta_acordar))
                        except OSError: pass
            finally:
                s.close()
        threading.Thread(target=enviar, daemon=True).start()

    def _iniciar_descoberta(self, porta):
        """Responde ao broadcast do celular com a porta do servidor, para ele achar o PC sem digitar o IP."""
        try:
            s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            s.bind(('0.0.0.0', PORTA_DESCOBERTA))
        except OSError:
            return
        self._udp = s
        resposta = json.dumps({'app': 'lista-de-tarefas', 'porta': porta}).encode('utf-8')
        def laco():
            while True:
                try:
                    dados, quem = s.recvfrom(256)
                except OSError:
                    return
                if dados.strip() == PERGUNTA:
                    try: s.sendto(resposta, quem)
                    except OSError: pass
        threading.Thread(target=laco, daemon=True).start()

    def definir_token(self, novo):
        """Troca o código de pareamento já em uso: celulares com o código antigo passam a ser recusados (403) e os
        já pareados precisam parear de novo com o código novo (as chaves deles são esquecidas)."""
        self.token = novo
        self._token_atual['valor'] = novo
        self.chaves.clear()
        self._ultimo_momento.clear()

    def fechar(self):
        try: self.server.shutdown(); self.server.server_close()
        except Exception:
            logging.debug("Ignorado em fechar (wifi_sync.py)", exc_info=True)
        try:
            if self._udp: self._udp.close()
        except Exception:
            logging.debug("Ignorado em fechar (wifi_sync.py)", exc_info=True)


class ControleLocal:
    """Evita duas cópias do programa abertas: a segunda pede (por aqui) para a primeira mostrar a janela e sai."""
    def __init__(self, ao_abrir):
        self.sock = None
        try:
            s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            s.bind(('127.0.0.1', PORTA_CONTROLE)); s.listen(2)
        except OSError:
            return
        self.sock = s
        def laco():
            while True:
                try:
                    conexao, _ = s.accept()
                except OSError:
                    return
                with conexao:
                    try:
                        conexao.settimeout(1)
                        if conexao.recv(16) == b'ABRIR':
                            conexao.sendall(b'OK'); ao_abrir()
                    except OSError:
                        pass
        threading.Thread(target=laco, daemon=True).start()
    def fechar(self):
        try:
            if self.sock: self.sock.close()
        except Exception:
            logging.debug("Ignorado em fechar (wifi_sync.py)", exc_info=True)


def pedir_abrir():
    """True se já existe outra cópia do programa aberta (ela foi avisada para mostrar a janela)."""
    try:
        with socket.create_connection(('127.0.0.1', PORTA_CONTROLE), timeout=1) as c:
            c.settimeout(1); c.sendall(b'ABRIR')
            return c.recv(2) == b'OK'
    except OSError:
        return False
