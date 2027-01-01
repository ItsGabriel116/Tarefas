"""Sons curtos ao marcar uma tarefa e ao resgatar (opcional, em Mais > Configurações; desligado de início).

Os sons são os mesmos do PC: ondas simples geradas aqui e gravadas uma vez na pasta de dados (sem arquivos de áudio
de terceiros nem extensões do Flet). No APK tocam pelo MediaPlayer do Android (pyjnius), como som do sistema: com o
celular no silencioso, ficam quietos. Fora do APK (PC, testes) não há pyjnius: fica tudo parado, sem erro.
"""
import logging
import math
import os
import struct
import wave

TAXA = 22050
SONS = {
    # nome: lista de (frequência em Hz, duração em s) — iguais aos do PC (PC/pontos/som.py)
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
            quadros += struct.pack("<h", int(volume * envelope * math.sin(2 * math.pi * freq * i / TAXA) * 32767))
    tmp = caminho + ".tmp"
    with open(tmp, "wb") as arquivo:
        with wave.open(arquivo, "wb") as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(TAXA)
            w.writeframes(bytes(quadros))
    os.replace(tmp, caminho)


class Som:
    def __init__(self, pasta):
        self.pasta = pasta
        self.ligado = False
        self.disponivel = bool(os.getenv("MAIN_ACTIVITY_HOST_CLASS_NAME"))
        self._tocadores = {}

    def arquivo(self, nome):
        caminho = os.path.join(self.pasta, f"som_{nome}.wav")
        if not os.path.exists(caminho):
            gerar(caminho, SONS[nome])
        return caminho

    def _tocador(self, nome):
        tocador = self._tocadores.get(nome)
        if tocador is None:
            from jnius import autoclass
            MediaPlayer = autoclass("android.media.MediaPlayer")
            Atributos = autoclass("android.media.AudioAttributes")
            Construtor = autoclass("android.media.AudioAttributes$Builder")
            atributos = (Construtor().setUsage(Atributos.USAGE_ASSISTANCE_SONIFICATION)
                         .setContentType(Atributos.CONTENT_TYPE_SONIFICATION).build())
            tocador = MediaPlayer()
            tocador.setAudioAttributes(atributos)
            tocador.setDataSource(self.arquivo(nome))
            tocador.prepare()
            self._tocadores[nome] = tocador
        return tocador

    def tocar(self, nome):
        """Toca o som (se ligado e no APK). Nunca levanta erro: som é enfeite."""
        if not self.ligado or not self.disponivel or nome not in SONS:
            return False
        try:
            tocador = self._tocador(nome)
            if tocador.isPlaying():
                tocador.pause()
            tocador.seekTo(0)
            tocador.start()
            return True
        except Exception:
            logging.warning("Não consegui tocar o som %s", nome, exc_info=True)
            self._tocadores.pop(nome, None)
            return False
