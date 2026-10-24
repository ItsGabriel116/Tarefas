"""Lista de tarefas - camada de dados (sem interface).

ARQUIVO COMPARTILHADO entre o PC e o celular (idêntico nos dois; veja regras.py). Reúne as regras puras
(regras.py) e a classe Dados, montada por responsabilidade. Só o dados_persistencia.py é de cada aparelho.
"""
from regras import *  # noqa: F401,F403  (as regras e as constantes continuam acessíveis como dados.X)
from regras import _NO_PERIODO, _POR, _UNIDADE_SING, _ULTIMA_ANALISE, _analisar, _mesclar, _selo_eventos  # noqa: F401

from dados_persistencia import PersistenciaMixin
from dados_migracao import MigracaoMixin
from dados_backup import BackupMixin
from dados_nucleo import NucleoMixin
from dados_imagens import ImagensMixin
from dados_tarefas import TarefasMixin
from dados_recompensas import RecompensasMixin
from dados_configuracao import ConfiguracaoMixin
from dados_estatisticas import EstatisticasMixin


class Dados(
    PersistenciaMixin, MigracaoMixin, NucleoMixin, ImagensMixin, TarefasMixin,
    RecompensasMixin, ConfiguracaoMixin, EstatisticasMixin, BackupMixin,
):
    """API pública de dados usada pela interface e pelo protocolo de sincronização."""
