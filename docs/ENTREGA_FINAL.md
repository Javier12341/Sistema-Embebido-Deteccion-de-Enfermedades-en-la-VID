# Lista de entrega final

## 1. Repositorio actualizado: 35 %

- [x] Código dividido por función y plataforma.
- [x] Aplicación PySide6 reproducible.
- [x] Firmwares ESP32-S3-EYE y ESP32-S3 N16R8.
- [x] Scripts de instalación, verificación, compilación y flasheo.
- [x] Modelos seleccionados con SHA-256.
- [x] Manifiesto maestro y documentación del dataset.
- [x] README con problema, solución, objetivos, limitaciones y versiones.
- [x] Enlace y licencia del dataset público.
- [ ] Crear el repositorio remoto de GitHub.
- [ ] Subir o enlazar el archivo de imágenes propias.
- [ ] Ejecutar un clon limpio en una segunda carpeta.
- [ ] Crear la versión `v1.0.0` o el release final.

No se deben subir `.venv`, carpetas `build`, cachés, puertos COM personales,
credenciales de cuentas ni archivos temporales.

## 2. Video explicativo: 15 %

- [ ] Grabar a 1920 x 1080; mínimo aceptable 1280 x 720.
- [ ] Iniciar desde una computadora y mostrar la interfaz en pantalla.
- [ ] Mostrar brevemente la estructura física y ambas placas.
- [ ] Ejecutar una clasificación local.
- [ ] Ejecutar una inferencia con ESP32-S3-EYE.
- [ ] Ejecutar el flujo teléfono-ESP32-S3.
- [ ] Mostrar historial, ROI, probabilidades y clase `no_hoja`.
- [ ] Presentar métricas, limitaciones y trabajo futuro.
- [ ] Verificar audio, texto legible y ausencia de contraseñas privadas.

Use `docs/GUIA_VIDEO_FINAL.md` como guion.

## 3. Informe Word: 25 %

- [x] Estructura adaptada a la plantilla del docente.
- [x] Versión principal redactada en LaTeX.
- [x] PDF compilado y revisado visualmente.
- [x] Figuras nítidas, tablas, métricas y referencias recíprocas.
- [ ] Convertir la versión aprobada a Word respetando la plantilla.
- [ ] Abrir el Word final y verificar 100 % de páginas.
- [ ] Entregar el Word únicamente en Classroom, no en GitHub.

## 4. Exposición personal: 25 %

Cada integrante debe dominar:

- problema y objetivo;
- composición y división agrupada del dataset;
- ROI, RGB565, RGB888, redimensionamiento e int8;
- MobileNetV2 y EfficientNetV2-B0;
- métricas: accuracy, recall, macro F1 y matriz de confusión;
- hardware y memoria;
- resultados, limitaciones y mejoras.

## Verificación final

Desde la raíz del proyecto:

```powershell
tools\verify_project.bat
```

Después de publicar:

1. Clonar el repositorio en una carpeta nueva.
2. Ejecutar `tools\setup_python.bat`.
3. Ejecutar `tools\verify_project.bat`.
4. Abrir la aplicación con `tools\run_app.bat`.
5. Clasificar una imagen incluida como ejemplo.
