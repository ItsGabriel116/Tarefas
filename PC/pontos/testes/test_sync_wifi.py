"""Testes do servidor de sincronização Wi-Fi (sem interface gráfica) e da cópia leve usada na mesclagem."""
import gzip
import json
import os
import socket
import tempfile
import time
import unittest
from unittest import mock
import urllib.error
import urllib.request

import dados
import sync
import sync_incremental
import wifi_sync

TOKEN = "123456"


class AppFalso:
    """Faz o papel da janela: executa na hora o que o servidor pede para a 'thread da tela'."""

    def __init__(self, modelo):
        self.dados = modelo
        self.atualizacoes = 0

    def agendar_ui(self, callback):
        callback()

    def atualizar(self):
        self.atualizacoes += 1


def _concluir(modelo, nome):
    modelo.adicionar_tarefa(nome, "outra", "facil")
    tarefa = next(t for t in modelo.d["tarefas"] if t["nome"] == nome)
    ok, _ = modelo.alternar_tarefa(tarefa["id"])
    assert ok
    ok, _ = modelo.resgatar_tarefa(tarefa["id"])
    assert ok


class CopiarDadosTests(unittest.TestCase):
    def test_copia_nao_altera_o_original_e_compartilha_so_os_eventos(self):
        with tempfile.TemporaryDirectory() as pasta:
            m = dados.Dados(os.path.join(pasta, "dados.json"))
            _concluir(m, "A")
            copia = sync.copiar_dados(m.d)
            self.assertEqual(copia, m.d)
            self.assertIsNot(copia["eventos"], m.d["eventos"])
            self.assertIs(copia["eventos"][0], m.d["eventos"][0])  # eventos são imutáveis: não precisam ser copiados
            self.assertIsNot(copia["tarefas"][0], m.d["tarefas"][0])  # já tarefas e recompensas precisam
            copia["tarefas"][0]["nome"] = "outro"
            copia["config"]["pontos"]["outra"]["facil"] = 999
            self.assertEqual(m.d["tarefas"][0]["nome"], "A")
            self.assertEqual(m.d["config"]["pontos"]["outra"]["facil"], 10)

    def test_mesclar_nao_altera_os_originais(self):
        with tempfile.TemporaryDirectory() as p1, tempfile.TemporaryDirectory() as p2:
            a = dados.Dados(os.path.join(p1, "dados.json"))
            b = dados.Dados(os.path.join(p2, "dados.json"))
            _concluir(a, "A")
            _concluir(b, "B")
            antes_a, antes_b = json.dumps(a.d, sort_keys=True), json.dumps(b.d, sort_keys=True)
            r, mudou = sync.mesclar(a.d, b.d, retornar_alteracao=True)
            self.assertTrue(mudou)
            self.assertEqual(json.dumps(a.d, sort_keys=True), antes_a)
            self.assertEqual(json.dumps(b.d, sort_keys=True), antes_b)
            self.assertEqual(r["pontos"], 20)

    def test_mesclar_e_igual_nas_duas_ordens(self):
        with tempfile.TemporaryDirectory() as p1, tempfile.TemporaryDirectory() as p2:
            a = dados.Dados(os.path.join(p1, "dados.json"))
            b = dados.Dados(os.path.join(p2, "dados.json"))
            _concluir(a, "A")
            _concluir(b, "B")
            ab, ba = sync.mesclar(a.d, b.d), sync.mesclar(b.d, a.d)
            self.assertEqual(ab["pontos"], ba["pontos"])
            self.assertEqual({e["id"] for e in ab["eventos"]}, {e["id"] for e in ba["eventos"]})
            self.assertEqual(sorted(t["id"] for t in ab["tarefas"]), sorted(t["id"] for t in ba["tarefas"]))

    def test_mesclar_de_novo_nao_muda_nada(self):
        with tempfile.TemporaryDirectory() as p1, tempfile.TemporaryDirectory() as p2:
            a = dados.Dados(os.path.join(p1, "dados.json"))
            b = dados.Dados(os.path.join(p2, "dados.json"))
            _concluir(b, "B")
            primeiro = sync.mesclar(a.d, b.d)
            _, mudou = sync.mesclar(primeiro, b.d, retornar_alteracao=True)
            self.assertFalse(mudou)


