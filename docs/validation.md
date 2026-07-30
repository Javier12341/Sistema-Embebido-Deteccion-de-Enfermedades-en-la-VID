# Estado de validación técnica

Fecha de validación: 19 de julio de 2026.

## Firmware instalado

- Placa: ESP32-S3-EYE, revisión de silicio 0.2.
- Puerto de programación verificado: `COM9`.
- Flash: 8 MB.
- PSRAM octal: 8 MB.
- Firmware: ESP-IDF 6.0.2.
- Aplicación: `esp32_s3_eye_grape_ai.bin`.
- Tamaño: 4 147 120 bytes.
- Hash de validación del binario: válido.
- Partición de aplicación: 6 MB; aproximadamente 34% libre.

## Arranque observado por monitor serial

- LCD `240x240` inicializada y usada como luz blanca.
- Cámara OV2640 detectada.
- Captura RGB565 `240x240` iniciada.
- Modelo int8 de 2 743 600 bytes cargado.
- Tensor arena: 939 544 de 1 572 864 bytes.
- Entrada: `160x160x3`, int8, escala `1.0`, punto cero `-128`.
- Salida: cuatro clases, int8, escala `0.00390625`, punto cero `-128`.
- Calentamiento del modelo: aproximadamente 1.6 s.
- Inferencias automáticas observadas: aproximadamente 1.8 s.
- SoftAP `VID-ESP32-EYE` iniciado en `192.168.4.1`.
- API HTTP iniciada en el puerto 80.
- MJPEG iniciado en el puerto 81.

Durante la primera prueba, la tarea del segundo servidor HTTP no pudo reservar
su pila en memoria interna. Se corrigió ubicando únicamente la pila del
servidor MJPEG en PSRAM. El firmware se recompiló, se volvió a grabar y arrancó
sin abortos.

### Prueba continua

Se mantuvo el monitor serial abierto durante 600 segundos con captura e
inferencia automática:

- Inferencias completadas: 101.
- Abortos: 0.
- Reinicios: 0.
- Líneas de error: 0.
- Pérdida del puerto serial: 0.

## Aplicación Python

- Entorno virtual verificado con `pip check`: sin dependencias rotas.
- PySide6 6.11.1 instalado.
- Importación de diez módulos principales: correcta.
- Arranque y cierre de trabajadores en modo de prueba: correcto.
- Carga del TFLite desde una ruta con `ñ`: correcta mediante `model_content`.
- Interfaz revisada en `1420x900` y `1120x720`.
- Clasificación local comprobada con tres imágenes existentes:

| Imagen de control | Resultado | Confianza |
|---|---|---:|
| Bacterial Leaf Spot | bacteriana | 99.61% |
| Downy Mildew | mildiu | 99.61% |
| Oidio | oidio | 97.66% |

Estas tres comprobaciones verifican el funcionamiento del software; no
constituyen una medición de precisión independiente.

## Auditoría y metodología

- 2 393 imágenes limpias auditadas.
- 2 074 grupos visuales.
- 307 grupos contienen más de una imagen.
- Cero grupos visuales compartidos entre `train`, `val` y `test`.
- Reparto estratificado por clase: 70% / 15% / 15%.
- Guardado de capturas PNG y CSV probado.
- Generación de matriz de confusión y macro F1 probada.
- Comparación de modelos TFLite probada.

## Validación que se ejecuta durante la demostración

La laptop dispone de un solo adaptador Wi-Fi. Para no interrumpir la conexión a
Internet durante el desarrollo, la prueba de 20 pares exactos se ejecuta cuando
el operador decide conectarse manualmente a `VID-ESP32-EYE`.

Procedimiento:

1. Conectar Windows manualmente a `VID-ESP32-EYE`.
2. Ejecutar `tools\validar_paridad_esp32.bat`.
3. Exigir 100% de coincidencia de clase.
4. Exigir diferencia máxima de dos unidades int8.
5. Conservar los CSV y JSON creados en `results`.

El lanzador no cambia la red de Windows automáticamente.
