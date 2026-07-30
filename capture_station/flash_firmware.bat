@echo off
setlocal
chcp 65001 >nul
cd /d "%~dp0"

echo.
echo ================================================================
echo ESTE FIRMWARE ES EXCLUSIVO PARA LA PLACA ESP32-S3-EYE.
echo NO LO CARGUES EN EL ESP32-S3 GENERICO, AUNQUE TAMBIEN SEA S3.
echo ================================================================
echo.
set /p CONFIRM=Escribe EYE para confirmar que conectaste la S3-EYE: 
if /I not "%CONFIRM%"=="EYE" (
    echo Operacion cancelada.
    pause
    exit /b 1
)

if "%~1"=="" (
    set /p PORT=Puerto COM de la ESP32-S3-EYE, por ejemplo COM9: 
) else (
    set PORT=%~1
)

set "PYTHON=%~dp0.venv\Scripts\python.exe"
if exist "%PYTHON%" goto python_ready

set "PYTHON=C:\Espressif\tools\python\v6.0.2\venv\Scripts\python.exe"
if exist "%PYTHON%" goto python_ready

echo No se encontro Python con esptool.
echo Ejecuta install.bat y vuelve a intentarlo.
pause
exit /b 1

:python_ready

if not exist "firmware\bin\vid_capture_station.bin" (
    echo No se encontro el firmware precompilado.
    pause
    exit /b 1
)

"%PYTHON%" -m esptool --chip esp32s3 --port "%PORT%" --baud 460800 write-flash ^
    0x0 firmware\bin\bootloader.bin ^
    0x8000 firmware\bin\partition-table.bin ^
    0x10000 firmware\bin\vid_capture_station.bin

if errorlevel 1 (
    echo El flasheo fallo. Cierra monitores seriales y revisa el puerto.
    pause
    exit /b 1
)

echo Firmware de adquisicion instalado correctamente.
pause
