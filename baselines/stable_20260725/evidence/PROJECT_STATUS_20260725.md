# Estado técnico del proyecto

Fecha de corte: 19 de julio de 2026.

## Funciona

- Captura RGB565 de 240 x 240 en ESP32-S3-EYE.
- XCLK de cámara configurado a 20 MHz.
- Vista MJPEG por Wi-Fi.
- Interfaz PySide6 con video, diagnósticos, probabilidades e historial.
- Inferencia TFLite Micro en la placa.
- Inferencia TFLite en laptop sobre el mismo fotograma.
- Guardado de PNG, RGB565, tensores int8, JSON y CSV.
- Control de luz de la pantalla.
- Clasificación de imágenes locales.
- Firmware precompilado y proyecto ESP-IDF reproducible.

## Evidencia reciente

En 55 fotogramas nuevos y únicos:

| Motor | Accuracy | Macro F1 |
|---|---:|---:|
| ESP32 | 63.64% | 53.72% |
| Laptop | 69.09% | 67.94% |

Recall ESP32: bacteriana 100%, mildiu 0%, oídio 66.67% y saludables 88.89%.

En 60 inferencias de paridad:

- Tensor de entrada idéntico: 60 de 60.
- Clase coincidente: 19 de 60.
- Diferencia int8 máxima: 253.
- Modelo de laptop y firmware: idénticos por SHA-256.

## Problema abierto prioritario

La divergencia no proviene del fotograma, preprocesamiento, cuantización de
entrada ni de modelos diferentes. El próximo experimento debe compilar una
variante diagnóstica con `CONFIG_NN_ANSI_C=y`, sin el kernel optimizado
ESP-NN, y repetir bacteriana y mildiu con una imagen fija.

No conviene reentrenar antes de resolver esta paridad porque se mezclarían un
problema numérico embebido y un problema de generalización.

## Limitaciones académicas

- Muchas pruebas usan fotografías impresas, no hojas reales de campo.
- Varias capturas son fotogramas consecutivos de la misma imagen impresa.
- El indicador visual de calidad aún no está calibrado.
- La accuracy interna no demuestra precisión agronómica en Piura.
- La laptop tiende a clasificar hojas saludables como enfermas.
- El conjunto actual contiene diferencias de fondo e iluminación entre clases.

## Criterio para sustituir el modelo

Un modelo candidato debe mejorar al menos cinco puntos de macro F1 en capturas
independientes de cámara y mantener recall mínimo de 70% en cada clase.

