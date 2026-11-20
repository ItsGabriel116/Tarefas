@echo off
setlocal EnableExtensions
REM Gera dist\Lista de tarefas.exe. Usa ambiente virtual local e instala pacotes apenas quando mudam.
cd /d "%~dp0"

REM Conserta pastas duplicadas (fontes\fontes, testes\testes) deixadas por atualizacoes antigas, que
REM copiavam as subpastas para dentro de si mesmas em vez de mesclar. A copia de dentro e a mais nova.
if exist "fontes\fontes\" (
    xcopy /y /e /i /q "fontes\fontes\*" "fontes\" >nul
    rd /s /q "fontes\fontes"
)
if exist "testes\testes\" (
    xcopy /y /e /i /q "testes\testes\*" "testes\" >nul
    rd /s /q "testes\testes"
)

if not exist main.py (
    echo Nao encontrei o main.py nesta pasta.
    echo Extraia o zip inteiro e rode este arquivo de dentro da pasta extraida.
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

tasklist /FI "IMAGENAME eq Lista de tarefas.exe" 2>nul | find /I "Lista de tarefas.exe" >nul
if not errorlevel 1 (
    echo A Lista de tarefas esta aberta. Feche o programa e rode este arquivo de novo.
    pause
    exit /b 1
)

if not exist ".venv-build\Scripts\python.exe" (
    echo Preparando ambiente isolado de compilacao...
    %PY% -m venv ".venv-build"
    if errorlevel 1 goto erro
)
set "VENV_PY=%CD%\.venv-build\Scripts\python.exe"
if not exist "%VENV_PY%" (
    echo Nao foi possivel encontrar o Python do ambiente de compilacao.
    goto erro
)

REM Detecta tambem a instancia executada por testar.bat (python.exe, nao Lista de tarefas.exe).
"%VENV_PY%" -c "import socket,sys;s=socket.socket();s.settimeout(.25);r=s.connect_ex(('127.0.0.1',8767));s.close();sys.exit(1 if r==0 else 0)"
if errorlevel 1 (
    echo A Lista de tarefas parece estar aberta, inclusive pelo testar.bat ou na bandeja.
    echo Feche a aplicacao antes de gerar o executavel.
    goto erro
)

REM Compara o hash do requirements.txt: pip so e executado quando as dependencias mudam.
set "REQ_HASH="
for /f "delims=" %%H in ('"%VENV_PY%" hash_requirements.py') do set "REQ_HASH=%%H"
if not defined REQ_HASH (
    echo Nao foi possivel calcular a versao das dependencias.
    goto erro
)
set "OLD_HASH="
if exist ".venv-build\requirements-hash.txt" set /p OLD_HASH=<".venv-build\requirements-hash.txt"
if not "%REQ_HASH%"=="%OLD_HASH%" (
    echo Instalando as dependencias fixadas. Isso acontece na primeira build ou quando requirements.txt muda...
    "%VENV_PY%" -m pip install --disable-pip-version-check -r requirements.txt
    if errorlevel 1 goto erro
    >".venv-build\requirements-hash.txt" echo %REQ_HASH%
)

"%VENV_PY%" icone.py
if errorlevel 1 goto erro

REM Modo --onedir: o programa abre bem mais rapido que no --onefile, que descompactava tudo numa pasta
REM temporaria (e passava pelo antivirus) a cada abertura. Compila numa pasta de saida temporaria e depois
REM publica em dist\ sem tocar em dados.json, imagens, logs: o executavel continua em dist\Lista de tarefas.exe,
REM agora acompanhado da pasta dist\_internal (as duas precisam ficar juntas).
set "SAIDA=%CD%\build-saida"
if exist "%SAIDA%" rd /s /q "%SAIDA%"
"%VENV_PY%" -m PyInstaller --noconfirm --onedir --windowed --name "Lista de tarefas" --icon icone.ico --splash splash.png --collect-all customtkinter --collect-data certifi --collect-submodules qrcode --hidden-import pystray._win32 --add-data "fontes\;fontes" --exclude-module PIL._avif --exclude-module PIL.AvifImagePlugin --distpath "%SAIDA%" main.py
if errorlevel 1 goto erro
REM fuso horario do Tcl: o programa nao usa (1 MB a menos)
if exist "%SAIDA%\Lista de tarefas\_internal\_tcl_data\tzdata" rd /s /q "%SAIDA%\Lista de tarefas\_internal\_tcl_data\tzdata"
if not exist "dist" mkdir "dist"
if exist "dist\_internal" rd /s /q "dist\_internal"
robocopy "%SAIDA%\Lista de tarefas" "dist" /E /NFL /NDL /NJH /NJS /NP >nul
if errorlevel 8 (
    echo Nao foi possivel copiar o programa para a pasta dist.
    goto erro
)
rd /s /q "%SAIDA%"

echo.
echo Build concluida: dist\Lista de tarefas.exe (junto com dist\_internal)
echo Abrindo o aplicativo...
start "" "%CD%\dist\Lista de tarefas.exe"
exit /b 0

:erro
echo.
echo Algo deu errado. Veja a mensagem acima.
pause
exit /b 1
