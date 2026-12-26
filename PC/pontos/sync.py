"""Regras para juntar os dados de dois aparelhos (PC e celular) sem perder nem duplicar pontos.

A sincronização por Wi-Fi (wifi_cliente.py) e o pacote .zip (pacote.py) levam o conteúdo do dados.json de um
lado para o outro e chamam `mesclar`; este módulo só sabe MESCLAR dois conjuntos de dados.

Regras:
  * eventos (concluir, desfazer, resgatar, bônus): união pelo id; o saldo é recalculado somando tudo;
  * a mesma coisa feita nos dois aparelhos (ex.: a mesma recorrente no mesmo dia) conta uma vez só;
  * tarefas e recompensas: vence a alteração mais recente de cada item;
  * itens removidos ficam registrados e não voltam, a não ser que alterados depois da remoção;
  * configurações de pontos, semana, bônus, taxa e meta: vence a alteração mais recente de cada uma;
  * tema, abas e modo de exibição são de cada aparelho e não sincronizam.
"""
import copy
import uuid

from dados import ABAS, CONFIG_LOCAL, CONFIG_SINC, PADRAO, VERSAO_DADOS, herdar_incremental, instante, reconstruir


CAMPOS = {
    "tarefas": ("nome", "tipo", "dificuldade", "dias", "intervalo", "limite", "criada_em", "subtarefas", "posicao",
                "lembrete", "evitar", "notas", "fixada", "pausada_ate", "quantidade",
                "gatilho"),
    "recompensas": ("nome", "custo", "imagem", "imagem_original", "recorte", "preco_reais", "repetivel", "posicao",
                    "criada_em", "limite"),
    "modelos": ("nome", "tarefas", "criada_em"),
    "treinos": ("nome", "dias", "exercicios"),
}
LISTAS = tuple(CAMPOS)  # listas sincronizadas; "modelos" pode faltar em dados de aparelhos com versão antiga


def copiar_dados(d):
    """Cópia independente de um conjunto de dados, feita para mesclar sem tocar no original.

    Os eventos (e o histórico antigo) nunca são alterados depois de criados; por isso só as LISTAS são
    copiadas, não cada evento. O resto (tarefas, recompensas, configurações) é copiado em profundidade.
    Com um histórico de anos, isso evita copiar dezenas de milhares de dicionários a cada sincronização.
    """
    r = {chave: copy.deepcopy(valor) for chave, valor in d.items()
         if chave not in ("eventos", "historico", "estatisticas")}
    est = d.get("estatisticas")
    if isinstance(est, dict):  # um dicionário simples por dia de uso: copiar direto é ~10x mais rápido que deepcopy
        r["estatisticas"] = {k: ({dia: dict(v) for dia, v in valor.items()} if k == "dias" and isinstance(valor, dict)
                                 else copy.deepcopy(valor)) for k, valor in est.items()}
    r["eventos"] = list(d.get("eventos") or [])
    r["historico"] = list(d.get("historico") or [])
    return r


def copiar_para_mesclar(d):
    """copiar_dados + a conta incremental de `d` passa para a cópia: a mesclagem (em outra thread) só soma os
    eventos que chegarem, em vez de reler o histórico inteiro."""
    r = copiar_dados(d)
    herdar_incremental(r, d)
    return r


def _carimbo(item):
    return (instante(item.get("modificado_em", "")), item.get("modificado_por", ""))


def _conferir(d):
    if d.get("versao_dados") != VERSAO_DADOS:
        raise ValueError("Esses dados não estão no formato de sincronização (abra o programa novo uma vez).")


