"""Parte da camada de dados: persistencia."""

import atexit
import contextlib
import hashlib
import logging
import queue
import threading
import time

import backups

from regras import (
    PADRAO, VERSAO_DADOS, _mesclar, copy, datetime, derivados_em_dia, json, os, pasta_app, reconstruir, instante,
    shutil, uuid,
)


class GravadorDisco:
    """Grava no disco numa linha de execução própria, na ordem em que os pedidos chegam.

    Cada clique grava duas vezes e espera o Windows confirmar que os dados chegaram ao disco (fsync): num SSD isso
    leva alguns ms, mas com antivírus ou disco lento já passou de 150 ms (e uma vez de 3 s) nos testes do Windows.
    Aqui a tela não espera: o que vai para o disco já foi montado na memória (os bytes prontos) e a gravação
    segue em segundo plano, com o mesmo cuidado de antes (arquivo temporário, fsync e troca atômica). Fechar o
    programa espera tudo ser gravado. Se uma gravação falhar, `ao_falhar` é chamada (o próximo salvamento
    reescreve tudo a partir da memória, que continua certa)."""

    def __init__(self):
        self._fila = queue.Queue()
        self._ocioso = threading.Event()
        self._ocioso.set()
        self._pendentes = 0
        self._trava = threading.Lock()
        self._linha = threading.Thread(target=self._rodar, name="gravador-disco", daemon=True)
        self._linha.start()
        atexit.register(self.esperar)

    def enviar(self, tarefa, ao_falhar=None):
        with self._trava:
            self._pendentes += 1
            self._ocioso.clear()
        self._fila.put((tarefa, ao_falhar))

    def _rodar(self):
        while True:
            tarefa, ao_falhar = self._fila.get()
            try:
                tarefa()
            except Exception:
                logging.exception("Falha ao gravar os dados no disco (será refeito no próximo salvamento)")
                if ao_falhar is not None:
                    try:
                        ao_falhar()
                    except Exception:
                        logging.exception("Falha ao preparar a regravação dos dados")
            finally:
                with self._trava:
                    self._pendentes -= 1
                    if not self._pendentes:
                        self._ocioso.set()

    def esperar(self, limite=30.0):
        """Bloqueia até tudo o que foi pedido estar no disco (ou `limite` segundos). True se terminou."""
        return self._ocioso.wait(limite)

    @property
    def pendentes(self):
        return self._pendentes


