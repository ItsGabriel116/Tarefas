"""Pareamento e pedidos assinados entre o servidor do PC e o cliente do celular DE VERDADE (wifi_cliente.py)."""
import importlib.util
import json
import os
import tempfile
import unittest
import urllib.error
import urllib.request

import dados
import sync_assinatura
import wifi_sync
from test_sync_wifi import AppFalso, TOKEN, _concluir

_AQUI = os.path.dirname(os.path.abspath(__file__))
_CANDIDATOS = [os.environ.get("LISTA_CELULAR_SRC", ""),
               os.path.join(_AQUI, "..", "..", "..", "Celular", "src"),          # repositório único: PC/pontos/testes
               os.path.join(_AQUI, "..", "..", "..", "apk", "Celular", "src")]
CLIENTE = next((os.path.join(p, "wifi_cliente.py") for p in _CANDIDATOS
                if p and os.path.exists(os.path.join(p, "wifi_cliente.py"))), None)


def _carregar_cliente():
    spec = importlib.util.spec_from_file_location("wifi_cliente_do_celular", CLIENTE)
    modulo = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modulo)
    return modulo


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.pc = dados.Dados(os.path.join(self.tmp.name, "dados.json"))
        self.chaves = {}
        self.gravacoes = []
        self.servidor = wifi_sync.ServidorSinc(AppFalso(self.pc), TOKEN, porta=0, chaves=self.chaves,
                                               ao_mudar_chaves=lambda: self.gravacoes.append(dict(self.chaves)))
        self.porta = self.servidor.server.server_address[1]

    def tearDown(self):
        self.servidor.fechar()
        self.tmp.cleanup()

    def post(self, caminho, corpo, cabecalhos=None):
        req = urllib.request.Request(f"http://127.0.0.1:{self.porta}{caminho}", data=corpo, method="POST",
                                     headers={"Content-Type": "application/json", **(cabecalhos or {})})
        try:
            with urllib.request.urlopen(req, timeout=10) as resp:
                return resp.status, resp.read(), resp.headers
        except urllib.error.HTTPError as erro:
            return erro.code, b"", erro.headers


class ServidorAssinadoTests(Base):
    ID = "aparelho-de-teste"

    def parear(self, codigo=TOKEN):
        privado, publico = sync_assinatura.novo_par()
        _, corpo, _ = self.post("/parear", json.dumps({"id": self.ID, "a": publico}).encode())
        chave = sync_assinatura.chave_comum(privado, json.loads(corpo)["b"])
        status, corpo, _ = self.post("/parear/confirmar", json.dumps(
            {"id": self.ID, "prova": sync_assinatura.prova(chave, "celular", codigo)}).encode())
        return status, chave, corpo

    def assinado(self, chave, momento, caminho="/rev", corpo=b"{}"):
        return self.post(caminho, corpo, {"X-Lista-Id": self.ID, "X-Lista-Momento": str(momento),
                                          "X-Lista-Assinatura": sync_assinatura.assinar(chave, momento, caminho, corpo)})

    def test_parear_e_pedir_assinado_sem_enviar_o_codigo(self):
        status, chave, corpo = self.parear()
        self.assertEqual(status, 200)
        self.assertTrue(sync_assinatura.confere(sync_assinatura.prova(chave, "pc", TOKEN), json.loads(corpo)["prova"]))
        self.assertEqual(self.chaves, {self.ID: chave})
        self.assertEqual(self.gravacoes, [{self.ID: chave}])  # quem criou o servidor é avisado para gravar
        status, resposta, cab = self.assinado(chave, 1000)
        self.assertEqual(status, 200)
        self.assertTrue(sync_assinatura.confere(
            sync_assinatura.assinar(chave, "1000", "resposta:/rev", resposta), cab.get("X-Lista-Assinatura")))

    def test_pedido_repetido_alterado_ou_de_desconhecido_e_recusado(self):
        _, chave, _ = self.parear()
        self.assertEqual(self.assinado(chave, 1000)[0], 200)
        self.assertEqual(self.assinado(chave, 1000)[0], 401)  # o mesmo pedido de novo (copiado da rede)
        self.assertEqual(self.assinado(chave, 999)[0], 401)
        self.assertEqual(self.assinado(chave, 1001)[0], 200)
        status, _, _ = self.post("/rev", b'{"x":1}', {  # assinatura de outro corpo
            "X-Lista-Id": self.ID, "X-Lista-Momento": "2000",
            "X-Lista-Assinatura": sync_assinatura.assinar(chave, 2000, "/rev", b"{}")})
        self.assertEqual(status, 401)
        self.assertEqual(self.post("/rev", b"{}", {"X-Lista-Id": "outro-aparelho", "X-Lista-Momento": "1",
                                                   "X-Lista-Assinatura": "00"})[0], 401)

    def test_codigo_errado_nao_pareia_e_conta_para_o_bloqueio(self):
        for _ in range(5):
            self.assertEqual(self.parear("000000")[0], 403)
        self.assertEqual(self.chaves, {})
        self.assertEqual(self.post("/parear", b'{"id":"aparelho-de-teste","a":"2"}')[0], 429)

    def test_numero_publico_invalido_e_confirmacao_sem_pedido(self):
        for a in ("0", "1", "zz", ""):
            self.assertEqual(self.post("/parear", json.dumps({"id": self.ID, "a": a}).encode())[0], 400)
        self.assertEqual(self.post("/parear/confirmar", json.dumps({"id": self.ID, "prova": "x"}).encode())[0], 409)

    def test_novo_codigo_esquece_os_pareados_e_o_codigo_antigo_continua_valendo_para_celular_antigo(self):
        _, chave, _ = self.parear()
        self.assertEqual(self.post("/rev", b"{}", {"X-Lista-Token": TOKEN})[0], 200)  # celular antigo: como antes
        self.servidor.definir_token("654321")
        self.assertEqual(self.chaves, {})
        self.assertEqual(self.assinado(chave, 5000)[0], 401)


