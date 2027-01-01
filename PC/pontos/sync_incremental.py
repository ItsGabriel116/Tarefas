"""Sincronização incremental: peças comuns ao PC e ao celular (arquivo do NÚCLEO: idêntico nos dois projetos).

Os eventos de pontos só crescem (união pelo id). Depois de uma sincronização completa, os dois lados sabem que
têm exatamente o mesmo conjunto de eventos: essa é a "base". Na seguinte, só trafegam os eventos que não estão na
base, em vez do histórico inteiro.

Segurança contra divergência: cada lado guarda o RESUMO da base (quantidade + soma de hashes dos ids). Quem recebe
confere se o resumo bate com o seu e se todos os ids da base ainda existem nos seus dados (cópia restaurada,
dados trocados...). Se algo não bater, responde "refazer" e o outro lado manda tudo, como sempre foi feito.
"""
import hashlib

MASCARA = (1 << 64) - 1


def _peso(id_):
    return int.from_bytes(hashlib.blake2b(str(id_).encode("utf-8"), digest_size=8).digest(), "big")


def resumo(ids):
    """(quantidade, soma dos hashes em hexadecimal): não depende da ordem dos ids."""
    n = soma = 0
    for id_ in ids:
        n += 1
        soma = (soma + _peso(id_)) & MASCARA
    return n, f"{soma:016x}"


def ids_dos_eventos(dados):
    return {e["id"] for e in dados.get("eventos") or []}


def sem_conhecidos(dados, conhecidos):
    """Cópia rasa dos dados só com os eventos cujo id não está em `conhecidos` (o resto é compartilhado, sem copiar)."""
    saida = dict(dados)
    saida["eventos"] = [e for e in dados.get("eventos") or [] if e["id"] not in conhecidos]
    return saida


def nova_base(ids):
    """Base pronta para guardar: os ids e o resumo deles."""
    ids = frozenset(ids)
    n, soma = resumo(ids)
    return {"ids": ids, "n": n, "soma": soma}


def pedido_da_base(base):
    """O que o celular conta ao PC sobre a base dele (sem base: n = 0)."""
    return {"n": base["n"], "soma": base["soma"]} if base else {"n": 0, "soma": f"{0:016x}"}


def base_confere(base, pedido, ids_atuais):
    """O lado que recebe: a base guardada bate com a do pedido e ainda está toda nos dados atuais?"""
    return bool(
        base
        and isinstance(pedido, dict)
        and pedido.get("n") == base["n"]
        and pedido.get("soma") == base["soma"]
        and base["ids"] <= ids_atuais
    )
