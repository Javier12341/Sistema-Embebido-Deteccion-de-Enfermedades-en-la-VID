@echo off
setlocal
title VID iPhone AI - Flash ESP32-S3 generico
PowerShell -NoProfile -ExecutionPolicy Bypass -File "%~dp0tools\flash_com13.ps1"
if errorlevel 1 (
  echo.
  echo El flasheo no se completo.
)
pause
exit /b %errorlevel%
