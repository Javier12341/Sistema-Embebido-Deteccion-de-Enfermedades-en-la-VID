@echo off
setlocal
set "ROOT=%~dp0.."
set "VENV=%ROOT%\python\.venv"

python --version >nul 2>nul
if not errorlevel 1 (
    set "PYTHON_CMD=python"
) else (
    py -3.11 --version >nul 2>nul
    if errorlevel 1 (
        echo No se encontro Python 3.11.
        echo Instala Python 3.11 de 64 bits y vuelve a ejecutar.
        pause
        exit /b 1
    )
    set "PYTHON_CMD=py -3.11"
)

if not exist "%VENV%\Scripts\python.exe" (
    %PYTHON_CMD% -m venv "%VENV%"
    if errorlevel 1 goto :error
)

"%VENV%\Scripts\python.exe" -m pip install --upgrade pip
if errorlevel 1 goto :error
"%VENV%\Scripts\python.exe" -m pip install -r "%ROOT%\python\requirements-lock.txt"
if errorlevel 1 goto :error

echo.
echo Entorno Python preparado correctamente.
exit /b 0

:error
echo.
echo No se pudo preparar el entorno Python.
pause
exit /b 1
