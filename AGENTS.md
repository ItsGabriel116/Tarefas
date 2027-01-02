# Instruções para agentes de IA

## Regra de leitura
- Não leia o repositório inteiro por padrão.
- Comece por este arquivo e pelo arquivo diretamente relacionado à tarefa.
- Leia somente dependências, testes e documentação necessários.
- Não leia históricos completos nem workflows para tarefas que não dependam deles.
- Antes de editar, localize os símbolos e chamadas relevantes; evite abrir arquivos grandes sem necessidade.

## Estrutura
- `PC/pontos/`: aplicativo Windows e fonte principal do núcleo compartilhado.
- `Celular/`: aplicativo Android; contém a cópia do núcleo usada pelo app.
- `docs/`: documentação técnica e de desenvolvimento.
- `.github/workflows/`: automações de testes, builds e releases.

## Regras de manutenção
- O núcleo compartilhado deve ser alterado primeiro em `PC/pontos/`.
- Quando uma alteração no núcleo exigir sincronização, atualize a cópia do celular com `python PC/pontos/atualizar_nucleo.py --levar Celular`.
- Preserve a compatibilidade entre PC e Android e os formatos de dados/sincronização existentes.
- Não altere arquivos gerados, versões, workflows ou configurações de assinatura sem necessidade explícita.
- Não substitua dados pessoais nem arquivos de dados do usuário.
- Execute os testes pertinentes à área modificada; não execute nem analise toda a suíte sem necessidade.
- Não invente comportamento: confirme no código e nos testes antes de documentar.

## Onde procurar
- Visão da arquitetura: [docs/ARQUITETURA.md](docs/ARQUITETURA.md)
- Versionamento e releases: [docs/VERSIONAMENTO.md](docs/VERSIONAMENTO.md)
- Comandos de desenvolvimento e testes: [docs/DESENVOLVIMENTO.md](docs/DESENVOLVIMENTO.md)
- Instruções específicas do PC: [PC/pontos/LEIA-ME.md](PC/pontos/LEIA-ME.md)
