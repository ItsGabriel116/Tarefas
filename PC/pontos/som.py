"""Sons curtos ao marcar uma tarefa e ao resgatar (opcional, em Configurações; desligado de início).

Os sons são gerados aqui mesmo (ondas simples, sem arquivos de áudio de terceiros) e gravados uma vez na pasta de
dados. No Windows tocam pelo winsound, sem travar o programa; nos outros sistemas, ficam em silêncio.
"""
import logging
import math
import os
import struct
import sys
import wave

TAXA = 22050
SONS = {
    # nome: lista de (frequência em Hz, duração em s)
    "marcar": [(660, 0.07), (990, 0.11)],
    "resgatar": [(784, 0.06), (1047, 0.06), (1319, 0.14)],
}


def gerar(caminho, notas, volume=0.35):
    """Grava um .wav com as notas (seno com início e fim suaves, para não estalar)."""
    quadros = bytearray()
    for freq, dur in notas:
        n = int(TAXA * dur)
        for i in range(n):
            envelope = min(1.0, i / (TAXA * 0.005), (n - i) / (TAXA * 0.02))
            amostra = volume * envelope * math.sin(2 * math.pi * freq * i / TAXA)
            quadros += struct.pack("<h", int(amostra * 32767))
    tmp = caminho + ".tmp"
    with wave.open(tmp, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(TAXA)
        w.writeframes(bytes(quadros))
    os.replace(tmp, caminho)


class Som:
    def __init__(self, pasta):
        self.pasta = pasta
        self.ligado = False
        self._arquivos = {}

    def _arquivo(self, nome):
        if nome not in self._arquivos:
            caminho = os.path.join(self.pasta, f"som_{nome}.wav")
            if not os.path.exists(caminho):
                if not os.path.isdir(self.pasta):
                    raise OSError(f"pasta inexistente: {self.pasta}")
                gerar(caminho, SONS[nome])
            self._arquivos[nome] = caminho
        return self._arquivos[nome]

    def tocar(self, nome):
        """Toca o som (se ligado). Nunca levanta erro: som é enfeite."""
        if not self.ligado or nome not in SONS:
            return False
        try:
            caminho = self._arquivo(nome)
            if sys.platform != "win32":
                return False
            import winsound
            winsound.PlaySound(caminho, winsound.SND_FILENAME | winsound.SND_ASYNC | winsound.SND_NODEFAULT)
            return True
        except Exception:
            logging.debug("Não consegui tocar o som %s", nome, exc_info=True)
            return False
