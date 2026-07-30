# Registro de limpieza y migración

Fecha: 19 de julio de 2026.

## Ruta final

```text
C:\VID_AI
```

La ruta anterior y la unión `C:\VID_ESP32` dejaron de ser necesarias. El
firmware ahora está suficientemente cerca de la raíz para evitar problemas de
longitud de rutas en ESP-IDF.

## Equivalencias

| Antes | Ahora |
|---|---|
| `00_documentacion` | `docs` |
| `01_base_datos\base_limpia_splits` | `data\splits` |
| `02_codigo_python\scripts` | `python\src` |
| `03_modelos` | `models` |
| firmware anidado | `firmware\source` |
| `binarios_flasheo` | `firmware\bin` |
| `05_resultados_metricas` | `results` por categoría |
| `06_herramientas` | `tools` |
| `07_pruebas_impresion` | `data\print_tests` |
| `08_capturas_esp32` | `data\captures` |

Las carpetas de capturas también se normalizaron a `images`, `metadata` y
`tensors`. El registro principal ahora se llama `captures.csv`.

## Elementos retirados

- `.venv`: aproximadamente 2.65 GB; contiene rutas locales y se regenera.
- `firmware\source\build`: aproximadamente 295 MB; salida de compilación.
- `managed_components`: aproximadamente 177 MB; ESP-IDF lo descarga desde el
  archivo de bloqueo.
- `__pycache__` y checkpoints temporales.
- Respaldos intermedios sustituidos por el código actual y auditorías.
- Lanzador y módulo de interfaz antiguos que abrían la misma aplicación.
- Dos PDF de impresión anteriores sustituidos por las versiones finales.
- Presets BSP de otras placas y un preset antiguo de ESP32-S3-EYE.

## Correcciones funcionales

- Se eliminaron rutas personales fijas de Python y notebooks.
- `prepare_dataset.py` ahora exige `--source` y no puede borrar todos los
  resultados del proyecto.
- Los manifiestos usan rutas relativas al proyecto.
- `create_grouped_splits.py` resuelve rutas relativas de forma portable.
- Se corrigió el nombre del CSV piloto usado por
  `train_camera_candidates.py`.
- Los resultados se separaron en `dataset`, `training`, `camera`, `parity` y
  `hardware`.
- Los notebooks encuentran automáticamente la raíz de `VID_AI`.
- Los lanzadores aceptan instalaciones con `python` o con `py`.

## Validaciones realizadas

- 2,393 imágenes comparadas por SHA-256, sin diferencias.
- 129 PNG, 125 RGB565 y 250 tensores comparados, sin diferencias.
- 125 pares de tensores ESP32/laptop idénticos.
- 129 registros y 116 hashes RGB565 únicos.
- Modelo TFLite idéntico al arreglo del firmware.
- 17 archivos Python con sintaxis válida.
- Dos notebooks ejecutados completos, con cero errores.
- Inferencia real por consola correcta.
- Evaluación TFLite completa: 97.23% de accuracy interna.
- Firmware recompilado desde cero con ESP-IDF 6.0.2.
- Binario principal: 4,148,544 bytes, con 34% libre en la partición.

El archivo `MANIFEST_SHA256.csv` permite verificar la integridad después de
copiar o descomprimir la entrega.

