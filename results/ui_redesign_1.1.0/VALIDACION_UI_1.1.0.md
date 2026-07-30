# Validacion del rediseno VID 1.1.0

Fecha: 2026-07-28

## Alcance

- Aplicacion PySide6 de laptop.
- Interfaz web alojada en el ESP32-S3.
- Cambios exclusivamente visuales y de animacion.
- Sin cambios en el modelo, preprocesamiento, endpoints ni almacenamiento.

## Integridad

- Modelo int8 SHA-256:
  `A442E16BAFCE5F98EB3909DC82455508E5821474B92633D75501591B0B6BD77C`
- Firmware 1.1.0 SHA-256:
  `297AD60228F603A44E13054824DA9B1AFE91E0A755315E388C0C35B2CC71E1DF`
- Firmware 1.1.0: 3,708,864 bytes.
- Particion de aplicacion: 8,388,608 bytes.
- Espacio libre: 4,679,744 bytes (56%).

## Pruebas aprobadas

- Cuatro pruebas unitarias de ROI, RGB565 y almacenamiento.
- Carga y cierre de la aplicacion PySide6 instalada.
- Render de laptop a 1,120 x 720, 1,420 x 900 y 1,920 x 1,080.
- Sintaxis JavaScript embebida.
- Cuatro controles web conservados.
- Canvas de inferencia conservado en 160 x 160 RGB.
- Sin recursos externos, CDN ni fuentes remotas.
- Sin desbordamiento horizontal a 390 x 844, 430 x 932 y 1,366 x 768.
- Compilacion ESP-IDF 6.0.2 y validacion de particion.
- Flasheo fisico y verificacion de escritura en COM13.
- Arranque de firmware 1.1.0, PSRAM de 8 MB, modelo int8 y servidor HTTP.

## Recuperacion

La version anterior, los archivos fuente previos y sus hashes se conservan en:

`C:\VID_AI\baselines\ui_pre_redesign_20260728`

La version 1.1.0 fue flasheada y arranco correctamente. Falta solamente la
prueba manual de captura e inferencia desde Safari para cerrar la aceptacion
visual en el dispositivo real.
