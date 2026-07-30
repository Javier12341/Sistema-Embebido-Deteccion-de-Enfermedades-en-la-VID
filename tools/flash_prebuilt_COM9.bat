@echo off
setlocal
set "ROOT=%~dp0.."
set "BIN=%ROOT%\firmware\bin"
set "PROFILE=C:\Espressif\tools\Microsoft.v6.0.2.PowerShell_profile.ps1"
if not defined ESP_PORT set "ESP_PORT=COM9"

if not exist "%BIN%\esp32_s3_eye_grape_ai.bin" (
    echo No se encontraron los binarios precompilados.
    pause
    exit /b 1
)
if not exist "%PROFILE%" (
    echo No se encontro ESP-IDF 6.0.2.
    pause
    exit /b 1
)

powershell -NoExit -ExecutionPolicy Bypass -Command ". '%PROFILE%'; python -m esptool --chip esp32s3 -p '%ESP_PORT%' -b 460800 --before default-reset --after hard-reset write-flash --flash-mode dio --flash-size 8MB --flash-freq 80m 0x0 '%BIN%\bootloader.bin' 0x8000 '%BIN%\partition-table.bin' 0x10000 '%BIN%\esp32_s3_eye_grape_ai.bin'"

