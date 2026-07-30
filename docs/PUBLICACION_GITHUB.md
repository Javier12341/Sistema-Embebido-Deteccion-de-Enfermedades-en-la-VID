# Publicación en GitHub

El repositorio local ya está inicializado, pero todavía no tiene un remoto.

## Antes de publicar

1. Crear en GitHub un repositorio vacío, sin README automático.
2. Elegir visibilidad privada mientras se revisa la entrega.
3. Copiar la URL HTTPS del repositorio.
4. Confirmar que no existen credenciales ni datos personales.
5. Ejecutar `tools\verify_project.bat`.

## Archivos grandes

Los modelos seleccionados caben dentro del límite de 100 MB por archivo de
GitHub. El dataset propio completo puede alojarse mediante Git LFS o en un
archivo de datos separado. No incluya el dataset público NGLD duplicado:
enlace su fuente oficial.

Si se usa Git LFS:

```powershell
git lfs install
git lfs track "data/multicamera_v1/images/**"
git add .gitattributes
```

## Publicación inicial

Reemplace `<URL_DEL_REPOSITORIO>`:

```powershell
git status
git add .
git commit -m "Entrega final VID-UVA v1.0.0"
git branch -M main
git remote add origin <URL_DEL_REPOSITORIO>
git push -u origin main
```

No ejecute `git add .` hasta revisar la salida de `git status`.

## Validación desde un clon limpio

```powershell
cd C:\
git clone <URL_DEL_REPOSITORIO> VID_AI_PRUEBA
cd VID_AI_PRUEBA
tools\setup_python.bat
tools\verify_project.bat
tools\run_app.bat
```

Si el dataset propio está separado, descárguelo antes de la verificación y
colóquelo según `data/README.md`.

## Release final

Crear la etiqueta `v1.0.0` y adjuntar:

- PDF final del informe.
- Paquete de firmware precompilado por placa.
- Manifiesto SHA-256.
- Enlace del dataset propio.
- Notas de versión con limitaciones conocidas.