class PersistenciaMixin:
    def __init__(self, caminho=None):
        inicio = time.perf_counter()
        self.alteracoes = 0  # sobe a cada salvamento (o celular usa para sincronizar logo depois de uma ação)
        self._historico_cache_key = None
        self._historico_cache_value = None
        self._recompensas_cache_key = None
        self._recompensas_cache_value = None
        self.caminho = caminho or os.path.join(pasta_app(), "dados.json")
        self.pasta = os.path.dirname(self.caminho)
        # O histórico de eventos fica em arquivo próprio (uma linha JSON por evento, só com acréscimos):
        # salvar uma ação grava poucas linhas novas em vez de reescrever o histórico inteiro.
        self.caminho_eventos = os.path.splitext(self.caminho)[0] + ".eventos.jsonl"
        self._ids_gravados = set()  # ids de eventos que já estão no arquivo de eventos
        self._reescrever_eventos = False  # True: o próximo salvamento reescreve o arquivo de eventos por inteiro
        self.aviso_recuperacao = None
        self._lote = 0  # > 0: dentro de "with dados.lote()": as gravações esperam o fim do bloco
        self._lote_pendente = False
        self._disco = None  # GravadorDisco quando a gravação é em segundo plano (o programa do PC liga)
        # True depois que alguma gravação do arquivo de eventos foi pedida: com o gravador em segundo plano o
        # arquivo pode ainda não existir no disco, e isso não pode zerar o selo como se não houvesse histórico.
        self._eventos_a_caminho = False
        # Selo do arquivo de eventos (SHA-256 do conteúdo, tamanho e se está em ordem), guardado no dados.json.
        # Ao abrir, se o arquivo é exatamente o que este programa gravou, não precisa conferir evento por evento.
        self._selo_esperado = None
        self._hash_eventos = None
        self._tamanho_eventos = 0
        self._eventos_ordenados = False
        self._ultima_chave_gravada = None
        self.d, migrou = self._carregar()
        if migrou:
            self.salvar()
        duracao = time.perf_counter() - inicio
        if duracao >= 0.15:
            logging.info("Desempenho: carregar dados levou %.0f ms", duracao * 1000)

    @staticmethod
    def _ler_json_dict(caminho):
        bruto = backups.abrir_json(caminho)  # as cópias de segurança novas são compactadas (.json.gz)
        if not isinstance(bruto, dict):
            raise ValueError("O arquivo JSON não contém um objeto de dados.")
        return bruto

    def _arquivar_corrompido(self):
        """Preserva o arquivo danificado sem sobrescrever uma corrupção anterior."""
        destino = self.caminho + ".corrompido"
        if os.path.exists(destino):
            marca = datetime.now().strftime("%Y%m%d-%H%M%S-%f")
            destino = self.caminho + f".corrompido-{marca}"
        os.replace(self.caminho, destino)
        return destino

    def _candidatos_recuperacao(self):
        """Backups que podem conter a última versão íntegra dos dados."""
        # as cópias completas mais novas primeiro (diárias, antes de sincronizar, manuais...), depois as antigas
        novas = [c["caminho"] for c in backups.listar_backups(self.pasta)
                 if c["tipo"] not in ("Arquivo ilegível guardado", "Antes de sincronizar (versão antiga)")]
        return tuple(novas) + (
            self.caminho + ".antes-da-sinc-wifi.json",
            os.path.join(self.pasta, "dados.antes-de-juntar.json"),
            os.path.join(self.pasta, "dados.antes-da-v5.json"),
        )

    def _acrescentar_aviso(self, texto):
        self.aviso_recuperacao = f"{self.aviso_recuperacao}\n\n{texto}" if self.aviso_recuperacao else texto

    @staticmethod
    def _evento_valido(e):
        return (isinstance(e, dict) and isinstance(e.get("id"), str)
                and isinstance(e.get("ts"), str) and isinstance(e.get("tipo"), str))

    def _ler_eventos(self):
        """Lê o arquivo de eventos. Retorna (eventos, linhas_ilegiveis, ilegivel_no_meio, precisa_reescrever);
        eventos é None quando o arquivo não existe. Uma última linha cortada (queda de energia no meio de
        uma gravação) é descartada em silêncio; linhas ruins no meio do arquivo geram aviso."""
        try:
            with open(self.caminho_eventos, "rb") as f:
                bruto = f.read()
        except FileNotFoundError:
            return None, 0, False, False
        self._hash_eventos = hashlib.sha256(bruto)
        self._tamanho_eventos = len(bruto)
        selo = self._selo_esperado
        confiavel = (isinstance(selo, dict) and selo.get("tamanho") == len(bruto)
                     and selo.get("sha") == self._hash_eventos.hexdigest())
        self._eventos_ordenados = bool(confiavel and selo.get("ordenado"))
        linhas = bruto.split(b"\n")
        terminou_em_quebra = bruto.endswith(b"\n") or not bruto
        # Caminho rápido: o arquivo todo é decodificado de uma vez (bem mais rápido que linha a linha).
        # Se qualquer linha estiver estranha, cai no caminho lento, que isola as linhas ruins.
        com_texto = [ln for ln in linhas if ln.strip()]
        try:
            todos = json.loads(b"[" + b",".join(com_texto) + b"]")
            # arquivo idêntico ao que foi gravado (selo): os eventos já foram conferidos ao gravar
            if len(todos) == len(com_texto) and (confiavel or all(self._evento_valido(e) for e in todos)):
                return todos, 0, False, not terminou_em_quebra
        except (ValueError, UnicodeError):
            pass
        eventos, ruins, ultimo_ruim = [], 0, -1
        ultima_com_texto = max((i for i, ln in enumerate(linhas) if ln.strip()), default=-1)
        for i, linha in enumerate(linhas):
            if not linha.strip():
                continue
            try:
                e = json.loads(linha.decode("utf-8"))
            except (ValueError, UnicodeError):
                e = None
            if self._evento_valido(e):
                eventos.append(e)
            else:
                ruins += 1
                ultimo_ruim = i
        ruim_no_meio = ruins > 0 and not (ruins == 1 and ultimo_ruim == ultima_com_texto)
        return eventos, ruins, ruim_no_meio, (ruins > 0 or not terminou_em_quebra)

    def _eventos_de_backups(self):
        """Eventos guardados nos backups completos (para o caso do arquivo de eventos ter sumido)."""
        for backup in self._candidatos_recuperacao():
            if not os.path.isfile(backup):
                continue
            try:
                lista = self._ler_json_dict(backup).get("eventos")
            except (json.JSONDecodeError, OSError, UnicodeError, ValueError):
                continue
            lista = [e for e in (lista or []) if self._evento_valido(e)]
            if lista:
                return lista, os.path.basename(backup)
        return [], None

    def _backup_antes_de_dividir(self):
        """Guarda o dados.json completo (com os eventos dentro) antes da primeira conversão."""
        destino = os.path.join(self.pasta, "dados.antes-do-historico-separado.json")
        if os.path.exists(self.caminho) and not os.path.exists(destino):
            try:
                shutil.copyfile(self.caminho, destino)
            except OSError:
                pass

    def _carregar(self):
        d, versao = None, VERSAO_DADOS
        migrou = False
        eventos_json, marca_eventos, do_arquivo_principal = [], None, False
        if os.path.exists(self.caminho):
            try:
                bruto = self._ler_json_dict(self.caminho)
            except (json.JSONDecodeError, OSError, UnicodeError, ValueError) as erro:
                # Não substitui silenciosamente os dados por um arquivo vazio: preserva o
                # arquivo quebrado e tenta recuperar um backup conhecido.
                try:
                    corrompido = self._arquivar_corrompido()
                except OSError as erro_arquivo:
                    corrompido = None
                    self.aviso_recuperacao = (
                        "O arquivo dados.json está corrompido e o Windows não permitiu preservá-lo. "
                        "Feche o programa e verifique as permissões antes de continuar.\n\n"
                        f"Detalhe: {erro_arquivo}"
                    )
                else:
                    self.aviso_recuperacao = (
                        f"O arquivo de dados não pôde ser lido ({erro}). "
                        f"O original foi preservado como {os.path.basename(corrompido)}."
                    )

                bruto = None
                if corrompido:
                    for backup in self._candidatos_recuperacao():
                        if not os.path.isfile(backup):
                            continue
                        try:
                            candidato = self._ler_json_dict(backup)
                            # Backups completos precisam ter estrutura de dados reconhecível.
                            if (not isinstance(candidato.get("tarefas"), list)
                                    or not isinstance(candidato.get("recompensas"), list)
                                    or not isinstance(candidato.get("config"), dict)):
                                continue
                            bruto = candidato
                            self.aviso_recuperacao += (
                                "\n\nUma cópia de segurança válida foi encontrada e os dados foram recuperados "
                                f"de {os.path.basename(backup)}."
                            )
                            migrou = True  # regrava o arquivo principal atomicamente ao terminar a carga
                            break
                        except (json.JSONDecodeError, OSError, UnicodeError, ValueError):
                            continue
                if bruto is None:
                    self.aviso_recuperacao += (
                        "\n\nNão foi encontrada uma cópia de segurança válida. O programa abrirá com "
                        "dados vazios; não apague o arquivo .corrompido, pois ele pode permitir recuperação manual."
                    )
            else:
                do_arquivo_principal = True
            if bruto is not None:
                versao = bruto.get("versao_dados", 1)
                marca_eventos = bruto.pop("eventos_arquivo", None)
                self._selo_esperado = bruto.pop("eventos_selo", None)
                eventos_json = [e for e in (bruto.get("eventos") or []) if self._evento_valido(e)]
                bruto["eventos"] = []
                d = _mesclar(PADRAO, bruto)
        if d is None:
            d, versao = copy.deepcopy(PADRAO), VERSAO_DADOS
        if not d.get("dispositivo_id"):
            d["dispositivo_id"] = uuid.uuid4().hex

        eventos_arquivo, ruins, ruim_no_meio, reescrever = self._ler_eventos()
        por_id = {e["id"]: e for e in (eventos_arquivo or [])}
        self._ids_gravados = set(por_id)
        so_no_json = [e for e in eventos_json if e["id"] not in por_id]
        if so_no_json:  # arquivo completo antigo (ou backup completo): esses eventos ainda não estão no arquivo de eventos
            for e in so_no_json:
                por_id[e["id"]] = e
            reescrever = True
        if marca_eventos and eventos_arquivo is None and not eventos_json:
            recuperados, origem = self._eventos_de_backups()  # arquivo de eventos sumiu: tenta um backup completo
            if recuperados:
                for e in recuperados:
                    por_id[e["id"]] = e
                reescrever = True
                self._acrescentar_aviso(
                    f"O arquivo de histórico ({os.path.basename(self.caminho_eventos)}) não foi encontrado. "
                    f"O histórico foi recuperado de {origem}; ações feitas depois dessa cópia podem faltar."
                )
            else:
                self._acrescentar_aviso(
                    f"O arquivo de histórico ({os.path.basename(self.caminho_eventos)}) não foi encontrado e não há "
                    "backup com o histórico: o saldo e as tarefas concluídas podem aparecer zerados. Se você "
                    "moveu a pasta, copie esse arquivo junto com o dados.json."
                )
        if ruim_no_meio:
            self._acrescentar_aviso(
                f"{ruins} linha(s) do histórico estavam ilegíveis e foram ignoradas "
                f"(detalhes em {os.path.basename(self.caminho_eventos)})."
            )
        if ruins:
            logging.warning("Arquivo de eventos: %s linha(s) ilegível(is) ignorada(s)", ruins)
        d["eventos"] = list(por_id.values())
        if reescrever:
            self._reescrever_eventos = True
        if eventos_json and not marca_eventos and do_arquivo_principal:
            # dados.json no formato antigo (eventos dentro): guarda uma cópia completa e converte agora
            self._backup_antes_de_dividir()
            migrou = True
        elif self._reescrever_eventos and (eventos_arquivo is None or so_no_json):
            migrou = True  # grava já o arquivo de eventos completo

        self._normalizar(d)
        if versao < VERSAO_DADOS:
            self._backup_antes_de_migrar()
            self._migrar_v2(d)
            migrou = True
        d["versao_dados"] = VERSAO_DADOS
        # Abertura rápida: se o que foi salvo junto (saldo, tarefas concluídas, estatísticas) já foi calculado com
        # estes mesmos eventos, hoje e com estas regras, não precisa recalcular tudo de novo.
        if (migrou or self._reescrever_eventos or self.aviso_recuperacao or ruins
                or not derivados_em_dia(d)):
            reconstruir(d)
        elif not (self._eventos_ordenados and len(d["eventos"]) == len(self._ids_gravados)):
            d["eventos"].sort(key=lambda e: (instante(e["ts"]), e["id"]))
        if d["eventos"] and self._eventos_ordenados:
            ultimo = d["eventos"][-1]
            self._ultima_chave_gravada = (instante(ultimo["ts"]), ultimo["id"])
        return d, migrou

    def _backup_antes_de_migrar(self):
        """Guarda uma cópia do arquivo antigo antes de converter para o modelo novo."""
        destino = os.path.join(self.pasta, "dados.antes-da-v5.json")
        if os.path.exists(self.caminho) and not os.path.exists(destino):
            try:
                shutil.copyfile(self.caminho, destino)
            except OSError:
                pass

    @staticmethod
    def _substituir(tmp, destino):
        """os.replace tolerando bloqueios breves do Windows (antivírus/indexador seguram o arquivo)."""
        esperas = (0.10, 0.25, 0.50, 1.0, 1.5)
        for tentativa, espera in enumerate((*esperas, None)):
            try:
                os.replace(tmp, destino)
                return
            except PermissionError:
                if tentativa == len(esperas):
                    raise
                time.sleep(espera)

    @staticmethod
    def _linha_evento(e):
        return json.dumps(e, ensure_ascii=False, separators=(",", ":")) + "\n"

    def _gravar_eventos(self):
        """Grava só o que falta no arquivo de eventos (acréscimo). Reescreve por inteiro apenas quando
        necessário: primeira conversão, linha cortada, ou eventos que sumiram da memória (ex.: dados adotados
        de outro aparelho). Retorna 'acrescimo', 'completo' ou None (nada a gravar)."""
        atuais = self.d["eventos"]
        novos = [e for e in atuais if e["id"] not in self._ids_gravados]
        sumiu_algum = len(atuais) - len(novos) != len(self._ids_gravados)
        if self._reescrever_eventos or sumiu_algum:
            ordem = sorted(atuais, key=lambda x: (instante(x["ts"]), x["id"]))
            conteudo = "".join(self._linha_evento(e) for e in ordem).encode("utf-8")
            self._no_disco(lambda: self._gravar_arquivo_atomico(self.caminho_eventos, conteudo))
            self._eventos_a_caminho = True
            self._ids_gravados = {e["id"] for e in atuais}
            self._reescrever_eventos = False
            self._hash_eventos, self._tamanho_eventos = hashlib.sha256(conteudo), len(conteudo)
            self._eventos_ordenados = True
            self._ultima_chave_gravada = (instante(ordem[-1]["ts"]), ordem[-1]["id"]) if ordem else None
            return "completo"
        if novos:
            conteudo = "".join(self._linha_evento(e) for e in novos).encode("utf-8")
            self._no_disco(lambda: self._acrescentar_no_arquivo(self.caminho_eventos, conteudo))
            self._eventos_a_caminho = True
            self._ids_gravados.update(e["id"] for e in novos)
            if self._hash_eventos is not None:
                self._hash_eventos.update(conteudo)
                self._tamanho_eventos += len(conteudo)
            chaves = [(instante(e["ts"]), e["id"]) for e in novos]
            anterior = self._ultima_chave_gravada
            if self._eventos_ordenados and all(anterior is None or c > anterior for c in chaves[:1]) \
                    and chaves == sorted(chaves):
                self._ultima_chave_gravada = chaves[-1]
            else:
                self._eventos_ordenados = False
            return "acrescimo"
        if not self._eventos_a_caminho and not os.path.exists(self.caminho_eventos):
            # Ainda sem nenhum evento: cria o arquivo vazio mesmo assim. Sem isso, ao reabrir o programa o
            # dados.json diria "meu histórico está em outro arquivo" e o arquivo não existiria (falso alarme).
            self._no_disco(lambda: open(self.caminho_eventos, "a", encoding="utf-8", newline="\n").close())
            self._eventos_a_caminho = True
            self._hash_eventos, self._tamanho_eventos = hashlib.sha256(b""), 0
            self._eventos_ordenados, self._ultima_chave_gravada = True, None
            return "criado"
        return None

    @contextlib.contextmanager
    def lote(self):
        """Várias alterações seguidas com uma gravação só, no fim (ex.: marcar e já resgatar). Pode aninhar."""
        self._lote += 1
        try:
            yield self
        finally:
            self._lote -= 1
            if not self._lote and self._lote_pendente:
                self._lote_pendente = False
                self.salvar()

    def salvar(self):
        if self._lote:
            self._lote_pendente = True
            return
        self._salvar_agora()

    def gravar_em_segundo_plano(self):
        """Liga a gravação em segundo plano (ver GravadorDisco). Sem chamar isto, gravar é imediato (celular, testes)."""
        if self._disco is None:
            self._disco = GravadorDisco()

    def esperar_disco(self, limite=30.0):
        """Espera as gravações pendentes chegarem ao disco (antes de copiar os arquivos ou de fechar)."""
        return True if self._disco is None else self._disco.esperar(limite)

    def _no_disco(self, tarefa):
        """Executa uma gravação agora ou, com o gravador ligado, na fila dele."""
        if self._disco is None:
            tarefa()
        else:
            self._disco.enviar(tarefa, self._regravar_tudo_depois)

    def _regravar_tudo_depois(self):
        self._reescrever_eventos = True

    def _salvar_agora(self):
        """Salva de forma atômica (flush/fsync, tolerando bloqueios breves do Windows). Os eventos vão primeiro
        para o arquivo de eventos; depois o estado (tarefas, recompensas, configurações) para o dados.json.
        Se o programa parar entre os dois, nada se perde: o saldo é recalculado dos eventos ao abrir.
        Com o gravador em segundo plano ligado, aqui só se montam os bytes; a gravação segue na fila dele."""
        inicio = time.perf_counter()
        modo_eventos = self._gravar_eventos()
        tempo_eventos = time.perf_counter() - inicio

        estado = {k: v for k, v in self.d.items() if k != "eventos"}
        estado["eventos"] = []
        estado["eventos_arquivo"] = os.path.basename(self.caminho_eventos)
        if self._hash_eventos is not None:
            estado["eventos_selo"] = {"sha": self._hash_eventos.hexdigest(), "tamanho": self._tamanho_eventos,
                                      "ordenado": self._eventos_ordenados}
        inicio_json = time.perf_counter()
        # dumps (em C): o json.dump com arquivo usa o codificador em Python puro, ~10x mais lento
        texto = json.dumps(estado, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
        tempo_json = time.perf_counter() - inicio_json

        def gravar():
            inicio_disco = time.perf_counter()
            tempo_disco, tempo_replace = self._gravar_arquivo_atomico(self.caminho, texto)
            duracao = time.perf_counter() - inicio_disco + tempo_eventos + tempo_json
            if duracao >= 0.15:
                logging.info(
                    "Desempenho: salvar dados (%s bytes) levou %.0f ms [eventos %s %.0f ms; JSON %.0f ms; "
                    "flush/fsync %.0f ms; replace %.0f ms]%s",
                    len(texto), duracao * 1000, modo_eventos or "-", tempo_eventos * 1000, tempo_json * 1000,
                    tempo_disco * 1000, tempo_replace * 1000, " (em segundo plano)" if self._disco else "",
                )
        self._no_disco(gravar)
        self.alteracoes += 1  # sem o gravador, só conta se gravou (uma falha sobe como exceção, como antes)

    @classmethod
    def _gravar_arquivo_atomico(cls, caminho, conteudo):
        """Grava `conteudo` (bytes) num temporário, confirma no disco e troca pelo arquivo. Devolve os tempos
        (fsync, troca) em segundos."""
        tmp = caminho + ".tmp"
        try:
            with open(tmp, "wb") as f:
                f.write(conteudo)
                inicio = time.perf_counter()
                f.flush()
                os.fsync(f.fileno())
                tempo_disco = time.perf_counter() - inicio
            inicio = time.perf_counter()
            cls._substituir(tmp, caminho)
            return tempo_disco, time.perf_counter() - inicio
        finally:
            try:
                if os.path.exists(tmp):
                    os.remove(tmp)
            except OSError:
                pass

    @staticmethod
    def _acrescentar_no_arquivo(caminho, conteudo):
        with open(caminho, "ab") as f:
            f.write(conteudo)
            f.flush()
            os.fsync(f.fileno())
