"""Troca do ícone do app na tela inicial (Configurações > "Ícone do app").

Cada ícone é um "apelido" (activity-alias) declarado no manifesto pelo build (icones/aplicar_android.py); só um fica
ligado. A troca usa a API do Android pelo pyjnius e é feita quando o app vai para o segundo plano: no Samsung (e em
outros launchers) trocar o ícone pode fechar o app e tirar o atalho da tela inicial, então não dá para fazer com a
pessoa usando o app. O app continua na gaveta de apps; basta pôr o atalho de novo.

Fora do APK (PC, testes) não há pyjnius: tudo vira "indisponível", sem erro.
"""
import logging
import os

# nome do ícone -> nome do apelido no manifesto (não precisa existir classe com esse nome; não mude: o Android guarda
# qual apelido está ligado e um nome novo deixaria o app sem ícone até a próxima troca)
APELIDOS = {
    "padrao": "lista.icone.Padrao",
    "cyberpunk": "lista.icone.Cyberpunk",
    "halloween": "lista.icone.Halloween",
}
NOMES = {"auto": "Automático", "padrao": "Moeda", "cyberpunk": "Cyberpunk", "halloween": "Halloween"}
PADRAO = "padrao"

# PackageManager.COMPONENT_ENABLED_STATE_* e DONT_KILL_APP
_PADRAO_DO_MANIFESTO, _LIGADO, _DESLIGADO, _NAO_FECHAR = 0, 1, 2, 1


def icone_do_tema():
    """O ícone que combina com o tema que está valendo agora (o Cyberpunk escolhido vence o Halloween de outubro)."""
    from tela_base import cyberpunk_ativo, halloween_ativo
    if cyberpunk_ativo():
        return "cyberpunk"
    if halloween_ativo():
        return "halloween"
    return PADRAO


def desejado(prefs):
    """O ícone que deveria estar na tela inicial, pela preferência ("auto" segue o tema)."""
    escolha = prefs.get("icone", PADRAO)
    if escolha == "auto":
        return icone_do_tema()
    return escolha if escolha in APELIDOS else PADRAO


class TrocaIcone:
    def __init__(self):
        self._pm = self._componente = None
        self._pacote = None
        self.disponivel = False
        classe = os.getenv("MAIN_ACTIVITY_HOST_CLASS_NAME")
        if not classe:
            return
        try:
            from jnius import autoclass
            atividade = autoclass(classe).mActivity
            self._pm = atividade.getPackageManager()
            self._pacote = atividade.getPackageName()
            self._componente = autoclass("android.content.ComponentName")
            self.disponivel = all(self._existe(a) for a in APELIDOS.values())
        except Exception:
            logging.warning("Troca de ícone indisponível", exc_info=True)
            self.disponivel = False

    def _cn(self, apelido):
        return self._componente(self._pacote, apelido)

    def _existe(self, apelido):
        try:
            self._pm.getComponentEnabledSetting(self._cn(apelido))
            return True
        except Exception:  # APK sem os apelidos (build antigo)
            return False

    def atual(self):
        """Qual ícone está ligado agora (None se não der para saber)."""
        if not self.disponivel:
            return None
        try:
            for nome, apelido in APELIDOS.items():
                estado = self._pm.getComponentEnabledSetting(self._cn(apelido))
                if estado == _LIGADO or (estado == _PADRAO_DO_MANIFESTO and nome == PADRAO):
                    return nome
        except Exception:
            logging.warning("Não consegui ler o ícone atual", exc_info=True)
        return None

    def aplicar(self, nome):
        """Liga o ícone `nome` e desliga os outros. True se trocou. Liga o novo antes de desligar o antigo, para o
        app nunca ficar sem nenhum ícone."""
        if not self.disponivel or nome not in APELIDOS or self.atual() == nome:
            return False
        try:
            self._pm.setComponentEnabledSetting(self._cn(APELIDOS[nome]), _LIGADO, _NAO_FECHAR)
            for outro, apelido in APELIDOS.items():
                if outro != nome:
                    self._pm.setComponentEnabledSetting(self._cn(apelido), _DESLIGADO, _NAO_FECHAR)
            return True
        except Exception:
            logging.warning("Não consegui trocar o ícone", exc_info=True)
            return False