class ServidorWifiTests(unittest.TestCase):
    def setUp(self):
        self.tmp_pc = tempfile.TemporaryDirectory()
        self.tmp_cel = tempfile.TemporaryDirectory()
        self.pc = dados.Dados(os.path.join(self.tmp_pc.name, "dados.json"))
        self.celular = dados.Dados(os.path.join(self.tmp_cel.name, "dados.json"))
        _concluir(self.pc, "Tarefa do PC")
        _concluir(self.celular, "Tarefa do celular")
        self.app = AppFalso(self.pc)
        self.servidor = wifi_sync.ServidorSinc(self.app, TOKEN, porta=0)
        self.porta = self.servidor.server.server_address[1]
        self.limite_original = wifi_sync.LIMITE_SYNC

    def tearDown(self):
        wifi_sync.LIMITE_SYNC = self.limite_original
        self.servidor.fechar()
        self.tmp_pc.cleanup()
        self.tmp_cel.cleanup()

    def _post(self, corpo, cabecalhos=None, token=TOKEN):
        cab = {"Content-Type": "application/json", "X-Lista-Token": token}
        cab.update(cabecalhos or {})
        req = urllib.request.Request(f"http://127.0.0.1:{self.porta}/sync", data=corpo, headers=cab, method="POST")
        with urllib.request.urlopen(req, timeout=10) as resp:
            return resp.status, dict(resp.headers), resp.read()

    def _pedido(self):
        return json.dumps({"dados": self.celular.d, "tenho": []}, ensure_ascii=False).encode("utf-8")

    def test_sem_gzip_a_resposta_e_a_de_sempre(self):
        status, cab, corpo = self._post(self._pedido())
        self.assertEqual(status, 200)
        self.assertNotIn("Content-Encoding", cab)
        resposta = json.loads(corpo.decode("utf-8"))
        self.assertEqual(resposta["dados"]["pontos"], 20)
        self.assertEqual(self.pc.pontos, 20)  # o PC também recebeu os pontos do celular
        self.assertGreaterEqual(self.app.atualizacoes, 1)

    def test_resposta_compactada_quando_o_cliente_aceita_gzip(self):
        status, cab, corpo = self._post(self._pedido(), {"Accept-Encoding": "gzip"})
        self.assertEqual(status, 200)
        self.assertEqual(cab.get("Content-Encoding"), "gzip")
        resposta = json.loads(gzip.decompress(corpo).decode("utf-8"))
        self.assertEqual(resposta["dados"]["pontos"], 20)
        self.assertEqual(len(resposta["dados"]["eventos"]), len(self.pc.d["eventos"]))

    def test_pedido_compactado_e_aceito(self):
        corpo = gzip.compress(self._pedido())
        status, _, resposta = self._post(corpo, {"Content-Encoding": "gzip"})
        self.assertEqual(status, 200)
        self.assertEqual(json.loads(resposta.decode("utf-8"))["dados"]["pontos"], 20)

    def test_segunda_sincronizacao_igual_nao_redesenha_a_tela(self):
        self._post(self._pedido())
        atualizacoes = self.app.atualizacoes
        status, _, _ = self._post(self._pedido())
        self.assertEqual(status, 200)
        self.assertEqual(self.app.atualizacoes, atualizacoes)

    def test_pedido_compactado_gigante_e_recusado(self):
        wifi_sync.LIMITE_SYNC = 50_000
        corpo = gzip.compress(b"0" * 400_000)  # pequeno no fio, grande depois de descompactar
        self.assertLess(len(corpo), 50_000)
        with self.assertRaises(urllib.error.HTTPError) as erro:
            self._post(corpo, {"Content-Encoding": "gzip"})
        self.assertEqual(erro.exception.code, 413)

    def test_compactacao_invalida_e_recusada(self):
        with self.assertRaises(urllib.error.HTTPError) as erro:
            self._post(b"isto nao e gzip", {"Content-Encoding": "gzip"})
        self.assertEqual(erro.exception.code, 400)

    def _rev(self, token=TOKEN):
        req = urllib.request.Request(
            f"http://127.0.0.1:{self.porta}/rev", data=b"{}", method="POST",
            headers={"Content-Type": "application/json", "X-Lista-Token": token},
        )
        with urllib.request.urlopen(req, timeout=10) as resp:
            return json.loads(resp.read().decode("utf-8"))

    def test_rev_e_barata_e_muda_so_quando_os_dados_do_pc_mudam(self):
        primeira = self._rev()
        self.assertTrue(primeira["gzip"])
        self.assertEqual(self._rev()["rev"], primeira["rev"])  # nada mudou: mesma revisão
        _concluir(self.pc, "Outra tarefa do PC")
        self.assertNotEqual(self._rev()["rev"], primeira["rev"])

    def test_rev_exige_o_token(self):
        with self.assertRaises(urllib.error.HTTPError) as erro:
            self._rev(token="000000")
        self.assertEqual(erro.exception.code, 403)

    def test_sync_devolve_a_rev_depois_de_aplicar_o_que_o_celular_mandou(self):
        _, _, corpo = self._post(self._pedido())
        resposta = json.loads(corpo.decode("utf-8"))
        self.assertEqual(resposta["rev"], self._rev()["rev"])  # a rev já vale para o estado novo do PC

    # ---------- versões ----------
    class VarFalsa:
        def __init__(self):
            self.texto = ""

        def set(self, texto):
            self.texto = texto

        def get(self):
            return self.texto

    def test_rev_e_sync_informam_o_protocolo_e_a_versao_do_pc(self):
        from versao import VERSAO_PC
        rev = self._rev()
        self.assertEqual(rev["protocolo"], dados.PROTOCOLO)
        self.assertEqual(rev["app_versao"], VERSAO_PC)
        _, _, corpo = self._post(self._pedido())
        resposta = json.loads(corpo.decode("utf-8"))
        self.assertEqual(resposta["protocolo"], dados.PROTOCOLO)
        self.assertEqual(resposta["app_versao"], VERSAO_PC)

    def test_celular_antigo_sem_protocolo_gera_aviso_na_tela_do_pc(self):
        self.app._var_contato = self.VarFalsa()
        antigo = json.dumps(self.celular.d, ensure_ascii=False).encode("utf-8")  # formato antigo: só os dados
        self._post(antigo)
        self.assertIn("versão antiga", self.app._var_contato.get())
        self.assertIn("último contato do celular", self.app._var_contato.get())

    def test_celular_na_mesma_versao_nao_gera_aviso(self):
        self.app._var_contato = self.VarFalsa()
        pedido = json.dumps({"dados": self.celular.d, "tenho": [], "protocolo": dados.PROTOCOLO,
                             "app_versao": "0.9.2"}, ensure_ascii=False).encode("utf-8")
        self._post(pedido)
        self.assertNotIn("atenção", self.app._var_contato.get())
        self.assertIn("último contato do celular", self.app._var_contato.get())

    def test_celular_mais_novo_gera_aviso_para_atualizar_o_pc(self):
        self.app._var_contato = self.VarFalsa()
        pedido = json.dumps({"dados": self.celular.d, "tenho": [], "protocolo": dados.PROTOCOLO + 1,
                             "app_versao": "9.0.0"}, ensure_ascii=False).encode("utf-8")
        self._post(pedido)
        self.assertIn("mais nova", self.app._var_contato.get())

    def test_sincronizar_guarda_copia_completa_uma_por_dia(self):
        self._post(self._pedido())
        copias = [n for n in os.listdir(self.tmp_pc.name) if n.startswith("dados.antes-da-sinc-")]
        self.assertEqual(len(copias), 1)
        import backups
        copia = backups.abrir_json(os.path.join(self.tmp_pc.name, copias[0]))  # compactada (.json.gz)
        self.assertEqual(len(copia["eventos"]), 1)  # o histórico do PC de antes da mesclagem está dentro
        self.assertEqual(copia["pontos"], 10)
        self.assertEqual(os.listdir(self.tmp_pc.name).count(copias[0]), 1)
        self.assertNotIn("dados.json.antes-da-sinc-wifi.json", os.listdir(self.tmp_pc.name))
        # uma segunda sincronização no mesmo dia não sobrescreve a cópia do começo do dia
        _concluir(self.celular, "Outra do celular")
        self._post(self._pedido())
        self.assertEqual(backups.abrir_json(os.path.join(self.tmp_pc.name, copias[0]))["pontos"], 10)

    def test_token_errado_e_recusado(self):
        with self.assertRaises(urllib.error.HTTPError) as erro:
            self._post(self._pedido(), token="000000")
        self.assertEqual(erro.exception.code, 403)

