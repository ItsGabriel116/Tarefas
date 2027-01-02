# Versionamento e releases

## Formato

As versões seguem o formato `X.Y.Z`. Cada componente numérico usa um único dígito: ao passar de 9, volta a 0 e incrementa o componente anterior. Exemplo: `1.3.9` → `1.4.0`; não usar `1.3.10`.

Os scripts `subir_versao.py` de cada aplicativo validam a regra.

## Tags e releases

- **Android:** tag `vX.Y.Z`; o Release correspondente contém o APK.
- **Windows:** tag `pc-vX.Y.Z`; o Release correspondente contém o pacote ZIP do executável.

Os workflows verificam as versões dos projetos e publicam releases quando detectam uma versão nova na integração com a branch principal. Consulte os arquivos em `.github/workflows/` somente quando a tarefa envolver CI, build ou publicação.

## Atualização de versão

Use os scripts próprios de cada aplicativo em vez de editar manualmente os números em vários arquivos:

```bash
cd Celular && python subir_versao.py 1.1.2
cd PC/pontos && python subir_versao.py 1.4.1
```

Os números acima são exemplos de formato, não uma indicação das próximas versões. Confira a versão atual antes de executar.
