# Auditoria para despliegue en ESP32-S3-EYE

Fecha: 11/07/2026

## Modelo auditado

Archivo:

```text
C:\VID_AI\models\grape_leaf_mobilenetv2_int8.tflite
```

Resumen:

- Arquitectura base: MobileNetV2.
- Formato: TensorFlow Lite int8.
- Tamano del archivo: `2,743,600 bytes` (`2.617 MiB`).
- Entrada: `[1, 160, 160, 3]`, tipo `int8`.
- Salida: `[1, 4]`, tipo `int8`.
- Clases: `bacteriana`, `mildiu`, `oidio`, `saludables`.
- Accuracy reportada en test para TFLite int8: `97.23%`.

## Cuantizacion

Entrada:

```text
scale = 1.0
zero_point = -128
```

Interpretacion practica:

- La camara entrega pixeles RGB en rango aproximado `0..255`.
- El modelo no espera floats normalizados `0..1`.
- El valor que entra al tensor debe calcularse como:

```text
pixel_int8 = pixel_uint8 - 128
```

Salida:

```text
scale = 0.00390625
zero_point = -128
```

Interpretacion practica:

```text
score = (salida_int8 - (-128)) * 0.00390625
```

## Operaciones internas

El modelo tiene `67` operaciones:

| Operacion | Cantidad |
| --- | ---: |
| `CONV_2D` | 35 |
| `DEPTHWISE_CONV_2D` | 17 |
| `ADD` | 10 |
| `FULLY_CONNECTED` | 1 |
| `MEAN` | 1 |
| `MUL` | 1 |
| `SOFTMAX` | 1 |
| `SUB` | 1 |

Lectura:

- No aparecen operaciones personalizadas.
- No aparecen operaciones raras de postprocesamiento.
- Es una lista compatible con un port razonable a TensorFlow Lite Micro.
- Para iniciar se puede usar `AllOpsResolver`.
- Para optimizar firmware despues, se puede registrar solo:
  `Add`, `Conv2D`, `DepthwiseConv2D`, `FullyConnected`, `Mean`, `Mul`, `Softmax`, `Sub`.

## Memoria estimada

Datos del archivo:

- Buffers constantes del modelo: `2.158 MiB`.
- Suma simple de tensores runtime estimados: `3.576 MiB`.
- Suma total de tensores del interprete en laptop: `5.734 MiB`.

Importante:

- La suma de tensores no equivale exactamente al `tensor_arena` final de TFLite Micro, porque TFLite Micro reutiliza memoria entre capas.
- Aun asi, indica que el modelo probablemente debe usar PSRAM; no conviene depender solo de la RAM interna.
- La ESP32-S3-EYE probada tiene `8 MB` de PSRAM, por lo que una primera prueba es viable.

## Computo estimado

Operaciones de multiplicacion-acumulacion aproximadas:

- Total: `152.81 MMAC`.
- `CONV_2D`: `142.23 MMAC`.
- `DEPTHWISE_CONV_2D`: `10.57 MMAC`.
- `FULLY_CONNECTED`: `0.01 MMAC`.

Lectura:

- El modelo no es pequeno.
- Puede ser suficiente para una inferencia por boton o cada cierto intervalo.
- No se debe esperar clasificacion fluida a 25 FPS.
- El tiempo real debe medirse en placa con `esp_timer_get_time()` alrededor de `Invoke()`.

## Impacto en flash

La prueba actual de camara a pantalla genero:

```text
display_camera_new.bin = 0x8a220 bytes
```

El modelo pesa aproximadamente `2.62 MiB`, y TensorFlow Lite Micro agregara codigo adicional al firmware.

Conclusion:

- La particion default de `1 MB` no sirve para integrar la IA.
- La flash fisica de la placa es de `8 MB`, asi que si hay espacio.
- Se necesita una tabla de particiones personalizada, por ejemplo con una app de `5 MB` o mas.

## Preprocesamiento embebido requerido

La camara ya fue validada con:

- Sensor: OV2640.
- Resolucion del ejemplo: `240x240`.
- Formato de trabajo: `RGB565`.
- Pantalla: `240x240`.

Flujo recomendado:

