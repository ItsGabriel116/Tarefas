"""Pareamento e assinatura da sincronização por Wi-Fi.

ARQUIVO COMPARTILHADO entre o PC e o celular (idêntico nos dois).

Antes, o código de 6 dígitos ia em texto puro em cada pedido: quem escutasse a rede o lia. Agora:
  * PAREAMENTO (uma vez): os dois lados trocam números públicos (Diffie-Hellman, grupo 14 da RFC 3526) e chegam a
    uma chave longa que nunca trafega. Cada lado prova que conhece o código com um HMAC feito com essa chave; o
    código em si não é enviado.
  * PEDIDOS: cada pedido leva um HMAC-SHA256 (chave, momento, caminho, corpo). O PC só aceita momentos crescentes
    de cada aparelho (um pedido copiado da rede não vale de novo) e assina a resposta, que o celular confere.

  * CONTEÚDO CIFRADO: o corpo de cada pedido e de cada resposta vai embaralhado com um fluxo de bytes derivado da
    chave (SHAKE-256, da biblioteca padrão) e de um número aleatório novo a cada mensagem; a assinatura cobre o
    texto já cifrado. Quem escuta a rede não lê mais as tarefas nem os pontos.

Limites (só com a biblioteca padrão, sem TLS): é uma montagem própria com peças padrão (Diffie-Hellman, HMAC,
SHAKE), não um protocolo auditado como o TLS; e alguém que consiga se pôr ENTRE os dois aparelhos durante o
pareamento ainda pode tentar descobrir o código. Protege contra quem escuta e contra pedidos forjados ou
repetidos. Quem escuta ainda vê que houve sincronização, quando e o tamanho aproximado."""
import hashlib
import hmac
import secrets

_P = int(
    "FFFFFFFFFFFFFFFFC90FDAA22168C234C4C6628B80DC1CD129024E088A67CC74"
    "020BBEA63B139B22514A08798E3404DDEF9519B3CD3A431B302B0A6DF25F1437"
    "4FE1356D6D51C245E485B576625E7EC6F44C42E9A637ED6B0BFF5CB6F406B7ED"
    "EE386BFB5A899FA5AE9F24117C4B1FE649286651ECE45B3DC2007CB8A163BF05"
    "98DA48361C55D39A69163FA8FD24CF5F83655D23DCA3AD961C62F356208552BB"
    "9ED529077096966D670C354E4ABC9804F1746C08CA18217C32905E462E36CE3B"
    "E39E772C180E86039B2783A2EC07A28FB5C55DF06F4C52C9DE2BCBF695581718"
    "3995497CEA956AE515D2261898FA051015728E5A8AACAA68FFFFFFFFFFFFFFFF",
    16,
)
_G = 2


def novo_par():
    """(privado, publico em hexadecimal) para o pareamento."""
    privado = secrets.randbits(320) | (1 << 319)
    return privado, "%x" % pow(_G, privado, _P)


def chave_comum(privado, publico_do_outro):
    """Chave (hexadecimal, 64 caracteres) que os dois lados calculam. ValueError se o número recebido for inválido."""
    try:
        outro = int(str(publico_do_outro), 16)
    except ValueError:
        raise ValueError("número público inválido") from None
    if not 2 <= outro <= _P - 2:
        raise ValueError("número público inválido")
    segredo = pow(outro, privado, _P)
    return hashlib.sha256(b"lista-de-tarefas/pareamento/1|" + ("%x" % segredo).encode()).hexdigest()


def _hmac(chave, texto):
    return hmac.new(bytes.fromhex(chave), texto, hashlib.sha256).hexdigest()


def prova(chave, papel, codigo):
    """Prova de que este lado ("celular" ou "pc") conhece o código de pareamento, sem enviá-lo."""
    return _hmac(chave, f"prova|{papel}|{str(codigo).strip()}".encode("utf-8"))


def assinar(chave, momento, caminho, corpo):
    """Assinatura de um pedido (ou de uma resposta: use caminho "resposta:/sync"). `corpo` são os bytes enviados."""
    resumo = hashlib.sha256(corpo or b"").hexdigest()
    return _hmac(chave, f"{momento}|{caminho}|{resumo}".encode("utf-8"))


_TAM_SORTEIO = 16


def _fluxo(chave, sentido, momento, caminho, sorteio, tamanho):
    """Bytes pseudoaleatórios que só quem tem a chave consegue refazer; diferentes a cada mensagem (sorteio)."""
    semente = b"lista-de-tarefas/cifra/1|" + bytes.fromhex(chave) + f"|{sentido}|{momento}|{caminho}|".encode("utf-8")
    return hashlib.shake_256(semente + sorteio).digest(tamanho)


def _misturar(a, b):
    return (int.from_bytes(a, "big") ^ int.from_bytes(b, "big")).to_bytes(len(a), "big")


def cifrar(chave, sentido, momento, caminho, corpo):
    """Corpo cifrado: 16 bytes sorteados + o conteúdo embaralhado. `sentido` é "pedido" ou "resposta".
    Assine o resultado (assinar): é a assinatura que garante que ninguém o alterou."""
    sorteio = secrets.token_bytes(_TAM_SORTEIO)
    return sorteio + _misturar(corpo, _fluxo(chave, sentido, momento, caminho, sorteio, len(corpo)))


def decifrar(chave, sentido, momento, caminho, cifrado):
    """O inverso de cifrar (confira a assinatura ANTES). ValueError se vier curto demais."""
    if len(cifrado) < _TAM_SORTEIO:
        raise ValueError("corpo cifrado inválido")
    sorteio, resto = cifrado[:_TAM_SORTEIO], cifrado[_TAM_SORTEIO:]
    return _misturar(resto, _fluxo(chave, sentido, momento, caminho, sorteio, len(resto)))


def confere(esperada, recebida):
    return hmac.compare_digest(str(esperada).encode("utf-8"), str(recebida or "").encode("utf-8"))


def marca_do_codigo(codigo):
    """Identifica com qual código uma chave foi criada (trocou o código = pareia de novo), sem guardar o código."""
    return hashlib.sha256(b"marca|" + str(codigo).strip().encode("utf-8")).hexdigest()[:16]