class SincronizacaoIncrementalTests(unittest.TestCase):
    """Troca só dos eventos novos (sync_incremental.py): o PC confere a base do celular antes de confiar nela."""

    def setUp(self):
        self.tmp_pc = tempfile.TemporaryDirectory()
        self.tmp_cel = tempfile.TemporaryDirectory()
        self.pc = dados.Dados(os.path.join(self.tmp_pc.name, "dados.json"))
        self.celular = dados.Dados(os.path.join(self.tmp_cel.name, "dados.json"))
        _concluir(self.pc, "Tarefa do PC")
        _concluir(self.celular, "Tarefa do celular")
        self.app = AppFalso(self.pc)
        self.servidor = wifi_sync.ServidorSinc(self.app, TOKEN, porta=0)
        self.porta = self.servidor.server.server_address[1]

    def tearDown(self):
        self.servidor.fechar()
        self.tmp_pc.cleanup()
        self.tmp_cel.cleanup()

    def _enviar(self, caminho, objeto):
        req = urllib.request.Request(
            f"http://127.0.0.1:{self.porta}{caminho}", data=json.dumps(objeto).encode("utf-8"),
            headers={"Content-Type": "application/json", "X-Lista-Token": TOKEN}, method="POST")
        with urllib.request.urlopen(req, timeout=10) as resp:
            return json.loads(resp.read().decode("utf-8"))

    def _ids(self, modelo):
        return {e["id"] for e in modelo.d["eventos"]}

    def _sync(self, base, so_novos=True):
        """Faz o que o celular faz: manda só o que a base não cobre. base=None: manda tudo (n = 0)."""
        conhecidos = base["ids"] if base else frozenset()
        dados_enviados = sync_incremental.sem_conhecidos(self.celular.d, conhecidos if so_novos else frozenset())
        resposta = self._enviar("/sync", {"dados": dados_enviados, "tenho": [],
                                          "incremental": sync_incremental.pedido_da_base(base)})
        return resposta, dados_enviados

    def test_rev_avisa_que_sabe_a_troca_incremental(self):
        self.assertTrue(self._enviar("/rev", {})["incremental"])

    def test_primeira_troca_devolve_so_o_que_o_celular_nao_tem(self):
        resposta, enviados = self._sync(None)
        self.assertTrue(resposta["incremental"])
        devolvidos = {e["id"] for e in resposta["dados"]["eventos"]}
        self.assertEqual(devolvidos, self._ids(self.pc) - self._ids(self.celular))  # só o evento do PC
        self.assertEqual(self._ids(self.pc), self._ids(self.celular) | devolvidos)  # e o PC recebeu o do celular
        self.assertEqual(len(enviados["eventos"]), len(self._ids(self.celular)))

    def test_segunda_troca_manda_e_recebe_so_os_eventos_novos(self):
        resposta, _ = self._sync(None)
        mesclado = sync.mesclar(self.celular.d, resposta["dados"])
        self.celular.d = mesclado
        base = sync_incremental.nova_base(self._ids(self.celular))
        _concluir(self.celular, "Nova do celular")
        _concluir(self.pc, "Nova do PC")
        resposta, enviados = self._sync(base)
        novos_celular = self._ids(self.celular) - base["ids"]
        self.assertTrue(novos_celular)
        self.assertEqual({e["id"] for e in enviados["eventos"]}, novos_celular)  # só o que a base não cobre
        novos_pc = {e["id"] for e in resposta["dados"]["eventos"]}
        self.assertTrue(novos_pc)
        self.assertTrue(novos_pc.isdisjoint(base["ids"]))
        self.celular.d = sync.mesclar(self.celular.d, resposta["dados"])
        self.assertEqual(self._ids(self.pc), self._ids(self.celular))
        self.assertEqual(self.pc.pontos, self.celular.pontos)

    def test_base_que_nao_bate_manda_refazer_e_nao_aplica_nada(self):
        self._sync(None)
        antes = self._ids(self.pc)
        falsa = sync_incremental.nova_base(["a", "b", "c"])
        resposta = self._enviar("/sync", {"dados": self.celular.d, "tenho": [],
                                          "incremental": sync_incremental.pedido_da_base(falsa)})
        self.assertTrue(resposta.get("refazer"))
        self.assertNotIn("dados", resposta)
        self.assertEqual(self._ids(self.pc), antes)

    def test_pc_que_perdeu_eventos_da_base_manda_refazer(self):
        resposta, _ = self._sync(None)
        self.celular.d = sync.mesclar(self.celular.d, resposta["dados"])
        base = sync_incremental.nova_base(self._ids(self.celular))
        self.pc.d["eventos"] = self.pc.d["eventos"][:1]  # ex.: cópia antiga restaurada no PC
        resposta = self._enviar("/sync", {"dados": sync_incremental.sem_conhecidos(self.celular.d, base["ids"]),
                                          "tenho": [], "incremental": sync_incremental.pedido_da_base(base)})
        self.assertTrue(resposta.get("refazer"))

    def test_celular_sem_incremental_continua_recebendo_tudo(self):
        resposta = self._enviar("/sync", {"dados": self.celular.d, "tenho": []})
        self.assertNotIn("incremental", resposta)
        self.assertEqual({e["id"] for e in resposta["dados"]["eventos"]}, self._ids(self.pc))


