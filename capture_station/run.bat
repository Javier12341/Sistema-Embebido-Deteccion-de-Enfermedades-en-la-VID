@echo off
setlocal
chcp 65001 >nul
cd /d "%~dp0"

if not exist ".venv\Scripts\python.exe" (
    echo La aplicacion aun no esta instalada.
    echo Ejecuta install.bat una sola vez.
    pause
    exit /b 1
)

set PYTHONUTF8=1
".venv\Scripts\python.exe" app.py
if errorlevel 1 pause
