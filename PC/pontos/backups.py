"""Cópias de segurança dos dados: listar as que existem e ler uma para restaurar (sem interface).

ARQUIVO COMPARTILHADO entre o PC e o celular (idêntico nos dois).
"""
import gzip
import json
import os
import re
from datetime import datetime

# (padrão do nome do arquivo, rótulo mostrado ao usuário). A primeira que combinar vale.
TIPOS = (
    (re.compile(r"dados\.backup-manual-.*\.json(?:\.gz)?"), "Cópia manual"),
    (re.compile(r"dados\.backup-.*\.json(?:\.gz)?"), "Cópia diária"),
    (re.compile(r"dados\.antes-da-sinc-\d{4}-\d{2}-\d{2}\.json(?:\.gz)?"), "Antes de sincronizar"),
    (re.compile(r"dados\.antes-de-restaurar-.*\.json(?:\.gz)?"), "Antes de restaurar outra cópia"),
    (re.compile(r"dados\.antes-de-juntar\.json"), "Antes de juntar um arquivo"),
    (re.compile(r"dados\.antes-da-v5\.json|dados\.antes-do-historico-separado\.json"), "Antes de atualizar o formato"),
    (re.compile(r"dados\.json\.antes-da-sinc-wifi\.json"), "Antes de sincronizar (versão antiga)"),
    (re.compile(r"dados\.json\.corrompido.*"), "Arquivo ilegível guardado"),
)


def tipo_do_arquivo(nome):
    for padrao, rotulo in TIPOS:
        if padrao.fullmatch(nome):
            return rotulo
    return None


def listar_backups(pasta):
    """Cópias encontradas na pasta dos dados, da mais nova para a mais antiga. Cada item:
    {nome, caminho, tipo, quando (datetime), tamanho (bytes)}."""
    itens = []
    try:
        nomes = os.listdir(pasta)
    except OSError:
        return itens
    for nome in nomes:
        tipo = tipo_do_arquivo(nome)
        if not tipo:
            continue
        caminho = os.path.join(pasta, nome)
        try:
            info = os.stat(caminho)
        except OSError:
            continue
        itens.append({"nome": nome, "caminho": caminho, "tipo": tipo,
                      "quando": datetime.fromtimestamp(info.st_mtime), "tamanho": info.st_size})
    itens.sort(key=lambda i: i["quando"], reverse=True)
    return itens


EXTENSAO = ".json.gz"  # as cópias novas são compactadas (~10x menores); as antigas (.json) continuam valendo


def abrir_json(caminho):
    """Lê um JSON, compactado (gzip) ou não: as cópias novas são .json.gz, as antigas e o dados.json são texto."""
    with open(caminho, "rb") as f:
        bruto = f.read()
    if bruto[:2] == b"\x1f\x8b":
        try:
            bruto = gzip.decompress(bruto)
        except (OSError, EOFError) as erro:
            raise ValueError(f"cópia compactada incompleta ({erro})") from None
    return json.loads(bruto.decode("utf-8"))


def gravar_json_compactado(f, dados):
    """Escreve `dados` em JSON compactado no arquivo binário aberto `f`."""
    texto = json.dumps(dados, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    f.write(gzip.compress(texto, compresslevel=6, mtime=0))


def ler_backup(caminho, versao_dados):
    """Lê e confere uma cópia. Devolve o dicionário de dados ou levanta ValueError com um texto para o usuário."""
    try:
        d = abrir_json(caminho)
    except (OSError, ValueError, UnicodeError):
        raise ValueError("Não consegui ler esse arquivo (está corrompido ou incompleto).") from None
    if not isinstance(d, dict) or not isinstance(d.get("tarefas"), list) or not isinstance(d.get("recompensas"), list):
        raise ValueError("Esse arquivo não parece ser uma cópia dos dados da Lista de tarefas.")
    if d.get("versao_dados") != versao_dados:
        raise ValueError("Essa cópia é de uma versão antiga do formato e não pode ser restaurada por aqui.")
    if d.get("eventos_arquivo") and not d.get("eventos"):
        raise ValueError("Essa cópia guarda só tarefas e recompensas, sem o histórico de pontos (cópia de uma versão "
                         "antiga). Restaurá-la apagaria o histórico.")
    if not isinstance(d.get("eventos"), list):
        raise ValueError("Essa cópia não tem o histórico de pontos.")
    return d


def resumo(d):
    """Texto curto do que a cópia contém."""
    ev = len(d.get("eventos") or [])
    return (f"{len(d.get('tarefas') or [])} tarefas, {len(d.get('recompensas') or [])} recompensas, "
            f"{ev} registro{'s' if ev != 1 else ''} de pontos")


def tamanho_legivel(n):
    if n < 1024:
        return f"{n} B"
    if n < 1024 * 1024:
        return f"{n / 1024:.0f} KB"
    return f"{n / (1024 * 1024):.1f} MB"
