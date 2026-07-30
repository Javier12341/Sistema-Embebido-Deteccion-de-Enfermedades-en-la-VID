@echo off
setlocal
set "ROOT=%~dp0.."
set "PYTHON=%ROOT%\python\.venv\Scripts\python.exe"

if not exist "%PYTHON%" (
    echo Ejecuta primero tools\setup_python.bat
    pause
    exit /b 1
)

cd /d "%ROOT%"
"%PYTHON%" tools\make_print_pdf.py
if errorlevel 1 pause
