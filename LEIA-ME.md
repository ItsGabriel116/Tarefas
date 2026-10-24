# Lista de tarefas — app do celular (Android)

Numeração das versões: o último componente vai de 0 a 9 e, ao chegar em 9, volta a 0 e incrementa o anterior (`0.8.9` → `0.9.0`).

Testes do núcleo (sem Flet e sem rede): `cd Celular && PYTHONPATH=src python -m unittest discover -s testes -v`. O workflow do GitHub os roda antes de compilar o APK.

## 0.8.9

- **Dados ilegíveis não somem em silêncio.** Se o `dados.json` estiver corrompido, o app guarda o arquivo (`.corrompido`, ou `.corrompido-DATA` se já houver um) e mostra um aviso ao abrir. Antes, começava vazio sem dizer nada e podia sobrescrever o arquivo guardado.
- **Gravação mais segura.** O `dados.json` agora é forçado ao disco (`fsync`) antes de substituir o anterior, para a bateria acabando na hora de salvar não deixar o arquivo vazio.
- **Cópia antes de mesclar.** Antes de aplicar uma sincronização que muda algo, o app guarda `dados.antes-da-sinc-AAAA-MM-DD.json` (a primeira do dia; ficam as 3 últimas).
- **Sincronização poupa bateria com o PC desligado.** Depois de falhas seguidas, o intervalo cresce (30 s → 1 min → 2 min → 4 min → 5 min) e volta ao normal no primeiro sucesso. "Sincronizar agora" e o aviso do PC ao abrir continuam imediatos.
- **Tema de Halloween** ganhou uma chave em Configurações > Aparência (só neste aparelho). Continua ligado por padrão em outubro.
- **Limpeza.** Removido `wifi_sync.py` (cópia antiga do servidor, nunca usada pelo app), importação sem uso e docstring desatualizada do `sync.py`; erros ao iniciar a sincronização agora vão para o log em vez de serem ignorados.
- **Novos:** 11 testes, verificação de sintaxe e `.gitignore`.