def mesclar(local, remoto, retornar_alteracao=False):
    """Junta dois conjuntos sem alterar os originais.

    Com retornar_alteracao=True, devolve também um booleano indicando se o resultado difere do local.
    """
    _conferir(local)
    _conferir(remoto)
    # Mantém os argumentos isolados: a mesclagem reconstrói campos derivados e não deve
    # alterar nenhum dos dois conjuntos fornecidos pelo chamador.
    r = copiar_dados(local)
    outro = copiar_dados(remoto)

    ids = {e["id"] for e in r["eventos"]}
    r["eventos"] += [e for e in outro["eventos"] if e["id"] not in ids]

    for lista in LISTAS:
        r.setdefault(lista, [])
        r.setdefault("removidos", {}).setdefault(lista, {})
        for id_, ts in outro.get("removidos", {}).get(lista, {}).items():
            r["removidos"][lista][id_] = max(ts, r["removidos"][lista].get(id_, ""), key=instante)

        por_id = {x["id"]: x for x in r[lista]}
        for x in outro.get(lista, []):
            meu = por_id.get(x["id"])
            if meu is None:
                x.setdefault("arquivada", False)
                r[lista].append(x)
                por_id[x["id"]] = x
            elif _carimbo(x) > _carimbo(meu):
                imagem_antes = meu.get("imagem")
                for campo in CAMPOS[lista]:
                    if campo in x:
                        meu[campo] = x[campo]
                if lista == "tarefas":  # "aguardando resgate" acompanha a alteração mais recente (e some junto com ela)
                    meu["resgate_pendente"] = bool(x.get("resgate_pendente"))
                    if x.get("resgate_pendente_em") and meu["resgate_pendente"]:
                        meu["resgate_pendente_em"] = x["resgate_pendente_em"]
                    else:
                        meu.pop("resgate_pendente_em", None)
                if lista == "recompensas" and meu.get("imagem") != imagem_antes:
                    # a foto mudou no outro aparelho: o original e o recorte antigos não valem mais
                    meu["imagem_original"], meu["recorte"] = x.get("imagem_original"), x.get("recorte")
                meu["modificado_em"], meu["modificado_por"] = x["modificado_em"], x["modificado_por"]

        tombas = r["removidos"][lista]
        mantidos = []
        for x in r[lista]:
            ts = tombas.get(x["id"])
            if ts is not None and instante(ts) >= instante(x["modificado_em"]):
                if lista in ("tarefas", "recompensas") and any(y["id"] == x["id"] for y in local.get(lista, [])):
                    # removido no outro aparelho: aqui também vai para a lixeira (dá para recuperar)
                    r.setdefault("lixeira", []).append({"lista": lista, "item": x, "removida_em": ts})
                continue  # removido depois da última alteração
            if ts is not None:
                del tombas[x["id"]]  # alterado depois de removido: volta
            mantidos.append(x)
        r[lista] = mantidos

    for chave in CONFIG_SINC:
        if instante(outro["config_mod"].get(chave, "")) > instante(r["config_mod"].get(chave, "")):
            r["config"][chave] = outro["config"][chave]
            r["config_mod"][chave] = outro["config_mod"][chave]

    # dados de antes do modelo de eventos (só existem no aparelho que fez a conversão)
    vazio = {"total_ganho": 0, "total_gasto": 0, "tarefas": 0, "resgates": 0, "dias": {}}
    if r["estatisticas_base"] == vazio:
        r["estatisticas_base"] = outro["estatisticas_base"]
    r["sequencia_base_melhor"] = max(r.get("sequencia_base_melhor", 0), outro.get("sequencia_base_melhor", 0))
    if not r["historico"]:
        r["historico"] = outro["historico"]

    herdar_incremental(r, local)  # a conta continua da do local: só os eventos que chegaram (se vieram no fim)
    reconstruir(r)
    mudou = r != local
    return (r, mudou) if retornar_alteracao else r


def sincronizar(dados, remoto):
    """Aplica a mesclagem a um objeto Dados e salva."""
    dados.d = mesclar(dados.d, remoto)
    dados.salvar()


def novo_aparelho_a_partir_de(remoto):
    """Primeira sincronização de um aparelho novo (celular): adota os dados do outro, com identidade
    própria e as preferências visuais no padrão."""
    _conferir(remoto)
    d = copy.deepcopy(remoto)
    d["dispositivo_id"] = uuid.uuid4().hex
    for chave in CONFIG_LOCAL:
        d["config"][chave] = copy.deepcopy(PADRAO["config"][chave])
    d["config"]["ordem_abas"] = list(ABAS)
    d["ultimo_reset"] = {"dia": None, "semana": None}
    for t in d["tarefas"]:
        t["arquivada"] = False
    reconstruir(d)
    return d
