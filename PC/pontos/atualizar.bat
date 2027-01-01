@echo off
setlocal EnableExtensions
cd /d "%~dp0"

if not exist "atualizar.ps1" (
    echo Nao encontrei atualizar.ps1 nesta pasta. Extraia o pacote completo do PC.
    pause
    exit /b 1
)

REM Executa uma copia temporaria do script para permitir que os arquivos do projeto sejam substituidos.
set "UPDATER_TEMP=%TEMP%\lista-tarefas-atualizar-%RANDOM%-%RANDOM%.ps1"
copy /y "%~dp0atualizar.ps1" "%UPDATER_TEMP%" >nul
if errorlevel 1 (
    echo Nao foi possivel preparar o atualizador.
    pause
    exit /b 1
)

powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%UPDATER_TEMP%" -ProjectDir "%~dp0."
set "ATUALIZAR_RC=%ERRORLEVEL%"
del /q "%UPDATER_TEMP%" >nul 2>nul
if not "%ATUALIZAR_RC%"=="0" (
    echo.
    echo Atualizacao interrompida. Nenhuma compilacao foi iniciada.
    pause
    exit /b %ATUALIZAR_RC%
)

call "%~dp0atualizacao.bat"
exit /b %ERRORLEVEL%
