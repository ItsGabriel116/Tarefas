"""Atalhos do ícone (segurar o ícone do app) e widget da tela inicial: o lado do app.

Atalhos: cada um abre o app com o endereço listatarefas://atalho/<ação> (android/aplicar_extras.py os declara); o
Flet entrega o endereço como rota da página (page.route = "/nova", por exemplo). `acao_da_rota` traduz a rota.
Com o app fechado, a rota já vem na abertura; com o app aberto, chega como mudança de rota. Se a versão do Flet
não entregar a rota na abertura, `acao_da_abertura` lê o endereço direto da Intent do Android (pyjnius).

Widget: `Widget.publicar(dados)` grava os textos nas preferências que o widget lê (lista.widget.WidgetTarefas) e
pede o redesenho. Fora do APK (PC, testes) não há pyjnius: fica tudo parado, sem erro.
"""
import logging
import os
from datetime import date

ESQUEMA, HOST = "listatarefas", "atalho"  # iguais aos do pyproject.toml e de android/aplicar_extras.py
ACOES = ("nova", "resgatar", "sincronizar")  # os do ícone (android/aplicar_extras.py)
CONECTAR = "conectar"  # o QR code do PC: listatarefas://atalho/conectar?codigo=...&ip=...
PREFS_WIDGET = "widget_tarefas"
CLASSE_WIDGET = "lista.widget.WidgetTarefas"


def numero(valor):
    """120.0 -> '120'; 12.5 -> '12.5' (custos podem vir com casas decimais)."""
    return str(int(valor)) if float(valor).is_integer() else f"{valor:.1f}"


def acao_da_rota(rota):
    """'/nova', 'listatarefas://atalho/nova', '/atalho/nova?x' -> 'nova'; qualquer outra coisa -> None."""
    texto = str(rota or "").split("?", 1)[0].split("#", 1)[0]
    if "://" in texto:
        texto = texto.split("://", 1)[1]
    partes = [p for p in texto.split("/") if p]
    return partes[-1] if partes and (partes[-1] in ACOES or partes[-1] == CONECTAR) else None


def conexao_da_rota(rota):
    """O código de pareamento e o IP que vieram no QR code do PC: {'token', 'ip'} ou None (sem código válido)."""
    from urllib.parse import parse_qs
    texto = str(rota or "")
    if acao_da_rota(texto) != CONECTAR or "?" not in texto:
        return None
    consulta = parse_qs(texto.split("?", 1)[1].split("#", 1)[0])
    codigo = "".join((consulta.get("codigo") or [""])[0].split())
    ip = (consulta.get("ip") or [""])[0].strip()
    if not codigo.isalnum() or len(codigo) > 64:
        return None
    partes = ip.split(".")
    if ip and not (len(partes) == 4 and all(p.isdigit() and int(p) < 256 for p in partes)):
        ip = ""  # IP estranho: o app procura o PC sozinho
    return {"token": codigo, "ip": ip}


def _atividade():
    classe = os.getenv("MAIN_ACTIVITY_HOST_CLASS_NAME")
    if not classe:
        return None
    from jnius import autoclass
    return autoclass(classe).mActivity


def endereco_da_abertura():
    """O endereço listatarefas://... que abriu o app, lido da Intent (ou None). Limpa o endereço para não repetir."""
    try:
        atividade = _atividade()
        if atividade is None:
            return None
        intent = atividade.getIntent()
        dados = intent.getDataString() if intent is not None else None
        if not dados or not str(dados).startswith(f"{ESQUEMA}://"):
            return None
        intent.setData(None)
        return str(dados)
    except Exception:
        logging.debug("Não consegui ler a Intent de abertura", exc_info=True)
        return None


def acao_da_abertura():
    """A ação do atalho que abriu o app, lida da Intent (ou None)."""
    return acao_da_rota(endereco_da_abertura())


def textos_widget(dados, hoje=None):
    """Os textos do widget: {'dia', 'pontos', 'linha', 'meta'}."""
    hoje = hoje or date.today()
    faltam = sum(1 for t in dados._diarias_do_dia(hoje)
                 if not t.get("concluida") and not t.get("resgate_pendente") and not t.get("arquivada"))
    tem_hoje = bool(dados._diarias_do_dia(hoje))
    aguardando = dados.quantas_aguardando_resgate()
    if faltam:
        linha = f"{'Faltam' if faltam != 1 else 'Falta'} {faltam} recorrente{'s' if faltam != 1 else ''} hoje"
    elif tem_hoje:
        linha = "Recorrentes de hoje feitas ✓"
    else:
        linha = "Nenhuma recorrente hoje"
    if aguardando:
        linha += f" · {aguardando} a resgatar"
    meta = ""
    m = dados.meta()
    if m:
        falta = m["custo"] - dados.pontos
        meta = f"Meta: {m['nome']} · " + ("pronta!" if falta <= 0 else f"faltam {numero(falta)}")
    pontos = dados.pontos
    return {"dia": hoje.isoformat(), "pontos": f"{pontos} ponto{'s' if pontos != 1 else ''}", "linha": linha,
            "meta": meta}


class Widget:
    def __init__(self):
        self._ultimo = None
        self.disponivel = bool(os.getenv("MAIN_ACTIVITY_HOST_CLASS_NAME"))

    def publicar(self, dados):
        """Grava os textos (só se mudaram) e pede o redesenho do widget. True se gravou."""
        if not self.disponivel:
            return False
        try:
            textos = textos_widget(dados)
        except Exception:
            logging.debug("Não consegui montar os textos do widget", exc_info=True)
            return False
        if textos == self._ultimo:
            return False
        try:
            from jnius import autoclass
            atividade = _atividade()
            contexto = autoclass("android.content.Context")
            editor = atividade.getSharedPreferences(PREFS_WIDGET, contexto.MODE_PRIVATE).edit()
            for chave, valor in textos.items():
                editor.putString(chave, valor)
            editor.apply()
        except Exception:
            logging.warning("Widget indisponível", exc_info=True)
            self.disponivel = False
            return False
        self._ultimo = textos
        try:
            autoclass(CLASSE_WIDGET).atualizar(atividade)
        except Exception:  # sem conseguir chamar a classe: o widget se redesenha sozinho a cada 30 minutos
            logging.debug("Não consegui pedir o redesenho do widget", exc_info=True)
        return True
