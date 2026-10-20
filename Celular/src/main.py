"""Lista de tarefas para celular (Android) - ponto de entrada."""
import flet as ft

from tela import Tela, caminho_dados


def main(page: ft.Page):
    page.title = "Lista de tarefas"
    page.padding = 0
    Tela(page, caminho_dados())


if __name__ == "__main__":
    ft.run(main)
