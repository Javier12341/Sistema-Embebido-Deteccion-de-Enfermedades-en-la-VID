@echo off
setlocal
cd /d "%~dp0"
xelatex -interaction=nonstopmode -halt-on-error main.tex
if errorlevel 1 goto :error
biber main
if errorlevel 1 goto :error
xelatex -interaction=nonstopmode -halt-on-error main.tex
if errorlevel 1 goto :error
xelatex -interaction=nonstopmode -halt-on-error main.tex
if errorlevel 1 goto :error
echo.
echo Informe generado: %CD%\main.pdf
exit /b 0

:error
echo.
echo La compilacion fallo. Revise main.log y main.blg.
exit /b 1
