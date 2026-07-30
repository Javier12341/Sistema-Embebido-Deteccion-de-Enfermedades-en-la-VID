# Prueba embebida multicamara V1

## Estado

El mismo candidato int8 de cinco clases fue compilado y probado en:

- ESP32-S3-EYE, 8 MB flash y 8 MB PSRAM, observada en COM12.
- ESP32-S3 N16R8, 16 MB flash y 8 MB PSRAM, observado en COM13.

Este perfil es experimental. Sirve para integración física, comparación de
paridad y toma de decisiones. No sustituye al modelo `legacy_v1`.

## Modelo

- ID: `multicamera5_mnv2_160_a075_fold0_exp`
- Arquitectura: MobileNetV2, `alpha=0.75`
- Entrada: `160 x 160 x 3`, RGB int8
- Clases: bacteriana, mildiu, oidio, saludables y no_hoja
- Tamaño: 1,772,432 bytes
- SHA-256:
  `4D03F8FA4FB5E382AB162DD294AC7D60986EB5AD6021CDAC3C1F05B7560DEBC3`
- Fuente: fold 0 del entrenamiento agrupado multicámara

La conversión usada por ambos firmwares es exactamente `pixel_uint8 - 128`.
Se comprobó que coincide con la cuantización del modelo para los 256 niveles.

## Resultados físicos

| Medición | ESP32-S3-EYE | ESP32-S3 N16R8 |
|---|---:|---:|
| Firmware | 3,181,392 B | 2,738,656 B |
| Partición | 6,291,456 B | 8,388,608 B |
| Arena reservada | 2,621,440 B | 2,621,440 B |
| Arena usada | 909,692 B | 909,684 B |
| Calentamiento | 1,226 ms | 1,742 ms |
| Inferencia observada | 1,591-1,607 ms | pendiente de prueba HTTP |

Los dos equipos arrancaron sin errores de operador, memoria o tensor.

## Compilar

Desde PowerShell:

```powershell
cd C:\VID_AI
.\tools\build_embedded_experiments.ps1 -Target both
```

El constructor inserta temporalmente el modelo experimental y siempre restaura
los fuentes legacy al finalizar.

## Flashear

EYE:

```powershell
.\tools\flash_embedded_experiment.ps1 -Target eye -Port COM12
```

S3 N16R8:

```powershell
.\tools\flash_embedded_experiment.ps1 -Target s3 -Port COM13
```

El script solicita confirmar la placa y escribir `FLASH`.

## Usar

EYE:

- Red: `VID-ESP32-EYE`
- Clave: `uva-esp32`
- API: `http://192.168.4.1/api/v1/status`
- Interfaz: `C:\VID_AI\tools\OPEN_APP.bat`

S3 con iPhone:

- Red: `VID-IPHONE-AI`
- Clave: `vid-uva-2026`
- Web: `http://192.168.4.1`

En la interfaz de laptop se puede seleccionar
`Paridad ESP32 5 clases (experimental)` para usar exactamente el TFLite de las
placas.

## Restaurar

La EYE conserva el firmware anterior en:

`C:\VID_AI\firmware\bin`

El S3 conserva el firmware anterior en:

`C:\VID_AI\alternatives\ESP32_iPhone_AI\firmware_bin`

No se deben presentar las métricas de este candidato como resultado final. La
validación cruzada int8 obtuvo macro F1 de 0.7515 en EYE y 0.6996 en iPhone;
falló los criterios de recall para algunas enfermedades. La siguiente mejora
debe centrarse en procesamiento de color, normalización de iluminación y QAT,
manteniendo exactamente los mismos grupos de validación.
