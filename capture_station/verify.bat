@echo off
setlocal
chcp 65001 >nul
cd /d "%~dp0"

if not exist ".venv\Scripts\python.exe" (
    echo Ejecuta install.bat antes de verificar.
    pause
    exit /b 1
)

set PYTHONUTF8=1
set QT_QPA_PLATFORM=offscreen
".venv\Scripts\python.exe" -m unittest discover -s tests -v
if errorlevel 1 (
    echo La verificacion encontro errores.
    pause
    exit /b 1
)

".venv\Scripts\python.exe" verify_project.py
if errorlevel 1 (
    echo La verificacion de la interfaz fallo.
    pause
    exit /b 1
)

echo.
echo Proyecto verificado correctamente.
pause
