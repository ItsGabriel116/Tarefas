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

from dados import ABAS, CONFIG_SINC, PADRAO, VERSAO_DADOS, instante, reconstruir

CAMPOS = {
    "tarefas": ("nome", "tipo", "dificuldade", "dias", "intervalo", "limite", "criada_em"),
    "recompensas": ("nome", "custo", "imagem", "imagem_original", "recorte", "preco_reais", "repetivel", "posicao", "criada_em"),
}
CONFIG_LOCAL = ("tema", "ordem_abas", "abas_ocultas", "ordenacao_recompensas", "visao_recompensas")


def copiar_dados(d):
    """Copia dados sem duplicar os dicionários imutáveis de eventos e histórico.

    Os eventos e o histórico antigo não são alterados depois de criados; copiar suas listas
    evita duplicar milhares de dicionários em cada sincronização. Os demais campos são copiados
    em profundidade porque podem ser recalculados ou alterados durante a mesclagem.
    """
    r = {chave: copy.deepcopy(valor) for chave, valor in d.items() if chave not in ("eventos", "historico")}
    r["eventos"] = list(d.get("eventos") or [])
    r["historico"] = list(d.get("historico") or [])
    return r


def _carimbo(item):
    return (instante(item.get("modificado_em", "")), item.get("modificado_por", ""))


def _conferir(d):
    if d.get("versao_dados") != VERSAO_DADOS:
        raise ValueError("Esses dados não estão no formato de sincronização (abra o programa novo uma vez).")


def mesclar(local, remoto, retornar_alteracao=False):
    """Junta dois conjuntos de dados e devolve o resultado (sem alterar os originais)."""
    _conferir(local)
    _conferir(remoto)
    r = copiar_dados(local)
    outro = copiar_dados(remoto)

    ids = {e["id"] for e in r["eventos"]}
    r["eventos"] += [e for e in outro["eventos"] if e["id"] not in ids]

    for lista in ("tarefas", "recompensas"):
        for id_, ts in outro["removidos"][lista].items():
            r["removidos"][lista][id_] = max(ts, r["removidos"][lista].get(id_, ""), key=instante)

        por_id = {x["id"]: x for x in r[lista]}
        for x in outro[lista]:
            meu = por_id.get(x["id"])
            if meu is None:
                x.setdefault("arquivada", False)
                x.pop("resgate_pendente", None)  # "aguardando resgate" é do aparelho onde a tarefa foi marcada
                x.pop("resgate_pendente_em", None)
                r[lista].append(x)
                por_id[x["id"]] = x
            elif _carimbo(x) > _carimbo(meu):
                imagem_antes = meu.get("imagem")
                for campo in CAMPOS[lista]:
                    if campo in x:
                        meu[campo] = x[campo]
                if lista == "recompensas" and meu.get("imagem") != imagem_antes:
                    # a foto mudou no outro aparelho: o original e o recorte antigos não valem mais
                    meu["imagem_original"], meu["recorte"] = x.get("imagem_original"), x.get("recorte")
                meu["modificado_em"], meu["modificado_por"] = x["modificado_em"], x["modificado_por"]

        tombas = r["removidos"][lista]
        mantidos = []
        for x in r[lista]:
            ts = tombas.get(x["id"])
            if ts is not None and instante(ts) >= instante(x["modificado_em"]):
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
        t.pop("resgate_pendente", None)
        t.pop("resgate_pendente_em", None)
    reconstruir(d)
    return d
