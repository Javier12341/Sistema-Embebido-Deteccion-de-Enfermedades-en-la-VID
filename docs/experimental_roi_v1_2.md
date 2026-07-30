# Perfil experimental ROI v1.2

## Proposito

Esta version agrega adquisicion controlada sin reemplazar la linea base estable.
El firmware y el modelo estables permanecen archivados en
`baselines/stable_20260725`.

Los cambios experimentales son reversibles:

- `roi_enabled=false` reproduce la inferencia sobre el fotograma completo.
- `roi_enabled=true` recorta la region configurada antes de redimensionar a
  `160x160`.
- El modelo TFLite int8 no cambia.
- El perfil `optimized` usa ESP-NN.
- El perfil `ansi` desactiva ESP-NN para diagnosticar la divergencia numerica.

## ROI inicial

El ROI recomendado para una camara de `240x240` es:

```text
x=32
y=40
width=176
height=176
```

La interfaz muestra el fotograma completo, oscurece el exterior del ROI y
calcula la calidad sobre el recorte exacto. La hoja debe ocupar entre 65% y
90% del ROI y ninguna fuente LED directa debe quedar dentro.

## API

Se mantienen los endpoints existentes y se agregan:

```text
GET  /api/v1/inference-roi.rgb565?id=N
GET  /api/v1/sensor
POST /api/v1/sensor
```

`POST /api/v1/settings` acepta:

```json
{
  "roi": {
    "enabled": true,
    "x": 32,
    "y": 40,
    "width": 176,
    "height": 176
  }
}
```

El endpoint de ROI devuelve exactamente los pixeles RGB565 usados para crear
el tensor de inferencia. El `frame_id` solicitado debe coincidir con la
prediccion; si ya fue reemplazado, el servidor responde con error.

## Controles del sensor

La interfaz consulta en tiempo de ejecucion los controles V4L2 que realmente
expone el OV2640. No se supone que todos esten disponibles. Los controles
solicitados son brillo, contraste, saturacion, balance de blancos automatico,
ganancia, exposicion automatica y exposicion absoluta.

Cada ajuste debe probarse con una tarjeta gris o carta de color y quedar
registrado junto con la captura. XCLK permanece en 20 MHz.

## Capturas

Una captura nueva conserva:

- fotograma completo PNG y RGB565;
- ROI exacto PNG y RGB565;
- tensor int8 de entrada;
- predicciones ESP32 y laptop;
- ROI y controles del sensor;
- `source_image_id` y `specimen_id`;
- version de firmware y SHA-256 del modelo.

La aplicacion advierte antes de guardar nuevamente el mismo `frame_id`.
`no_hoja` es una etiqueta real valida para construir la quinta clase de
rechazo, no una salida inventada por umbral.

## Compilacion

Abrir ESP-IDF PowerShell y ejecutar desde la raiz del proyecto:

```powershell
.\tools\build_firmware_profiles.ps1 -Profile optimized
.\tools\build_firmware_profiles.ps1 -Profile ansi
```

ESP-NN queda fijado en `1.2.3` para reproducir la linea base. No cambiar la
version sin crear otro perfil y registrar hashes.

## Prueba de paridad

La laptop debe ejecutar el modelo con
`BUILTIN_WITHOUT_DEFAULT_DELEGATES`. XNNPACK queda desactivado para esta
comparacion porque puede producir una salida int8 distinta aun cuando el tensor
de entrada sea identico. La aplicacion registra el backend utilizado en cada
captura nueva.

1. Cargar temporalmente el perfil `ansi`.
2. Reunir al menos 20 fotogramas con
   `python\src\validate_esp32_parity.py`.
3. Exigir entrada identica, misma clase y diferencia maxima de dos unidades
   int8.
4. Repetir con `optimized`.

Si ANSI coincide y ESP-NN no, el error esta en la ruta optimizada. Si ambos
difieren, revisar byte order RGB565, recorte, resize y cuantizacion.

## Criterios para reemplazar la linea base

No se promueve un modelo nuevo hasta cumplir simultaneamente:

- macro F1 de camara al menos cinco puntos superior;
- recall minimo de 70% por cada clase de hoja;
- rechazo de `no_hoja` de al menos 90%;
- paridad ESP32/laptop dentro de dos unidades int8;
- firmware menor de 6 MB;
- inferencia menor de 3 segundos;
- diez minutos sin reinicios.

## Correccion ANSI 1.2.1

El perfil ANSI tarda aproximadamente 11 segundos por inferencia. En v1.2 la
tarea JPEG compartia el nucleo 1 con la inferencia y quedaba sin ejecutar
durante ese intervalo. V1.2.1 conserva la IA en el nucleo 1 y mueve la vista
previa al nucleo 0.

La interfaz complementaria:

- desactiva el analisis automatico cuando detecta latencias mayores de 5 s;
- usa 5 FPS y calidad JPEG minima 45 para el diagnostico;
- espera hasta 20 s antes de declarar caido el flujo MJPEG;
- separa registro y controles en pestanas para no recortar el visor;
- incorpora `Restablecer ROI`;
- mantiene vivo el trabajador si una consulta de evidencia falla.
