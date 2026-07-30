# Conjunto de cámara

Este directorio prepara datos independientes obtenidos con la ESP32-S3-EYE.
No sustituye ni modifica `data/splits`.

Reglas:

1. Use una fila del manifiesto por fotograma RGB565 único.
2. Todas las capturas de una misma hoja usan el mismo `specimen_id`.
3. Todas las capturas de una misma fotografía impresa usan el mismo
   `source_image_id`.
4. Un `specimen_id` o `source_image_id` solo puede pertenecer a un split.
5. `no_hoja` incluye papel vacío, objetos, manos, fondos y escenas sin hojas.
6. Separe train/val/test antes de aplicar aumentación.
7. Conserve el fotograma completo, el ROI exacto y los parámetros del sensor.

Objetivo piloto: 30 observaciones independientes por clase. Objetivo final:
100 por clase y 100 negativos variados para `no_hoja`.
