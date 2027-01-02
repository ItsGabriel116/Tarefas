# Lista de tarefas

Aplicativo pessoal de tarefas com sistema de pontos e recompensas. Organize tarefas recorrentes, semanais e avulsas, acumule pontos e troque-os por recompensas.

O projeto possui dois aplicativos que sincronizam dados por Wi-Fi:

| Aplicativo | Código | Releases |
|---|---|---|
| Android | [`Celular/`](Celular) | `vX.Y.Z` — APK |
| Windows | [`PC/pontos/`](PC/pontos) | `pc-vX.Y.Z` — executável |

## Atualização

- **Android:** no app, acesse **Mais → Dados e sincronização → Buscar e baixar atualização**.
- **Windows:** baixe `lista-de-tarefas-pc-vX.Y.Z-windows.zip` no Release `pc-vX.Y.Z`, feche o programa e extraia o conteúdo sobre a pasta atual do executável. Os dados pessoais não fazem parte do ZIP.

A versão dos dois aplicativos não precisa ser idêntica para que a sincronização funcione, desde que ambos sejam compatíveis com os dados trocados.

## Documentação

- [Arquitetura do projeto](docs/ARQUITETURA.md)
- [Desenvolvimento e testes](docs/DESENVOLVIMENTO.md)
- [Versionamento e releases](docs/VERSIONAMENTO.md)
- [Instruções para agentes de IA](AGENTS.md)
- [Instruções do aplicativo Windows](PC/pontos/LEIA-ME.md)
- [Histórico Android](Celular/HISTORICO.md)
- [Histórico Windows](PC/pontos/HISTORICO.md)

## Para agentes e contribuidores

Não é necessário ler o repositório inteiro para cada tarefa. Comece por [`AGENTS.md`](AGENTS.md) e consulte somente os arquivos relacionados à alteração solicitada.
