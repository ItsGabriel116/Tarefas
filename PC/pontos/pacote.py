"""Pacote de dados para levar de um aparelho a outro (PC <-> celular) enquanto a sincronização pelo Wi-Fi
não existe: um .zip com o dados.json e as fotos das recompensas (também aceita um .json solto).

Juntar nunca perde pontos: usa as regras do sync.py (os registros dos dois lados se somam)."""
import base64
import binascii
import io
import json
import os
import re
import shutil
import zipfile

import sync

NOME_PADRAO = "dados-lista-de-tarefas.zip"
_IMAGEM_VALIDA = re.compile(r"imagens/[A-Za-z0-9_.-]+")


def criar_pacote(dados):
    """Bytes de um .zip com o dados.json e as imagens usadas pelas recompensas."""
    saida = io.BytesIO()
    with zipfile.ZipFile(saida, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("dados.json", json.dumps(dados.d, ensure_ascii=False, indent=2))
        for rel in sorted({r["imagem"] for r in dados.d["recompensas"] if r.get("imagem")}):
            caminho = dados.caminho_imagem(rel)
            if _IMAGEM_VALIDA.fullmatch(rel) and os.path.exists(caminho):
                z.write(caminho, rel)
    return saida.getvalue()


def ler_pacote(conteudo):
    """Devolve (dados_do_outro_aparelho, {caminho_da_imagem: bytes}). Aceita .zip ou .json."""
    if conteudo[:2] == b"PK":
        with zipfile.ZipFile(io.BytesIO(conteudo)) as z:
            remoto = json.loads(z.read("dados.json").decode("utf-8"))
            imagens = {n: z.read(n) for n in z.namelist() if _IMAGEM_VALIDA.fullmatch(n)}
        return remoto, imagens
    return json.loads(conteudo.decode("utf-8")), {}


def guardar_imagens(dados, imagens):
    """Grava as imagens que ainda não existem neste aparelho."""
    if imagens:
        os.makedirs(os.path.join(dados.pasta, "imagens"), exist_ok=True)
    for rel, conteudo in imagens.items():
        destino = dados.caminho_imagem(rel)
        if not os.path.exists(destino):
            with open(destino, "wb") as f:
                f.write(conteudo)


def juntar_em(dados, conteudo):
    """Junta o pacote com os dados deste aparelho (guarda antes uma cópia de segurança).
    Se este aparelho ainda estiver vazio, adota os dados do outro. Retorna uma frase de resumo."""
    remoto, imagens = ler_pacote(conteudo)
    if remoto.get("versao_dados") != 2:
        raise ValueError("esse arquivo é de uma versão antiga (abra o programa do PC novo uma vez e exporte de novo)")
    esperar = getattr(dados, "esperar_disco", None)  # PC: gravação em segundo plano; a cópia é do arquivo completo
    if esperar is not None:
        esperar()
    if dados.caminho and os.path.exists(dados.caminho):
        try:
            shutil.copyfile(dados.caminho, os.path.join(dados.pasta, "dados.antes-de-juntar.json"))
        except OSError:
            pass
    guardar_imagens(dados, imagens)
    antes = len(dados.d["eventos"])
    if not (dados.d["tarefas"] or dados.d["recompensas"] or dados.d["eventos"]):
        novo = sync.novo_aparelho_a_partir_de(remoto)
        novo["config"]["tema"] = dados.d["config"]["tema"]  # a aparência é de cada aparelho
        dados.d = novo
        dados.salvar()
        return "Este aparelho estava vazio: os dados do outro foram copiados."
    sync.sincronizar(dados, remoto)
    novos = len(dados.d["eventos"]) - antes
    return f"Dados juntados. {novos} registro{'s' if novos != 1 else ''} novo{'s' if novos != 1 else ''} de pontos."


# ---------- imagens pela rede (sincronização por Wi-Fi) ----------
LIMITE_IMAGEM = 5_000_000  # bytes por imagem recebida


def nome_imagem_valido(rel):
    return isinstance(rel, str) and bool(_IMAGEM_VALIDA.fullmatch(rel)) and not rel.startswith("imagens/.")


def imagens_usadas(d):
    """Fotos que as recompensas usam (as que precisam existir nos dois aparelhos)."""
    return {r["imagem"] for r in d.get("recompensas", []) if nome_imagem_valido(r.get("imagem"))}


def imagens_presentes(dados, rels):
    """Dentre 'rels', as que existem de fato neste aparelho."""
    return sorted(r for r in rels if nome_imagem_valido(r) and os.path.isfile(dados.caminho_imagem(r)))


def imagens_ausentes(dados, rels):
    return sorted(r for r in rels if nome_imagem_valido(r) and not os.path.isfile(dados.caminho_imagem(r)))


def codificar_imagens(dados, rels):
    """{caminho: conteúdo em base64} das imagens pedidas que existem aqui."""
    saida = {}
    for rel in imagens_presentes(dados, rels):
        try:
            with open(dados.caminho_imagem(rel), "rb") as f:
                saida[rel] = base64.b64encode(f.read()).decode("ascii")
        except OSError:
            pass
    return saida


def salvar_imagens_b64(dados, imagens):
    """Grava imagens recebidas pela rede (só nomes válidos; nunca sobrescreve). Retorna quantas foram gravadas."""
    novas = {}
    for rel, b64 in (imagens or {}).items():
        if not nome_imagem_valido(rel) or os.path.exists(dados.caminho_imagem(rel)):
            continue
        try:
            conteudo = base64.b64decode(b64, validate=True)
        except (binascii.Error, ValueError, TypeError):
            continue
        if 0 < len(conteudo) <= LIMITE_IMAGEM:
            novas[rel] = conteudo
    guardar_imagens(dados, novas)
    return len(novas)