1. Capturar frame `240x240 RGB565`.
2. Redimensionar a `160x160`.
3. Convertir cada pixel de `RGB565` a `RGB888`.
4. Convertir a int8 con `pixel_int8 = pixel_uint8 - 128`.
5. Ejecutar inferencia.
6. Convertir salida int8 a porcentaje.
7. Mostrar clase y confianza en la LCD.

## Recomendacion tecnica

Este modelo actual se debe portar primero como prueba base.

Motivos:

- Ya esta entrenado y evaluado.
- Ya esta cuantizado a int8.
- No usa operaciones personalizadas.
- La placa tiene PSRAM suficiente para intentar la prueba.

Pero no deberia considerarse automaticamente el modelo final.

Riesgos:

- El archivo es grande para firmware embebido.
- El costo computacional es alto para una placa pequena.
- La inferencia puede tardar demasiado si no aprovecha bien kernels optimizados.
- El modelo fue entrenado con imagenes de dataset, no necesariamente con capturas reales de la camara de la ESP32-S3-EYE.

## Resultado real en ESP32-S3-EYE

La primera integracion embebida ya fue ejecutada en la placa ESP32-S3-EYE.

Proyecto:

```text
C:\VID_AI\firmware\esp32_s3_eye_grape_ai
```

Configuracion usada:

- ESP-IDF `v6.0.2`.
- BSP `espressif/esp32_s3_eye`.
- TFLite Micro `espressif/esp-tflite-micro`.
- Flash configurada a `8 MB`.
- PSRAM octal configurada a `8 MB`, `80 MHz`.
- Particion de app personalizada: `6 MB`.
- Modelo embebido como arreglo C++.
- Tensor arena reservada en PSRAM: `5 MB`.

Mediciones obtenidas por monitor serial:

| Medida | Resultado |
| --- | ---: |
| Tamano del binario final | `0x34e670` bytes |
| Espacio libre en particion de app | `45%` |
| Modelo embebido | `2,743,600 bytes` |
| Tensor arena usada | `939,540 bytes` |
| Inferencia dummy | `~1,655 ms` |
| Inferencia con frame de camara | `~1,646` a `1,650 ms` |

Interpretacion:

- El modelo si cabe en flash con una tabla de particiones adecuada.
- El modelo si ejecuta en la ESP32-S3-EYE usando PSRAM.
- La memoria real usada por TFLite Micro fue menor que la estimacion inicial.
- La velocidad no sirve para clasificar a 25 FPS, pero si sirve para una demostracion por intervalos o por boton.
- Para campo, una inferencia cada algunos segundos puede ser aceptable si el usuario apunta la camara a la hoja y espera el resultado.

El firmware actual realiza:

```text
frame 240x240 RGB565 -> recorte central -> resize 160x160 -> RGB888 -> int8 -> inferencia -> LCD
```

Nota academica:

Estas mediciones validan factibilidad embebida, no exactitud agronomica. La exactitud debe evaluarse despues con hojas reales, etiquetas conocidas, matriz de confusion y pruebas bajo distintas condiciones de luz.

## Siguiente paso propuesto

1. Probar la placa apuntando a hojas reales de cada clase.
2. Registrar prediccion, porcentaje, iluminacion y distancia.
3. Comparar esas predicciones contra etiquetas conocidas.
4. Ajustar preprocesamiento si la imagen de la camara difiere mucho del dataset.
5. Decidir si el modelo actual basta para la presentacion o si conviene entrenar uno mas liviano.

Si esta prueba falla por memoria o lentitud, se entrenara una version liviana:

- entrada `96x96` o `128x128`;
- MobileNetV2 con `alpha=0.35`, MobileNetV3Small, EfficientNetLite0 reducido o CNN propia compacta;
- cuantizacion int8 completa;
- comparacion academica contra el modelo actual.

## Referencia de integracion

El componente oficial actual para ESP-IDF es:

```text
espressif/esp-tflite-micro
```

Comando documentado por Espressif:

```powershell
idf.py add-dependency "espressif/esp-tflite-micro^1.3.7"
```

Fuente: https://components.espressif.com/components/espressif/esp-tflite-micro
