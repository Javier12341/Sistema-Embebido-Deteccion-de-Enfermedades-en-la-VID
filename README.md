# VID-UVA: detección de enfermedades en hojas de vid

Sistema multicámara de procesamiento digital de imágenes e inteligencia
artificial para clasificar hojas de vid en cinco categorías:

- `bacteriana`
- `mildiu`
- `oidio`
- `saludables`
- `no_hoja`

El proyecto integra una ESP32-S3-EYE con cámara OV2640, una ESP32-S3 N16R8
que recibe fotografías de un teléfono, una aplicación de escritorio PySide6
y modelos TensorFlow/Keras y TensorFlow Lite Micro. La inferencia puede
ejecutarse localmente sin servicios en la nube.

## Problema y solución

La identificación visual de enfermedades cambia con la iluminación, la cámara,
el fondo, el enfoque y la escala de la hoja. Una métrica alta sobre imágenes
públicas no garantiza el mismo resultado en un dispositivo embebido.

La solución implementa una cadena reproducible:

```text
adquisición -> control de calidad -> ROI -> redimensionamiento
-> cuantización o normalización -> inferencia -> registro de evidencia
```

Se conservan la procedencia, el espécimen, el dispositivo, el identificador de
fotograma, el modelo y su SHA-256 para poder reconstruir cada resultado.

## Funcionalidades

- Captura RGB565 y región de interés real en ESP32-S3-EYE.
- Transmisión MJPEG y configuración por API HTTP.
- Inferencia int8 con TensorFlow Lite Micro.
- Interfaz PySide6 con vista en vivo, imagen local e historial.
- Comparación entre inferencia embebida y modelo de computadora.
- Flujo iPhone-ESP32-S3 mediante una página web local.
- Clase `no_hoja` y advertencias de calidad.
- Registro en PNG, CSV y JSON con metadatos.
- Entrenamiento multicámara con validación agrupada por hoja.
- Firmwares y modelos recuperables mediante perfiles versionados.

## Modelos verificables

| Perfil | Arquitectura | Entrada | Formato | Macro F1 |
|---|---|---:|---|---:|
| Legacy 4 clases | MobileNetV2 | 160 x 160 | int8 | 95.44 % |
| EYE compacto V1 | MobileNetV2 alpha 0.35 | 128 x 128 | int8 | 79.52 % |
| Embebido V1 | MobileNetV2 alpha 0.75 | 160 x 160 | int8 | 87.17 % |
| Laptop robusto V1 | EfficientNetV2-B0 | 224 x 224 | float32 | 94.70 % |

Los protocolos de evaluación no son idénticos. Las versiones embebidas nuevas
usan validación cruzada agrupada de cinco particiones; el modelo robusto usa
un holdout agrupado. Consulte `docs/validation.md` y el informe final antes de
comparar cifras.

## Dataset unificado

La base de trabajo contiene 2,937 imágenes y 2,138 grupos de origen.

| Clase | Pública | ESP32-S3-EYE | iPhone 13 | Total |
|---|---:|---:|---:|---:|
| Bacteriana | 100 | 60 | 67 | 227 |
| Mildiu | 966 | 54 | 54 | 1,074 |
| Oídio | 400 | 54 | 34 | 488 |
| Saludables | 927 | 62 | 56 | 1,045 |
| No hoja | 0 | 52 | 51 | 103 |
| **Total** | **2,393** | **282** | **262** | **2,937** |

La sección pública deriva de
[Niphad Grape Leaf Disease Dataset (NGLD), versión 4](https://data.mendeley.com/datasets/8nnd2ypcv3/4),
DOI `10.17632/8nnd2ypcv3.4`, licencia CC BY 4.0. Las imágenes propias fueron
adquiridas con ESP32-S3-EYE e iPhone 13. La descripción de distribución,
licencias y reconstrucción está en `data/README.md`.

## Inicio rápido

Requisitos:

- Windows 10/11 de 64 bits.
- Python 3.11.
- ESP-IDF 6.0.2 para compilar firmware.

Preparar el entorno una sola vez:

```powershell
tools\setup_python.bat
```

Verificar archivos, modelos y manifiestos:

```powershell
tools\verify_project.bat
```

Abrir la aplicación:

```powershell
tools\run_app.bat
```

Clasificar una imagen desde terminal:

```powershell
python\.venv\Scripts\python.exe python\src\classify_tflite.py foto.jpg
```

## Dispositivos

### ESP32-S3-EYE

- Red: `VID-ESP32-EYE`
- Clave: `uva-esp32`
- Dirección: `http://192.168.4.1`

El firmware fuente está en `firmware/source`. Use los scripts de `tools` y
confirme siempre el puerto COM antes de flashear.

### ESP32-S3 N16R8 + teléfono

- Red: `VID-IPHONE-AI`
- Clave: `vid-uva-2026`
- Dirección: `http://192.168.4.1`

El proyecto está en `alternatives/ESP32_iPhone_AI`. El teléfono captura o
selecciona la imagen; la inferencia se ejecuta dentro de la ESP32-S3.

## Entorno utilizado

| Componente | Versión |
|---|---|
| Windows | 10 Pro 22H2, compilación 19045 |
| Python | 3.11.9 |
| TensorFlow / Keras | 2.21.0 / 3.15.0 |
| PySide6 | 6.11.1 |
| NumPy / Pillow | 2.4.6 / 12.3.0 |
| scikit-learn | 1.9.0 |
| ESP-IDF | 6.0.2 |
| TFLite Micro / ESP-NN | 1.3.7 / 1.2.3 |

Las versiones completas están fijadas en `python/requirements-lock.txt`.

## Organización

```text
VID_AI/
|-- alternatives/      Firmware ESP32-S3 + teléfono
|-- baselines/         Versiones estables de recuperación
|-- capture_station/   Aplicación de adquisición para colaboradores
|-- data/              Manifiestos y datos locales
|-- deliverables/      Informe y material de presentación
|-- docs/              Arquitectura, metodología y guías
|-- firmware/          Firmware ESP32-S3-EYE
|-- ml/                Configuración de entrenamiento multicámara
|-- models/            Catálogo y modelos publicados
|-- python/            Aplicación, pruebas y notebooks
|-- results/           Métricas y evidencia de evaluación
`-- tools/             Instalación, verificación, build y flash
```
