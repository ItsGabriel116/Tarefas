"""Lista de tarefas - camada de dados (sem interface).

ARQUIVO COMPARTILHADO entre o PC e o celular (idêntico nos dois; veja regras.py). Reúne as regras puras
(regras.py) e a classe Dados, montada por responsabilidade. Só o dados_persistencia.py é de cada aparelho.
"""
from regras import *  # noqa: F401,F403  (as regras e as constantes continuam acessíveis como dados.X)

from dados_persistencia import PersistenciaMixin
from dados_migracao import MigracaoMixin
from dados_backup import BackupMixin
from dados_nucleo import DesfazerMixin, NucleoMixin, desfazivel
from dados_imagens import ImagensMixin
from dados_tarefas import TarefasMixin
from dados_recompensas import RecompensasMixin
from dados_configuracao import ConfiguracaoMixin
from dados_estatisticas import EstatisticasMixin
from dados_saude import SaudeMixin


class Dados(
    SaudeMixin,
    PersistenciaMixin, MigracaoMixin, NucleoMixin, ImagensMixin, TarefasMixin,
    RecompensasMixin, ConfiguracaoMixin, EstatisticasMixin, BackupMixin, DesfazerMixin,
):
    """API pública de dados usada pela interface e pelo protocolo de sincronização."""


# Ações que o "Desfazer" (Ctrl+Z no PC) consegue voltar, com o texto que aparece ("Desfeito: …").
ACOES_DESFAZIVEIS = {
    "alternar_tarefa": "a marcação de “{nome}”",
    "resgatar_tarefa": "o resgate de “{nome}”",
    "resgatar_todas": "o resgate de todas as tarefas",
    "registrar_tarefa": "o +1 de “{nome}”",
    "desfazer_ultima": "o −1 de “{nome}”",
    "registrar_deslize": "o registro de “{nome}”",
    "registrar_progresso": "a quantidade de “{nome}”",
    "desfazer_progresso": "o − de “{nome}”",
    "alternar_subtarefa": "a subtarefa de “{nome}”",
    "reativar_tarefa": "a reativação de “{nome}”",
    "adicionar_tarefa": "a criação de “{nome}”",
    "editar_tarefa": "a edição de “{nome}”",
    "remover_tarefa": "a remoção de “{nome}”",
    "fixar_tarefa": "fixar “{nome}”",
    "pausar_tarefa": "a pausa de “{nome}”",
    "adicionar_varias": "a criação de várias tarefas",
    "aplicar_modelo": "o modelo de rotina",
    "limpar_concluidas": "limpar as concluídas",
    "mover_tarefa": "a mudança de posição de “{nome}”",
    "adicionar_recompensa": "a criação de “{nome}”",
    "editar_recompensa": "a edição de “{nome}”",
    "remover_recompensa": "a remoção de “{nome}”",
    "resgatar": "o resgate de “{nome}”",
    "definir_meta": "a troca da meta",
    "restaurar_da_lixeira": "a restauração da lixeira",
}
for _nome, _rotulo in ACOES_DESFAZIVEIS.items():
    setattr(Dados, _nome, desfazivel(_rotulo)(getattr(Dados, _nome)))
del _nome, _rotulo
