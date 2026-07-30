# Registro de construccion

## Identidad

- Proyecto: `CONTINUAR_ESP32_IPHONE_WEB_V1`
- Aplicacion ESP-IDF: `vid_iphone_ai`
- Version: `1.1.0`
- Interfaz: identidad botanica premium compartida con la aplicacion de laptop
- Objetivo: ESP32-S3 generico N16R8
- ESP-IDF usado: `v6.0.2`
- Fecha de construccion: `2026-07-28`

## Hardware auditado

- Chip: ESP32-S3 revision 0.2
- CPU: doble nucleo, 240 MHz
- Flash: 16 MB
- PSRAM: 8 MB octal
- Puerto observado: COM13

## Modelo

- Archivo de referencia: `grape_leaf_mobilenetv2_int8.tflite`
- Tamano: 2,743,600 bytes
- SHA-256 TFLite:
  `A442E16BAFCE5F98EB3909DC82455508E5821474B92633D75501591B0B6BD77C`
- Entrada: `1 x 160 x 160 x 3`, RGB int8
- Clases: bacteriana, mildiu, oidio, saludables
- Operadores: Add, Conv2D, DepthwiseConv2D, FullyConnected, Mean, Mul,
  Softmax y Sub

## Firmware

- Binario: `firmware_bin\vid_iphone_ai.bin`
- Tamano: 3,708,864 bytes
- SHA-256:
  `297AD60228F603A44E13054824DA9B1AFE91E0A755315E388C0C35B2CC71E1DF`
- Particion: 8,388,608 bytes
- Espacio libre: 4,679,744 bytes, aproximadamente 56%

Los hashes de todos los artefactos se regeneran automaticamente en
`firmware_bin\sha256.csv` cada vez que se ejecuta `tools\build.ps1`.

## Estado de verificacion

- Compilacion completa: aprobada
- Comprobacion de tamano de particion: aprobada
- Sintaxis JavaScript embebida: aprobada
- Flujo web movil con imagen y respuesta simulada: aprobado
- Desbordamiento horizontal a 390 px, 430 px y 1,366 px: no detectado
- Recursos externos o CDN: ninguno
- Movimiento reducido (`prefers-reduced-motion`): implementado
- Flasheo de la version 1.0.0: realizado; el monitor detecto una validacion de
  cuantizacion demasiado estricta
- Firmware 1.0.1: corrige esa validacion y mantiene el preprocesamiento
  `pixel_uint8 - 128`
- Flasheo fisico 1.0.1 en COM13: aprobado
- Firmware 1.1.0: cambia unicamente la presentacion web; conserva el mismo
  recorte central, tensor RGB de 76,800 bytes, endpoints y modelo int8
- Compilacion fisica de firmware 1.1.0: aprobada
- Flasheo fisico 1.1.0 en COM13: aprobado
- Arranque fisico 1.1.0 y servidor HTTP: aprobados
- SSID observado: `VID-IPHONE-AI`
- Direccion observada: `http://192.168.4.1`
- Modelo inicializado: aprobado
- Escala de entrada observada: `1.0`
- Zero point observado: `-128`
- Arena usada observada: `939,540` bytes
- Calentamiento observado: `2,361` ms
