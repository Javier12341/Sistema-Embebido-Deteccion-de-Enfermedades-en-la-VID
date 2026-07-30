@echo off
setlocal
set "FW=%~dp0..\firmware\source"
set "PROFILE=C:\Espressif\tools\Microsoft.v6.0.2.PowerShell_profile.ps1"

if not exist "%PROFILE%" (
    echo No se encontro el perfil de ESP-IDF 6.0.2 en:
    echo %PROFILE%
    echo Abre una terminal ESP-IDF y ejecuta:
    echo cd /d "%FW%"
    pause
    exit /b 1
)

powershell -NoExit -ExecutionPolicy Bypass -Command ". '%PROFILE%'; Set-Location '%FW%'"

