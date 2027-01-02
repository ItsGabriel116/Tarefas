# Desenvolvimento e testes

## Pré-requisitos

Os comandos abaixo pressupõem Python instalado e execução a partir da raiz do repositório, salvo quando indicado.

## Atualizar a cópia do núcleo Android

Depois de alterar o núcleo principal em `PC/pontos/`, atualize a cópia usada pelo aplicativo Android quando a mudança envolver arquivos compartilhados:

```bash
python PC/pontos/atualizar_nucleo.py --levar Celular
```

## Executar testes

Testes do Android:

```bash
cd Celular
PYTHONPATH=src python -m unittest discover -s testes
```

Testes do PC:

```bash
cd PC/pontos
python -m unittest discover -s testes
```

Execute primeiro os testes relacionados aos arquivos alterados. A suíte completa é apropriada quando a mudança afeta o núcleo compartilhado ou quando é necessário validar a integração.

## Alterar versões

Consulte [VERSIONAMENTO.md](VERSIONAMENTO.md) e use o script `subir_versao.py` de cada aplicativo.