class LimiteDeTentativasTests(unittest.TestCase):
    """O código de pareamento tem só 6 dígitos: errar várias vezes seguidas bloqueia o endereço por um tempo."""

    class Relogio:
        def __init__(self):
            self.t = 1000.0

        def __call__(self):
            return self.t

    def test_bloqueia_no_quinto_erro_e_libera_depois_do_tempo(self):
        relogio = self.Relogio()
        limite = wifi_sync.LimiteTentativas(maximo=5, janela=300, bloqueio=300, relogio=relogio)
        for _ in range(4):
            limite.falhou("10.0.0.5")
            self.assertEqual(limite.bloqueado("10.0.0.5"), 0)
        limite.falhou("10.0.0.5")
        self.assertGreater(limite.bloqueado("10.0.0.5"), 0)
        self.assertEqual(limite.bloqueado("10.0.0.6"), 0)  # outro aparelho não é afetado
        relogio.t += 299
        self.assertGreater(limite.bloqueado("10.0.0.5"), 0)
        relogio.t += 2
        self.assertEqual(limite.bloqueado("10.0.0.5"), 0)

    def test_erros_espalhados_alem_da_janela_nao_bloqueiam_e_acertar_zera(self):
        relogio = self.Relogio()
        limite = wifi_sync.LimiteTentativas(maximo=3, janela=60, bloqueio=300, relogio=relogio)
        limite.falhou("a"); limite.falhou("a")
        relogio.t += 120  # os dois erros antigos saíram da janela
        limite.falhou("a")
        self.assertEqual(limite.bloqueado("a"), 0)
        limite.falhou("a")
        limite.acertou("a")  # acertou: a conta recomeça
        limite.falhou("a"); limite.falhou("a")
        self.assertEqual(limite.bloqueado("a"), 0)

    def test_estado_nao_cresce_sem_limite(self):
        relogio = self.Relogio()
        limite = wifi_sync.LimiteTentativas(relogio=relogio)
        for i in range(3000):
            relogio.t += 0.001
            limite.falhou(f"ip{i}")
        self.assertLessEqual(len(limite._estado), 1001)


class BloqueioNoServidorTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.pc = dados.Dados(os.path.join(self.tmp.name, "dados.json"))
        self.relogio = LimiteDeTentativasTests.Relogio()
        self.limite = wifi_sync.LimiteTentativas(maximo=3, janela=300, bloqueio=300, relogio=self.relogio)
        self.servidor = wifi_sync.ServidorSinc(AppFalso(self.pc), TOKEN, porta=0, limite=self.limite)
        self.porta = self.servidor.server.server_address[1]

    def tearDown(self):
        self.servidor.fechar()
        self.tmp.cleanup()

    def _rev(self, token):
        req = urllib.request.Request(f"http://127.0.0.1:{self.porta}/rev", data=b"{}", method="POST",
                                     headers={"Content-Type": "application/json", "X-Lista-Token": token})
        try:
            with urllib.request.urlopen(req, timeout=10) as resp:
                return resp.status
        except urllib.error.HTTPError as erro:
            return erro.code

    def test_codigo_errado_varias_vezes_leva_a_429_ate_com_o_codigo_certo(self):
        self.assertEqual([self._rev("000000") for _ in range(3)], [403, 403, 403])
        self.assertEqual(self._rev("000000"), 429)
        self.assertEqual(self._rev(TOKEN), 429)  # bloqueado mesmo com o código certo
        self.relogio.t += 301
        self.assertEqual(self._rev(TOKEN), 200)  # passou o tempo: volta ao normal

    def test_acertar_no_meio_zera_a_conta(self):
        self.assertEqual([self._rev("000000") for _ in range(2)], [403, 403])
        self.assertEqual(self._rev(TOKEN), 200)
        self.assertEqual([self._rev("000000") for _ in range(2)], [403, 403])
        self.assertEqual(self._rev(TOKEN), 200)


