@echo off
setlocal
set "FW=%~dp0..\firmware\source"
set "PROFILE=C:\Espressif\tools\Microsoft.v6.0.2.PowerShell_profile.ps1"

if not exist "%PROFILE%" (
    echo Ejecuta este comando desde una terminal ESP-IDF:
    echo cd /d "%FW%"
    echo idf.py build
    pause
    exit /b 1
)

powershell -NoExit -ExecutionPolicy Bypass -Command ". '%PROFILE%'; Set-Location '%FW%'; idf.py build"

