@echo off
setlocal EnableExtensions
cd /d "%~dp0"

if not exist main.py (
    echo Nao encontrei main.py nesta pasta. Execute testar.bat dentro da pasta do projeto PC.
    pause
    exit /b 1
)

set PY=python
%PY% --version >nul 2>nul
if errorlevel 1 set PY=py
%PY% --version >nul 2>nul
if errorlevel 1 (
    echo Python nao encontrado. Instale Python 3.10 ou superior e marque Add python.exe to PATH.
    pause
    exit /b 1
)

if not exist ".venv-build\Scripts\python.exe" (
    echo Preparando o ambiente do teste...
    %PY% -m venv ".venv-build"
    if errorlevel 1 goto erro
)
set "VENV_PY=%CD%\.venv-build\Scripts\python.exe"
if not exist "%VENV_PY%" goto erro

REM Reutiliza o mesmo ambiente das builds; instala somente se requirements.txt mudou.
set "REQ_HASH="
for /f "delims=" %%H in ('"%VENV_PY%" hash_requirements.py') do set "REQ_HASH=%%H"
if not defined REQ_HASH (
    echo Nao foi possivel calcular a versao das dependencias.
    goto erro
)
set "OLD_HASH="
if exist ".venv-build\requirements-hash.txt" set /p OLD_HASH=<".venv-build\requirements-hash.txt"
if not "%REQ_HASH%"=="%OLD_HASH%" (
    echo Instalando as dependencias fixadas. Isso acontece na primeira execucao ou quando requirements.txt muda...
    "%VENV_PY%" -m pip install --disable-pip-version-check -r requirements.txt
    if errorlevel 1 goto erro
    >".venv-build\requirements-hash.txt" echo %REQ_HASH%
)

REM O teste deve fechar antes de executar para garantir que usa esta versao, nao uma instancia ja aberta.
"%VENV_PY%" -c "import socket,sys;s=socket.socket();s.settimeout(.25);r=s.connect_ex(('127.0.0.1',8767));s.close();sys.exit(1 if r==0 else 0)"
if errorlevel 1 goto app_aberta

if not exist "dist" mkdir "dist"
set "LISTA_TAREFAS_DATA_DIR=%CD%\dist"
echo Iniciando a interface pelo Python. Os dados utilizados ficam em dist\dados.json e dist\imagens.
echo Feche esta janela ou encerre a aplicacao para terminar o teste.
"%VENV_PY%" main.py
set "TESTE_RC=%ERRORLEVEL%"
if not "%TESTE_RC%"=="0" (
    echo.
    echo O programa encerrou com codigo %TESTE_RC%. Consulte dist\log.txt se houver um erro registrado.
    pause
)
exit /b %TESTE_RC%

:app_aberta
echo A Lista de tarefas ja parece estar aberta (inclusive na bandeja).
echo Feche-a antes de iniciar o teste por Python, para testar esta versao e evitar duas instancias.
pause
exit /b 2

:erro
echo.
echo Nao foi possivel preparar o ambiente do teste. Veja a mensagem acima.
pause
exit /b 1
