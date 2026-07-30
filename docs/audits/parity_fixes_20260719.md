# Correcciones de interfaz y paridad - 19 de julio de 2026

## Objetivo

Esta version prepara el sistema para descubrir por que TensorFlow Lite Micro
en la ESP32-S3-EYE y TensorFlow Lite en la laptop pueden producir resultados
distintos sobre una misma captura.

No se cambio el modelo. Primero se verifica la cadena completa de entrada y
salida; despues se decidira si corresponde desactivar ESP-NN o reentrenar.

## Cambios realizados

### Interfaz

- Se fijo una paleta clara independiente del tema de Windows.
- Los nombres y porcentajes de las cuatro clases ahora son visibles.
- Las acciones, la etiqueta real, el origen y las notas estan en grupos
  separados.
- El panel de paridad muestra por separado la entrada y la salida.
- El historial permite seleccionar una captura y corregir su etiqueta.
- La LCD inicia al `45%` para reducir reflejos.

### Calidad de imagen

La nitidez se calcula dentro del `72%` central, que coincide con la guia de
encuadre. Una captura se marca no apta cuando presenta oscuridad, exceso de
luz, sombras, zonas quemadas, contraste insuficiente o desenfoque.

Una captura no apta se puede guardar como evidencia, pero no debe usarse como
acierto o error del clasificador.

### Evidencia guardada

Cada nueva captura crea:

```text
data/captures/images/          PNG visible
data/captures/rgb565/            fotograma binario exacto
data/captures/tensors/esp32/    entrada usada por TFLite Micro
data/captures/tensors/laptop/   entrada reconstruida por Python
data/captures/metadata/         detalle JSON de la prueba
```

El CSV agrega hashes FNV-1a, igualdad de entrada, diferencias int8, calidad,
fuente y rutas de todos los archivos.

La entrega limpia conserva únicamente `captures.csv`; el respaldo intermedio del esquema anterior se retiró por estar sustituido.

### Firmware

El firmware `grape-ai-wifi-1.1.0` agrega:

```text
GET /api/v1/inference-input.int8?id=N
```

La respuesta contiene exactamente `76 800` valores int8 en orden NHWC para
una entrada `1x160x160x3`. El endpoint solo entrega el tensor si pertenece al
`frame_id` solicitado.

## Estado verificado

- Compilacion ESP-IDF 6.0.2 completada.
- Binario de aplicacion: `4 148 304` bytes.
- Espacio libre en la particion: `34%`.
- Flasheo y verificacion de hashes completados en `COM9`.
- Camara OV2640 detectada y captura `240x240` iniciada.
- Modelo calentado en aproximadamente `1.62 s`.
- SoftAP `VID-ESP32-EYE` activo en `192.168.4.1`.
- Inferencia automatica observada por monitor serial.
- Interfaz renderizada y revisada a `1420x900`.
- Escritura y reetiquetado de evidencia probados.

## Proxima prueba

1. Conectar manualmente Windows a `VID-ESP32-EYE`.
2. Abrir `tools\abrir_interfaz_esp32.bat`.
3. Comprobar que el panel diga `Entrada IA: IDENTICA`.
4. Probar una sola imagen impresa, centrada y sin reflejos.
5. Seleccionar la etiqueta real antes de guardar.
6. Repetir con bacteriana, mildiu, oidio y saludable.
7. Ejecutar `tools\validar_paridad_esp32.bat`.

La prueba automatizada solo se aprueba cuando:

- `100%` de las entradas int8 son identicas.
- `100%` de las clases ESP32/laptop coinciden.
- La diferencia maxima de salida es menor o igual a `2`.

Si la entrada es identica pero la salida no cumple, la siguiente comparacion
sera ESP-NN optimizado frente a kernels de referencia. Si ambas salidas
coinciden y la etiqueta sigue siendo incorrecta, el problema ya corresponde
a la generalizacion del modelo y a la base de capturas de camara.
