@echo off
setlocal
chcp 65001 >nul
set "ROOT=%~dp0.."
set "PYTHON=%ROOT%\python\.venv\Scripts\python.exe"

if not exist "%PYTHON%" (
    echo Ejecuta primero tools\setup_python.bat
    pause
    exit /b 1
)

echo Conecta manualmente Windows a:
echo   SSID: VID-ESP32-EYE
echo   Clave: uva-esp32
echo.
pause

cd /d "%ROOT%\python"
"%PYTHON%" src\validate_esp32_parity.py --count 20
if errorlevel 1 pause

