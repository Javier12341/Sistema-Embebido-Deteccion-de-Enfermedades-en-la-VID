@echo off
setlocal
set "PROJECT_PYTHON=%~dp0..\python\.venv\Scripts\python.exe"

if exist "%PROJECT_PYTHON%" (
    "%PROJECT_PYTHON%" "%~dp0verify_project.py"
) else (
    python --version >nul 2>nul
    if not errorlevel 1 (
        python "%~dp0verify_project.py"
    ) else (
        py -3 "%~dp0verify_project.py"
    )
)
if errorlevel 1 (
    echo.
    echo La verificacion encontro problemas.
    pause
    exit /b 1
)
echo.
echo Proyecto verificado correctamente.
