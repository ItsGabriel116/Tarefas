"""Prints automáticos das telas do celular (rodam em cada pull request, no GitHub Actions).

Abre o app no modo web do Flet, com dados de exemplo, e fotografa cada tela num navegador sem janela (Chromium do
Playwright), no tamanho de um Galaxy S24 Ultra. Cada print é uma sessão separada do app, com a pasta de dados dela:
o endereço diz qual tela abrir (ex.: /cyberpunk/tarefas). Os prints vão para a pasta indicada (padrão: prints/saida).

    pip install "flet==1.0.4" "flet-web==1.0.4" "fastapi>=0.115.12,<0.141" playwright && python -m playwright install --with-deps chromium
    python prints/tirar_prints.py [pasta]
"""
import asyncio
import os
import socket
import sys
import tempfile
import threading
import time

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(AQUI), "src"))

import flet as ft  # noqa: E402

LARGURA, ALTURA, ESCALA = 412, 915, 2  # S24 Ultra em pontos (a tela tem 1440 x 3120 px)
# (nome do arquivo, tema, aba, sub-tela)
TELAS = [
    ("01-tarefas", "padrao", 0, None),
    ("02-recompensas", "padrao", 1, None),
    ("03-estatisticas", "padrao", 2, None),
    ("04-mais", "padrao", 3, None),
    ("05-configuracoes", "padrao", 3, "config"),
    ("06-nova-tarefa", "padrao", 0, "nova_tarefa"),
    ("07-cyberpunk-tarefas", "cyberpunk", 0, None),
    ("08-cyberpunk-recompensas", "cyberpunk", 1, None),
    ("09-cyberpunk-estatisticas", "cyberpunk", 2, None),
    ("10-claro-tarefas", "claro", 0, None),
    ("11-icone-do-app", "padrao", 3, "config_icone"),
    ("12-constancia", "padrao", 2, "constancia"),
    ("13-outras-e-habito", "padrao", 0, "outras"),
]


class _IconeFalso:
    """No navegador não há Android: finge a troca de ícone para a seção aparecer como no celular."""
    disponivel = True

    @staticmethod
    def atual():
        return "padrao"

    @staticmethod
    def aplicar(nome):
        return False


def _tem(controle, chave):
    if getattr(controle, "key", None) == chave:
        return True
    filhos = list(getattr(controle, "controls", None) or []) + [getattr(controle, "content", None)]
    return any(_tem(c, chave) for c in filhos if c is not None)


def _rolar_ate(controle, chave):
    """Acha a lista rolável que contém o controle de `chave` (devolve a lista ou None)."""
    filhos = list(getattr(controle, "controls", None) or [])
    rolavel = isinstance(controle, ft.ListView) or getattr(controle, "scroll", None)
    if rolavel and _tem(controle, chave):
        return controle
    for c in filhos + [getattr(controle, "content", None)]:
        if c is not None:
            achou = _rolar_ate(c, chave)
            if achou is not None:
                return achou
    return None
BASE = tempfile.mkdtemp(prefix="prints-lt-")


def semear(dados, tema):
    """Dados de exemplo: recorrentes (uma com subtarefas, uma feita), semanal, outras e recompensas."""
    d = dados
    d.adicionar_tarefa("Arrumar a cama", "diaria", "facil")
    d.adicionar_tarefa("Estudar inglês 30 min", "diaria", "media")
    d.adicionar_tarefa("Treino", "diaria", "dificil", subtarefas=["Aquecer", "Musculação", "Alongar"])
    d.adicionar_tarefa("Beber 2 L de água", "diaria", "facil")
    d.adicionar_tarefa("Faxina do quarto", "semanal", "media")
    d.adicionar_tarefa("Ler um capítulo", "diaria", "facil", limite={"vezes": 3, "por": "semana"})
    d.adicionar_tarefa("Marcar dentista", "outra", "media", lembrete="10:00")
    d.adicionar_tarefa("Comer besteira", "outra", "media", evitar=True)
    por_nome = {t["nome"]: t for t in d.d["tarefas"]}
    d.alternar_tarefa(por_nome["Arrumar a cama"]["id"])
    treino = por_nome["Treino"]
    d.alternar_subtarefa(treino["id"], treino["subtarefas"][0]["id"])
    d.alternar_tarefa(por_nome["Beber 2 L de água"]["id"])
    d.resgatar_todas()
    d.alternar_tarefa(por_nome["Marcar dentista"]["id"])  # fica aguardando resgate
    d.adicionar_recompensa("Pizza no sábado", 120.0)
    d.adicionar_recompensa("Jogo novo", 900.0)
    d.adicionar_recompensa("Cinema", 60.0, repetivel=True, limite={"vezes": 1, "por": "semana"})
    if tema == "cyberpunk":
        d.definir_tema(estilo="cyberpunk")
    elif tema == "claro":
        d.definir_tema(modo="light")


