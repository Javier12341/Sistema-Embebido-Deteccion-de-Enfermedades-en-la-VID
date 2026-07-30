@echo off
setlocal
chcp 65001 >nul
set "ROOT=%~dp0.."
set "PYTHON=%ROOT%\python\.venv\Scripts\python.exe"
set PYTHONUTF8=1
set TF_CPP_MIN_LOG_LEVEL=2

if not exist "%PYTHON%" (
    echo No existe el entorno Python.
    echo Ejecuta tools\setup_python.bat
    pause
    exit /b 1
)

cd /d "%ROOT%\python"
"%PYTHON%" src\app.py
if errorlevel 1 pause

