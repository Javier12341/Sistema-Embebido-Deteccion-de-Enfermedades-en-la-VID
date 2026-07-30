@echo off
setlocal
chcp 65001 >nul
cd /d "%~dp0"

if exist ".venv\Scripts\python.exe" goto install_packages

where py >nul 2>nul
if not errorlevel 1 (
    py -3 -m venv .venv
    if not errorlevel 1 goto install_packages
)

where python >nul 2>nul
if errorlevel 1 (
    echo No se encontro Python.
    echo Instala Python 3.11 o 3.12 y vuelve a ejecutar este archivo.
    pause
    exit /b 1
)

python -m venv .venv
if errorlevel 1 (
    echo No se pudo crear el entorno virtual.
    pause
    exit /b 1
)

:install_packages
".venv\Scripts\python.exe" -m pip install --upgrade pip
".venv\Scripts\python.exe" -m pip install -r requirements.txt
if errorlevel 1 (
    echo La instalacion no termino correctamente.
    pause
    exit /b 1
)

echo.
echo Instalacion completada.
echo Ejecuta run.bat para abrir VID Capture Station.
pause