def main(page: ft.Page):
    import preferencias
    from tela import Tela

    partes = [p for p in (page.route or "/").split("/") if p]
    nome = partes[0] if partes else TELAS[0][0]
    _, tema, aba, sub = next((t for t in TELAS if t[0] == nome), TELAS[0])
    pasta = os.path.join(BASE, nome)
    os.makedirs(pasta, exist_ok=True)
    caminho = os.path.join(pasta, "dados.json")
    novo = not os.path.exists(caminho)
    page.title, page.padding = "Tarefas", 0
    if novo:  # sem o lembrete da noite por cima da tela
        preferencias.salvar(os.path.join(pasta, preferencias.ARQUIVO), {"lembrete_resgate": False})
    tela = Tela(page, caminho)
    if novo:
        semear(tela.dados, tema)
        tela.aplicar_tema()
    tela.aba = aba
    tela.nav.selected_index = aba
    if sub == "constancia":
        tela.modo_grafico, sub = "Constância", None
    elif sub == "outras":
        tela.tipo, sub = "outra", None
        tela.dados.alternar_tarefa(next(t for t in tela.dados.d["tarefas"] if t.get("evitar"))["id"])
    if sub == "config_icone":
        tela.icone = _IconeFalso()
        tela.sub = "config"
        tela.render()
        lista = next((r for r in (_rolar_ate(c, "icone_auto") for c in page.controls) if r is not None), None)
        if lista is not None:
            async def rolar():
                await asyncio.sleep(2)  # a tela precisa estar montada no navegador
                await lista.scroll_to(offset=-1)  # até o fim, onde fica o ícone
            page.run_task(rolar)
    elif sub == "nova_tarefa":
        tela.sub = None
        tela.render()
        tela.dialogo_tarefa()
    else:
        tela.sub = sub
        tela.render()
    page.update()


def porta_livre():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


async def fotografar(porta, saida):
    from playwright.async_api import async_playwright

    os.makedirs(saida, exist_ok=True)
    async with async_playwright() as p:
        # o Flutter web desenha com WebGL: sem placa de vídeo, o SwiftShader faz o papel dela
        nav = await p.chromium.launch(args=["--use-angle=swiftshader", "--enable-unsafe-swiftshader", "--ignore-gpu-blocklist"])
        for nome, *_ in TELAS:
            ctx = await nav.new_context(viewport={"width": LARGURA, "height": ALTURA}, device_scale_factor=ESCALA,
                                        is_mobile=True, has_touch=True, locale="pt-BR")
            pagina = await ctx.new_page()
            await pagina.goto(f"http://127.0.0.1:{porta}/{nome}", wait_until="networkidle", timeout=120_000)
            await pagina.wait_for_timeout(6000)  # o Flutter monta a tela depois de carregar
            arquivo = os.path.join(saida, f"{nome}.png")
            await pagina.screenshot(path=arquivo)
            print(f"{arquivo}: {os.path.getsize(arquivo) // 1024} KB", flush=True)
            await ctx.close()
        await nav.close()


def rodar():
    saida = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else os.path.join(AQUI, "saida"))
    porta = porta_livre()

    def fotos():
        codigo = 1
        try:
            for _ in range(240):  # espera o servidor subir
                try:
                    socket.create_connection(("127.0.0.1", porta), timeout=1).close()
                    break
                except OSError:
                    time.sleep(0.5)
            time.sleep(2)
            asyncio.run(fotografar(porta, saida))
            codigo = 0
        except Exception:
            import traceback
            traceback.print_exc()
        finally:
            os._exit(codigo)  # o servidor do Flet não tem como ser parado de fora

    threading.Thread(target=fotos, daemon=True).start()
    ft.run(main, view=None, port=porta, route_url_strategy="path", no_cdn=True,
           assets_dir=os.path.join(os.path.dirname(AQUI), "src", "assets"))


if __name__ == "__main__":
    rodar()
