# VID AI

Sistema académico para clasificar enfermedades en hojas de vid con Python,
TensorFlow Lite y una ESP32-S3-EYE.

Clases:

- `bacteriana`
- `mildiu`
- `oidio`
- `saludables`

## Estado

La aplicación de laptop, la cámara, el servidor Wi-Fi, el guardado de evidencia
y la inferencia embebida están funcionales. La paridad numérica entre
TensorFlow Lite Micro y TensorFlow Lite de laptop aún está en diagnóstico.

Antes de trabajar, leer [START_HERE.md](START_HERE.md) y
[PROJECT_STATUS.md](PROJECT_STATUS.md).
La limpieza y los cambios de rutas están registrados en
[docs/MIGRATION.md](docs/MIGRATION.md).

## Estructura

```text
VID_AI/
|-- data/       Dataset, capturas y material de impresión
|-- docs/       Metodología, arquitectura, guías y auditorías
|-- firmware/   Fuente ESP-IDF y binarios precompilados
|-- models/     Modelos Keras y TFLite
|-- python/     Aplicación, entrenamiento, evaluación y notebooks
|-- results/    Métricas separadas por propósito
|-- tools/      Lanzadores y verificadores
|-- README.md
|-- START_HERE.md
`-- PROJECT_STATUS.md
```

## Accesos rápidos

- Preparar Python: `tools\setup_python.bat`
- Abrir aplicación: `tools\run_app.bat`
- Verificar entrega: `tools\verify_project.bat`
- Abrir ESP-IDF: `tools\open_idf.bat`
- Compilar firmware: `tools\build_firmware.bat`
- Flashear binario: `tools\flash_prebuilt_COM9.bat`
- Validar paridad: `tools\parity_check.bat`

La placa crea `VID-ESP32-EYE`, clave `uva-esp32`, en `192.168.4.1`.
Los lanzadores nunca cambian la red Wi-Fi de Windows automáticamente.
