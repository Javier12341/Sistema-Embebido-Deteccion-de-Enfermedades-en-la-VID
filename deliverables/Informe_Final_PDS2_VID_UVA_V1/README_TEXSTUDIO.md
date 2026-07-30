# Informe final PDS2 - uso en TeXstudio

## Archivo principal

Abra `main.tex` en TeXstudio. El documento utiliza XeLaTeX porque incluye
fuentes del sistema y texto Unicode.

## Datos que debe completar

Al inicio de `main.tex` edite solamente estas instrucciones:

```latex
\newcommand{\AuthorName}{NOMBRE DEL ESTUDIANTE}
\newcommand{\StudentCode}{CODIGO UNIVERSITARIO}
\newcommand{\ProfessorName}{NOMBRE DEL DOCENTE}
\newcommand{\FacultyName}{FACULTAD / ESCUELA PROFESIONAL}
```

El resto del informe se encuentra dividido en la carpeta `sections`. Las
figuras están en `figures` y las fotografías en `images`.

## Compilación en TeXstudio

1. Abra `main.tex`.
2. Seleccione `Opciones > Configurar TeXstudio > Compilar`.
3. Establezca el compilador predeterminado en `XeLaTeX`.
4. Ejecute `Compilar y ver`.
5. Compile una segunda vez para actualizar índice, figuras, tablas y
   referencias cruzadas.

La bibliografía ya está integrada en LaTeX y no requiere Biber.

También puede ejecutar `COMPILAR_INFORME.bat`. El PDF final se copiará en:

`output/pdf/Informe_Final_PDS2_VID_UVA_V1.pdf`

## Estructura de la entrega

- `main.tex`: documento maestro y datos de portada.
- `sections/`: capítulos y anexos.
- `figures/`: gráficas y diagramas.
- `images/`: fotografías y capturas de interfaces.
- `output/pdf/`: PDF final.
- `references.bib`: archivo bibliográfico auxiliar para futuras ampliaciones.
- `generate_assets.py`: generación reproducible de las gráficas.

Los archivos temporales de compilación (`.aux`, `.log`, `.toc`, `.lof`,
`.lot` y `.out`) pueden regenerarse y no forman parte del contenido fuente.
