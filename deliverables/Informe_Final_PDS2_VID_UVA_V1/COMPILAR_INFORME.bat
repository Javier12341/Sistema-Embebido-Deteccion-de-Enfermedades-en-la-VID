@echo off
setlocal
cd /d "%~dp0"

where xelatex >nul 2>nul
if errorlevel 1 (
    echo No se encontro XeLaTeX.
    echo Instale MiKTeX o abra main.tex en TeXstudio y seleccione XeLaTeX.
    pause
    exit /b 1
)

if not exist "output\pdf" mkdir "output\pdf"

echo [1/2] Compilando contenido...
xelatex -interaction=nonstopmode -halt-on-error -file-line-error main.tex
if errorlevel 1 goto :error

echo [2/2] Actualizando indices y referencias...
xelatex -interaction=nonstopmode -halt-on-error -file-line-error main.tex
if errorlevel 1 goto :error

copy /Y "main.pdf" "output\pdf\Informe_Final_PDS2_VID_UVA_V1.pdf" >nul
echo.
echo Informe generado correctamente:
echo %CD%\output\pdf\Informe_Final_PDS2_VID_UVA_V1.pdf
pause
exit /b 0

:error
echo.
echo La compilacion fallo. Revise main.log o la salida anterior.
pause
exit /b 1