class ConexaoParadaTests(unittest.TestCase):
    """Uma conexão que abre e para não pode segurar uma thread do servidor para sempre."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.pc = dados.Dados(os.path.join(self.tmp.name, "dados.json"))
        self.timeout_original = wifi_sync.TIMEOUT_CONEXAO
        wifi_sync.TIMEOUT_CONEXAO = 0.5
        self.servidor = wifi_sync.ServidorSinc(AppFalso(self.pc), TOKEN, porta=0)
        self.porta = self.servidor.server.server_address[1]

    def tearDown(self):
        wifi_sync.TIMEOUT_CONEXAO = self.timeout_original
        self.servidor.fechar()
        self.tmp.cleanup()

    def _fechada_pelo_servidor(self, enviar):
        with socket.create_connection(("127.0.0.1", self.porta), timeout=5) as s:
            if enviar:
                s.sendall(enviar)
            inicio = time.monotonic()
            try:
                while s.recv(4096):  # o servidor pode responder (ex.: 408) antes de fechar
                    pass
            except socket.timeout:
                return False, time.monotonic() - inicio
            return True, time.monotonic() - inicio

    def test_conexao_aberta_sem_enviar_nada_e_encerrada(self):
        fechou, demorou = self._fechada_pelo_servidor(b"")
        self.assertTrue(fechou)
        self.assertLess(demorou, 4)

    def test_corpo_incompleto_e_encerrado_e_o_servidor_continua_funcionando(self):
        cabecalho = (b"POST /sync HTTP/1.1\r\nHost: x\r\nX-Lista-Token: " + TOKEN.encode()
                     + b"\r\nContent-Length: 1000\r\n\r\n{\"dados\"")  # promete 1000 bytes e manda 8
        fechou, demorou = self._fechada_pelo_servidor(cabecalho)
        self.assertTrue(fechou)
        self.assertLess(demorou, 4)
        req = urllib.request.Request(f"http://127.0.0.1:{self.porta}/rev", data=b"{}", method="POST",
                                     headers={"X-Lista-Token": TOKEN})
        with urllib.request.urlopen(req, timeout=5) as resp:
            self.assertEqual(resp.status, 200)


class NovoCodigoTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.pc = dados.Dados(os.path.join(self.tmp.name, "dados.json"))
        self.servidor = wifi_sync.ServidorSinc(AppFalso(self.pc), TOKEN, porta=0)
        self.porta = self.servidor.server.server_address[1]

    def tearDown(self):
        self.servidor.fechar()
        self.tmp.cleanup()

    def _rev(self, token):
        req = urllib.request.Request(f"http://127.0.0.1:{self.porta}/rev", data=b"{}", method="POST",
                                     headers={"X-Lista-Token": token})
        with urllib.request.urlopen(req, timeout=5) as resp:
            return resp.status

    def test_codigo_novo_tem_6_digitos_e_e_diferente(self):
        for _ in range(200):
            novo = wifi_sync.novo_codigo(TOKEN)
            self.assertRegex(novo, r"^\d{6}$")
            self.assertNotEqual(novo, TOKEN)

    def test_trocar_o_codigo_vale_na_hora_sem_reiniciar(self):
        self.assertEqual(self._rev(TOKEN), 200)
        self.servidor.definir_token("654321")
        with self.assertRaises(urllib.error.HTTPError) as erro:
            self._rev(TOKEN)  # o código antigo deixa de valer
        self.assertEqual(erro.exception.code, 403)
        self.assertEqual(self._rev("654321"), 200)


class ErroDoServidorTests(unittest.TestCase):
    def test_porta_em_uso_explica_a_outra_copia(self):
        texto = wifi_sync.explicar_erro_servidor(OSError(10048, "Only one usage of each socket address"))
        self.assertIn("8765", texto)
        self.assertIn("já está em uso", texto)

    def test_acesso_negado_explica_o_firewall_do_windows(self):
        texto = wifi_sync.explicar_erro_servidor(OSError(10013, "acesso negado"))
        self.assertIn("firewall", texto.lower())
        self.assertIn("Permitir acesso", texto)
        self.assertIn("Privada", texto)
        self.assertIn("acesso negado", texto)  # o detalhe técnico continua disponível

    def test_erro_desconhecido_tambem_orienta_em_portugues(self):
        texto = wifi_sync.explicar_erro_servidor(OSError("falhou"))
        self.assertIn("Firewall", texto)
        self.assertIn("falhou", texto)

    def test_servidor_real_em_porta_ocupada_levanta_erro_explicavel(self):
        with tempfile.TemporaryDirectory() as tmp:
            pc = dados.Dados(os.path.join(tmp, "dados.json"))
            primeiro = wifi_sync.ServidorSinc(AppFalso(pc), TOKEN, porta=0)
            try:
                porta = primeiro.server.server_address[1]
                with self.assertRaises(OSError) as erro:
                    wifi_sync.ServidorSinc(AppFalso(pc), TOKEN, porta=porta)
                self.assertIn("já está em uso", wifi_sync.explicar_erro_servidor(erro.exception, porta))
            finally:
                primeiro.fechar()


class ConfiguracaoDoCodigoTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.caminho = os.path.join(self.tmp.name, "wifi_sync.json")

    def tearDown(self):
        self.tmp.cleanup()

    def test_cria_codigo_de_6_digitos_e_grava_sem_deixar_temporario(self):
        cfg = wifi_sync.configuracao(self.caminho)
        self.assertRegex(cfg["token"], r"^\d{6}$")
        with open(self.caminho, encoding="utf-8") as f:
            self.assertEqual(json.load(f)["token"], cfg["token"])
        self.assertEqual(os.listdir(self.tmp.name), ["wifi_sync.json"])

    def test_falha_no_meio_da_gravacao_preserva_o_arquivo_antigo(self):
        wifi_sync.salvar_configuracao(self.caminho, {"token": "111111", "bandeja": True})
        with mock.patch("wifi_sync.json.dump", side_effect=OSError("disco cheio")):
            with self.assertLogs(level="WARNING"):
                self.assertFalse(wifi_sync.salvar_configuracao(self.caminho, {"token": "222222"}))
        with open(self.caminho, encoding="utf-8") as f:
            self.assertEqual(json.load(f), {"token": "111111", "bandeja": True})
        self.assertEqual(os.listdir(self.tmp.name), ["wifi_sync.json"])  # o temporário não sobra

    def test_falha_ao_trocar_o_arquivo_e_registrada_e_preserva_o_antigo(self):
        wifi_sync.salvar_configuracao(self.caminho, {"token": "111111"})
        with mock.patch("wifi_sync.os.replace", side_effect=OSError("sem permissão")):
            with self.assertLogs(level="WARNING"):
                self.assertFalse(wifi_sync.salvar_configuracao(self.caminho, {"token": "222222"}))
        self.assertEqual(wifi_sync.configuracao(self.caminho)["token"], "111111")

    def test_salvar_devolve_true_quando_grava(self):
        self.assertTrue(wifi_sync.salvar_configuracao(self.caminho, {"token": "123456", "bandeja": False}))
        self.assertFalse(wifi_sync.configuracao(self.caminho)["bandeja"])

    def test_arquivo_ilegivel_ou_de_outro_tipo_gera_codigo_novo(self):
        for conteudo in ("{quebrado", "[1, 2]"):
            with open(self.caminho, "w", encoding="utf-8") as f:
                f.write(conteudo)
            self.assertRegex(wifi_sync.configuracao(self.caminho)["token"], r"^\d{6}$")


if __name__ == "__main__":
    unittest.main()


def setUpModule():
    # Coleta agora, na linha principal, o lixo dos testes de interface anteriores (fontes e imagens do Tk). Se a
    # coleta acontecesse dentro da linha do servidor HTTP, o Tk pediria a linha principal, que está esperando a
    # resposta desse mesmo servidor: os dois ficavam parados até estourar o tempo (falha intermitente).
    import gc
    gc.collect()
