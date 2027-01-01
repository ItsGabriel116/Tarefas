# Lista de tarefas

Tarefas (recorrentes, semanais e outras) que dão pontos, trocáveis por recompensas. São dois programas que se sincronizam por Wi-Fi:

| | Pasta | Versões | Histórico |
|---|---|---|---|
| **App do celular (Android)** | [`Celular`](Celular) | Releases `vX.Y.Z` (o APK) | [`Celular/HISTORICO.md`](Celular/HISTORICO.md) |
| **Programa do PC (Windows)** | [`PC/pontos`](PC/pontos) | Releases `pc-vX.Y.Z` (o executável) | [`PC/pontos/HISTORICO.md`](PC/pontos/HISTORICO.md) |

## Como atualizar

- **Celular:** no app, Mais → Dados e sincronização → Buscar e baixar atualização. Ele procura o APK no Release mais recente.
- **PC:** baixe `lista-de-tarefas-pc-vX.Y.Z-windows.zip` do Release `pc-vX.Y.Z`, feche o programa e extraia por cima da pasta do `Lista de tarefas.exe`. Os dados não estão no zip. Mais opções em [`PC/pontos/LEIA-ME.md`](PC/pontos/LEIA-ME.md).

A ordem não importa: se um lado estiver numa versão mais antiga, a sincronização continua funcionando no modo que os dois entendem.

## Numeração das versões

O último número vai de 0 a 9; ao chegar em 9, volta a 0 e sobe o anterior (`1.3.9` → `1.4.0`, nunca `1.3.10`). O `subir_versao.py` de cada projeto recusa números fora da regra.

## Como o repositório funciona

- **Uma mudança entra por pull request.** Os testes do celular e do PC rodam antes de aceitar.
- **Ao aceitar na `main`:** o workflow `gerar-apk.yml` gera o APK e publica o Release `vX.Y.Z` quando a versão do celular é nova; o `testes-pc.yml` gera o executável e publica `pc-vX.Y.Z` quando a versão do PC é nova.
- **O núcleo (regras, dados, sincronização) existe uma vez só**, em `PC/pontos`, junto com os testes que valem para os dois projetos. A pasta `Celular` recebe uma cópia antes de testar ou de gerar o APK.

## Rodar os testes fora do GitHub

```
python PC/pontos/atualizar_nucleo.py --levar Celular
cd Celular && PYTHONPATH=src python -m unittest discover -s testes
cd PC/pontos && python -m unittest discover -s testes
```

## Subir a versão

```
cd Celular && python subir_versao.py 1.1.2      # pyproject.toml, tela_base.py e nova seção em HISTORICO.md
cd PC/pontos && python subir_versao.py 1.4.1    # versao.py, título do LEIA-ME.md e nova seção em HISTORICO.md
```
