"""Parte da camada de dados: configuracao.

ARQUIVO COMPARTILHADO entre o PC e o celular (idêntico nos dois)."""

from regras import (
    ABAS, reconstruir,
)


class ConfiguracaoMixin:
    def recalcular_custos(self):
        """Recompensas cadastradas por preço em R$ acompanham a taxa do ponto."""
        reconstruir(self.d)

    def salvar_config(self, pontos, inicio_semana, sequencia=None, taxa=None):
        cfg = self.d["config"]
        cfg["pontos"] = pontos
        cfg["inicio_semana"] = inicio_semana
        self._tocar_config("pontos", "inicio_semana")
        if sequencia is not None:
            cfg["sequencia"] = sequencia
            self._tocar_config("sequencia")
        if taxa:
            cfg["taxa_ponto"] = float(taxa)
            self._tocar_config("taxa_ponto")
        reconstruir(self.d)
        self.salvar()

    def definir_tema(self, **campos):
        self.d["config"]["tema"].update(campos)
        self.salvar()

    def definir_banner(self, origem):
        rel = self.importar_imagem(origem, max_lado=1920)
        self._apagar_imagem(self.d["config"]["tema"].get("banner"))
        self.definir_tema(banner=rel)

    def remover_banner(self):
        self._apagar_imagem(self.d["config"]["tema"].get("banner"))
        self.definir_tema(banner=None)

    def mover_aba(self, nome, delta):
        ordem = self.d["config"]["ordem_abas"]
        i = ordem.index(nome)
        j = i + delta
        if 0 <= j < len(ordem):
            ordem[i], ordem[j] = ordem[j], ordem[i]
            self.salvar()

    def alternar_aba_oculta(self, nome):
        """Oculta/reexibe uma aba. 'Configurações' não pode ser ocultada."""
        if nome not in ABAS or nome == "Configurações":
            return
        ocultas = self.d["config"]["abas_ocultas"]
        if nome in ocultas:
            ocultas.remove(nome)
        else:
            ocultas.append(nome)
        self.salvar()
