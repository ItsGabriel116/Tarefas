# Arquitetura do projeto

## Visão geral

O projeto possui dois aplicativos que compartilham regras, dados e lógica de sincronização:

- **Windows:** código em `PC/pontos/`.
- **Android:** código em `Celular/`.

Os aplicativos sincronizam dados por Wi-Fi. Cada dispositivo pode ser utilizado independentemente; a sincronização conecta os dados entre eles.

## Núcleo compartilhado

A fonte principal do núcleo fica em `PC/pontos/`. A pasta `Celular/` recebe uma cópia para compor o aplicativo Android.

Ao alterar arquivos do núcleo, confira se a cópia do celular precisa ser atualizada. O comando de sincronização está em [DESENVOLVIMENTO.md](DESENVOLVIMENTO.md).

## Organização

| Caminho | Responsabilidade |
|---|---|
| `PC/pontos/` | Aplicativo Windows, núcleo principal e testes do PC |
| `Celular/` | Aplicativo Android e cópia do núcleo |
| `.github/workflows/` | Automação de testes, builds e publicação |
| `docs/` | Documentação técnica geral |

Para uma tarefa específica, comece pelo módulo responsável e acompanhe apenas as dependências chamadas por ele. Não é necessário ler todo o projeto para entender uma alteração localizada.
