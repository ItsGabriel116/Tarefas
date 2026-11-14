@echo off
setlocal EnableExtensions
cd /d "%~dp0"
if not exist ".venv-build\Scripts\python.exe" (
    echo Ambiente .venv-build nao encontrado. Execute testar.bat uma vez primeiro.
    pause
    exit /b 1
)
"%CD%\.venv-build\Scripts\python.exe" -m unittest discover -s testes -v
set "TESTE_RC=%ERRORLEVEL%"
echo.
if "%TESTE_RC%"=="0" (
    echo Todos os testes passaram.
) else (
    echo Um ou mais testes falharam.
)
pause
exit /b %TESTE_RC%
