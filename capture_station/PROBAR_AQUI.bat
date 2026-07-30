@echo off
setlocal
chcp 65001 >nul
cd /d "%~dp0"

set "VID_PYTHON=C:\VID_AI\python\.venv\Scripts\python.exe"
if not exist "%VID_PYTHON%" (
    echo No se encontro el entorno existente de C:\VID_AI.
    echo Ejecuta install.bat para crear un entorno independiente.
    pause
    exit /b 1
)

set PYTHONUTF8=1
"%VID_PYTHON%" app.py
if errorlevel 1 pause
