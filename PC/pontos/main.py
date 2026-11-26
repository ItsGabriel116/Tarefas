"""Ponto de entrada do Lista de tarefas para PC."""

import sys

import wifi_sync
from fontes_app import carregar_fontes

# Registrar Roboto e ajustar o tema antes de importar a interface e construir widgets.
carregar_fontes()

from app import App


if __name__ == "__main__":
    if wifi_sync.pedir_abrir():  # já existe uma cópia aberta; solicita que ela mostre a janela
        sys.exit(0)
    app = App()
    if "--medir-reabertura" in sys.argv:  # diagnóstico do quadro preto ao reabrir a janela (ver medicao_reabertura.py)
        import medicao_reabertura
        medicao_reabertura.agendar(app)
    app.mainloop()
