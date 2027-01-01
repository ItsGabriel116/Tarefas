"""Avisos e perguntas ao usuário, num lugar só.

As telas chamam aviso/info/confirmar em vez do messagebox do Tk. Assim todo aviso fica no log.txt e os testes
automáticos podem silenciá-los (silenciar()): uma janela de aviso esperando clique travava a suíte inteira."""
import logging
from tkinter import messagebox

_teste = None  # None = uso normal; em teste: {"registrados": [...], "confirmar": resposta das perguntas}


def silenciar(confirmar=True):
    """Modo de teste: nada abre janela. Devolve a lista onde os avisos são anotados como (tipo, mensagem);
    as perguntas respondem `confirmar`."""
    global _teste
    _teste = {"registrados": [], "confirmar": confirmar}
    return _teste["registrados"]


def restaurar():
    global _teste
    _teste = None


def _anotar(tipo, mensagem):
    logging.info("Aviso ao usuário (%s): %s", tipo, str(mensagem).replace("\n", " "))
    if _teste is not None:
        _teste["registrados"].append((tipo, mensagem))
        return True
    return False


def aviso(titulo, mensagem, **opcoes):
    if not _anotar("aviso", mensagem):
        messagebox.showwarning(titulo, mensagem, **opcoes)


def info(titulo, mensagem, **opcoes):
    if not _anotar("info", mensagem):
        messagebox.showinfo(titulo, mensagem, **opcoes)


def confirmar(titulo, mensagem, **opcoes):
    if _anotar("pergunta", mensagem):
        return _teste["confirmar"]
    return bool(messagebox.askyesno(titulo, mensagem, **opcoes))