@unittest.skipUnless(CLIENTE, "wifi_cliente.py do celular não está por perto (defina LISTA_CELULAR_SRC)")
class ClienteDoCelularTests(Base):
    def setUp(self):
        super().setUp()
        self.cliente = _carregar_cliente()
        self.arquivo = os.path.join(self.tmp.name, "wifi_chave.json")
        self.cliente.usar_assinatura(self.arquivo, "celular-de-teste")
        self.vistos = []
        original = self.cliente.urllib.request.Request

        def espiar(url, data=None, headers=None, method=None):
            self.vistos.append((url, dict(headers or {}), data))
            return original(url, data=data, headers=headers or {}, method=method)

        self.cliente.urllib.request.Request = espiar
        self.addCleanup(setattr, self.cliente.urllib.request, "Request", original)

    def test_sincroniza_pareado_e_o_codigo_nunca_trafega(self):
        _concluir(self.pc, "Do PC")
        info = self.cliente.consultar_rev("127.0.0.1", TOKEN, self.porta)
        self.assertTrue(info.get("rev"))
        resposta = self.cliente._post("127.0.0.1", TOKEN, "/sync", {"dados": self.pc.d, "tenho": []}, self.porta,
                                      compactar=True)
        self.assertIn("dados", resposta)
        self.assertTrue(os.path.exists(self.arquivo))
        for url, cab, corpo in self.vistos:
            self.assertNotIn("X-Lista-Token", cab)
            self.assertNotIn(TOKEN.encode(), corpo or b"")
        self.assertEqual(sum(1 for url, _, _ in self.vistos if url.endswith("/parear")), 1)  # pareou uma vez só

    def test_conteudo_trafega_cifrado_nos_dois_sentidos(self):
        _concluir(self.pc, "Tarefa secreta do PC")
        respostas = []
        abrir = self.cliente.urllib.request.urlopen

        class Gravada:  # devolve ao cliente a mesma resposta, depois de anotar os bytes que vieram pela rede
            def __init__(self, resp, url):
                self.headers, self._bruto = resp.headers, resp.read()
                respostas.append((url, self._bruto, resp.headers.get("X-Lista-Cifra")))

            def read(self):
                return self._bruto

            def __enter__(self):
                return self

            def __exit__(self, *erro):
                return False

        def espiar_resposta(req, timeout=None):
            with abrir(req, timeout=timeout) as resp:
                return Gravada(resp, req.full_url)

        meu = dados.Dados(os.path.join(self.tmp.name, "celular.json"))
        _concluir(meu, "Tarefa secreta do celular")
        self.cliente._post("127.0.0.1", TOKEN, "/sync", {"dados": meu.d, "tenho": []}, self.porta)
        self.vistos.clear()
        self.cliente.urllib.request.urlopen = espiar_resposta
        self.addCleanup(setattr, self.cliente.urllib.request, "urlopen", abrir)
        resposta = self.cliente._post("127.0.0.1", TOKEN, "/sync", {"dados": meu.d, "tenho": []}, self.porta,
                                      compactar=True)
        self.assertIn("Tarefa secreta do PC", json.dumps(resposta, ensure_ascii=False))  # o celular lê normalmente
        pedidos = [(cab, corpo) for url, cab, corpo in self.vistos if url.endswith("/sync")]
        self.assertTrue(pedidos)
        for cab, corpo in pedidos:  # o que foi para a rede
            self.assertEqual(cab.get("X-Lista-Cifra"), "1")
            self.assertNotIn(b"secreta", corpo)
            self.assertNotIn(b'"dados"', corpo)
        url, bruto, cifra = respostas[0]  # o que voltou pela rede
        self.assertTrue(url.endswith("/sync"))
        self.assertEqual(cifra, "1")
        self.assertNotIn(b"secreta", bruto)
        self.assertNotIn(b'"dados"', bruto)

    def test_pareado_com_pc_antigo_passa_a_cifrar_quando_o_pc_avisa(self):
        self.cliente.consultar_rev("127.0.0.1", TOKEN, self.porta)
        with open(self.arquivo, encoding="utf-8") as f:
            guardado = json.load(f)
        self.assertTrue(guardado["cifra"])
        guardado["cifra"] = False  # como ficou quem pareou com o PC 1.3.8/1.3.9 (sem cifra)
        with open(self.arquivo, "w", encoding="utf-8") as f:
            json.dump(guardado, f)
        self.vistos.clear()
        self.cliente.consultar_rev("127.0.0.1", TOKEN, self.porta)  # vai sem cifra; o PC responde "cifra": true
        self.assertNotIn("X-Lista-Cifra", self.vistos[-1][1])
        self.cliente.consultar_rev("127.0.0.1", TOKEN, self.porta)
        self.assertEqual(self.vistos[-1][1].get("X-Lista-Cifra"), "1")
        self.assertEqual(sum(1 for url, _, _ in self.vistos if "/parear" in url), 0)  # sem parear de novo

    def test_codigo_errado_da_403_e_nao_guarda_chave(self):
        with self.assertRaises(urllib.error.HTTPError) as erro:
            self.cliente.consultar_rev("127.0.0.1", "000000", self.porta)
        self.assertEqual(erro.exception.code, 403)
        self.assertFalse(os.path.exists(self.arquivo))

    def test_pc_trocou_o_codigo_o_celular_pareia_de_novo_sozinho_com_o_codigo_novo(self):
        self.cliente.consultar_rev("127.0.0.1", TOKEN, self.porta)
        self.servidor.definir_token("654321")
        with self.assertRaises(urllib.error.HTTPError) as erro:  # ainda com o código antigo: recusado
            self.cliente.consultar_rev("127.0.0.1", TOKEN, self.porta)
        self.assertEqual(erro.exception.code, 403)
        self.assertTrue(self.cliente.consultar_rev("127.0.0.1", "654321", self.porta).get("rev"))

    def test_pc_reiniciado_sem_as_chaves_pareia_de_novo(self):
        self.cliente.consultar_rev("127.0.0.1", TOKEN, self.porta)
        self.chaves.clear()
        self.assertTrue(self.cliente.consultar_rev("127.0.0.1", TOKEN, self.porta).get("rev"))
        self.assertEqual(len(self.chaves), 1)

    def test_resposta_sem_assinatura_do_pc_e_rejeitada(self):
        self.cliente.consultar_rev("127.0.0.1", TOKEN, self.porta)
        original = sync_assinatura.assinar
        chamadas = {"n": 0}

        def adulterar(chave, momento, caminho, corpo):  # o "PC" assina a resposta com outra coisa
            return original(chave, momento, caminho, corpo + (b"x" if caminho.startswith("resposta:") and not chamadas["n"] else b""))

        # o servidor e o cliente usam o mesmo módulo neste teste: adultera só a assinatura feita pelo servidor
        wifi_sync.sync_assinatura = type("Falso", (), {**{k: getattr(sync_assinatura, k) for k in dir(sync_assinatura)},
                                                       "assinar": staticmethod(adulterar)})
        self.addCleanup(setattr, wifi_sync, "sync_assinatura", sync_assinatura)
        with self.assertRaises(self.cliente.RespostaNaoConfere):
            self.cliente.consultar_rev("127.0.0.1", TOKEN, self.porta)


if __name__ == "__main__":
    unittest.main()


def setUpModule():
    # Coleta agora, na linha principal, o lixo dos testes de interface anteriores (fontes e imagens do Tk). Se a
    # coleta acontecesse dentro da linha do servidor HTTP, o Tk pediria a linha principal, que está esperando a
    # resposta desse mesmo servidor: os dois ficavam parados até estourar o tempo (falha intermitente).
    import gc
    gc.collect()
