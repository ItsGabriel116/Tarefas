"""Ícone na bandeja do Windows e início automático (só no PC).

Com a opção ligada, fechar a janela só a esconde: o programa continua rodando e o celular consegue sincronizar
sempre que o PC estiver ligado. Se a biblioteca pystray não existir, a opção simplesmente não aparece."""
import logging
import sys

try:
    import pystray
except Exception:  # sem a biblioteca ou sem ambiente gráfico
    pystray = None

CHAVE_RUN = r"Software\Microsoft\Windows\CurrentVersion\Run"
NOME_RUN = "ListaDeTarefas"


def disponivel():
    return pystray is not None


def resumo(titulo, pontos, faltam, aguardando):
    """'Lista de tarefas: 120 pontos · faltam 2 recorrentes · 1 aguardando resgate' (o texto do ícone)."""
    partes = [f"{titulo}: {pontos} ponto{'s' if pontos != 1 else ''}"]
    if faltam:
        partes.append(f"falta{'m' if faltam != 1 else ''} {faltam} recorrente{'s' if faltam != 1 else ''} hoje")
    if aguardando:
        partes.append(f"{aguardando} aguardando resgate")
    return " · ".join(partes)


class Bandeja:
    def __init__(self, titulo, imagem, ao_abrir, ao_sair, ao_nova_tarefa=None, ao_sincronizar=None):
        itens = [pystray.MenuItem("Abrir", lambda *_: ao_abrir(), default=True)]
        if ao_nova_tarefa:
            itens.append(pystray.MenuItem("Nova tarefa", lambda *_: ao_nova_tarefa()))
        if ao_sincronizar:
            itens.append(pystray.MenuItem("Chamar o celular para sincronizar", lambda *_: ao_sincronizar()))
        itens += [pystray.Menu.SEPARATOR, pystray.MenuItem("Sair", lambda *_: ao_sair())]
        self.icone = pystray.Icon("lista-de-tarefas", imagem, titulo, pystray.Menu(*itens))
        self.ativa = False
        self._titulo = titulo

    def definir_titulo(self, texto):
        """Texto que aparece ao parar o mouse sobre o ícone (o Windows corta em 127 caracteres)."""
        texto = str(texto)[:127]
        if texto == self._titulo:
            return
        self._titulo = texto
        try:
            self.icone.title = texto
        except Exception:
            logging.debug("Não consegui mudar o texto do ícone da bandeja", exc_info=True)

    def notificar(self, titulo, texto):
        """Notificação do Windows saindo do ícone da bandeja. True se foi enviada."""
        if not self.ativa:
            return False
        try:
            self.icone.notify(texto, titulo)
            return True
        except Exception:
            logging.warning("Não consegui mostrar a notificação do Windows", exc_info=True)
            return False

    def iniciar(self):
        self.icone.run_detached()
        self.ativa = True

    def parar(self):
        self.ativa = False
        try:
            self.icone.stop()
        except Exception:
            logging.exception("Falha ao encerrar o ícone da bandeja")


def inicio_automatico_possivel():
    """Só no .exe do Windows (o caminho a registrar é o do próprio programa)."""
    return sys.platform == "win32" and getattr(sys, "frozen", False)


def inicio_automatico_ativo():
    if not inicio_automatico_possivel():
        return False
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, CHAVE_RUN) as chave:
            winreg.QueryValueEx(chave, NOME_RUN)
        return True
    except OSError:
        return False


def definir_inicio_automatico(ativar):
    """Liga/desliga o início com o Windows (já escondido na bandeja). Retorna True se deu certo."""
    if not inicio_automatico_possivel():
        return False
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, CHAVE_RUN, 0, winreg.KEY_SET_VALUE) as chave:
            if ativar:
                winreg.SetValueEx(chave, NOME_RUN, 0, winreg.REG_SZ, f'"{sys.executable}" --minimizado')
            else:
                try:
                    winreg.DeleteValue(chave, NOME_RUN)
                except FileNotFoundError:
                    pass
        return True
    except OSError:
        return False
