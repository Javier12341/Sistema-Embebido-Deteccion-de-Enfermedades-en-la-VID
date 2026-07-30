# Primer entrenamiento base - MobileNetV2

## Configuracion

- Modelo base: `MobileNetV2` con pesos de ImageNet.
- Tamano de entrada: `160x160 RGB`.
- Clases: `bacteriana`, `mildiu`, `oidio`, `saludables`.
- Dataset limpio: `2393` imagenes unicas.
- Division: `70%` entrenamiento, `15%` validacion, `15%` prueba.
- Entrenamiento en dos fases:
  - Fase 1: MobileNetV2 congelado.
  - Fase 2: fine-tuning parcial del modelo base.
- Manejo de desbalance: `class_weight`.
- Aumentacion de datos: aplicada solo durante entrenamiento.

## Resultado en el conjunto de prueba

| Clase | Precision | Recall | F1-score | Soporte |
| --- | ---: | ---: | ---: | ---: |
| bacteriana | 0.8333 | 1.0000 | 0.9091 | 15 |
| mildiu | 1.0000 | 0.9315 | 0.9645 | 146 |
| oidio | 0.8676 | 0.9833 | 0.9219 | 60 |
| saludables | 1.0000 | 0.9929 | 0.9964 | 140 |

Metricas globales:

- Accuracy: `0.9668`.
- Macro F1-score: `0.9480`.
- Weighted F1-score: `0.9675`.

## Lectura de la matriz de confusion

El modelo tuvo `349` aciertos sobre `361` imagenes de prueba.

Errores observados:

- `8` imagenes reales de `mildiu` fueron clasificadas como `oidio`.
- `2` imagenes reales de `mildiu` fueron clasificadas como `bacteriana`.
- `1` imagen real de `oidio` fue clasificada como `bacteriana`.
- `1` imagen real de `saludables` fue clasificada como `oidio`.

La confusion mas importante esta entre `mildiu` y `oidio`, lo cual es esperable
porque ambas enfermedades pueden generar patrones visuales similares sobre la
hoja.

## Analisis de sobreajuste

Durante la primera fase, la validacion subio de forma estable hasta alrededor de
`91.6%`. Al iniciar el fine-tuning hubo una caida temporal de validacion, pero
luego el modelo se recupero y alcanzo `96.37%` en validacion.

La accuracy final de entrenamiento fue mayor que la de validacion, lo que indica
cierta diferencia normal entre entrenamiento y validacion, pero no se observa un
sobreajuste severo porque el conjunto de prueba tambien mantiene un rendimiento
alto (`96.68%`).

## Limitaciones

- La clase `bacteriana` tiene solo `100` imagenes unicas en total y `15` en test;
  por eso sus metricas pueden cambiar bastante si se agregan mas imagenes.
- Las imagenes parecen tomadas en condiciones controladas, con fondo claro. Para
  validar generalizacion en campo se necesitan fotos propias con iluminacion y
  fondos reales.
- El resultado todavia no demuestra rendimiento en ESP32; eso requiere exportar
  y cuantizar el modelo a TFLite int8.

## Siguiente paso recomendado

1. Guardar este modelo como primera linea base.
2. Exportar una version TFLite para pruebas en laptop.
3. Comparar contra una arquitectura mas pequena, por ejemplo MobileNetV3Small o
   una CNN propia compacta.
4. Agregar imagenes reales de la region Piura para medir generalizacion.

## Exportacion TFLite

Se exportaron dos versiones:

| Modelo | Tamano aproximado | Uso recomendado |
| --- | ---: | --- |
| `grape_leaf_mobilenetv2_float32.tflite` | 8.7 MB | Validacion en laptop |
| `grape_leaf_mobilenetv2_int8.tflite` | 2.68 MB | Pruebas de despliegue embebido |

El modelo int8 conserva entrada `160x160 RGB` y salida de 4 clases.

Resultado del modelo TFLite int8 en test:

| Clase | Precision | Recall | F1-score | Soporte |
| --- | ---: | ---: | ---: | ---: |
| bacteriana | 0.8333 | 1.0000 | 0.9091 | 15 |
| mildiu | 1.0000 | 0.9384 | 0.9682 | 146 |
| oidio | 0.9077 | 0.9833 | 0.9440 | 60 |
| saludables | 0.9929 | 1.0000 | 0.9964 | 140 |

Metricas globales TFLite int8:

- Accuracy: `0.9723`.
- Macro F1-score: `0.9544`.
- Weighted F1-score: `0.9727`.

La cuantizacion int8 no produjo una degradacion observable en esta prueba. Aun
asi, este resultado debe verificarse despues en el entorno real de despliegue.
