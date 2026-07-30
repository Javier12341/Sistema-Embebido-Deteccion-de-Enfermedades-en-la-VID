# Firmware ESP32-S3-EYE

## Contenido

- `source`: proyecto ESP-IDF.
- `bin`: binarios precompilados para la placa actual.

Configuración validada:

- ESP-IDF 6.0.2
- ESP32-S3-EYE
- Flash 8 MB
- PSRAM octal 8 MB
- Cámara OV2640
- XCLK 20 MHz
- Firmware `grape-ai-wifi-1.1.1`

## Compilar

```powershell
cd C:\VID_AI\firmware\source
idf.py build
```

El primer build descarga componentes fijados por `dependencies.lock`.

## Flashear

```powershell
idf.py -p COM9 flash
```

La versión actual usa el kernel ESP-NN optimizado. La variante ANSI C pendiente
debe tratarse como experimento diagnóstico y no sustituir el firmware estable
sin repetir las pruebas de aceptación.

