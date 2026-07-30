# Metodologia inicial del proyecto

## Objetivo tecnico

Construir una IA en Python capaz de clasificar imagenes de hojas de vid en
cuatro clases: `bacteriana`, `mildiu`, `oidio` y `saludables`.

## Flujo propuesto

1. Auditar el dataset original.
2. Eliminar duplicados exactos.
3. Normalizar nombres de clases.
4. Dividir en entrenamiento, validacion y prueba.
5. Entrenar un modelo base con transfer learning.
6. Evaluar con metricas academicas.
7. Analizar matriz de confusion y sobreajuste.
8. Ajustar hiperparametros.
9. Crear interfaz de validacion en laptop.
10. Exportar a TFLite cuantizado para una futura version embebida.

## Conceptos para el informe

- `Accuracy`: proporcion total de aciertos.
- `Precision`: de las imagenes que el modelo predice como una clase, cuantas son correctas.
- `Recall`: de las imagenes reales de una clase, cuantas detecta el modelo.
- `F1-score`: equilibrio entre precision y recall.
- `Matriz de confusion`: tabla de aciertos y errores por clase.
- `Generalizacion`: capacidad del modelo de funcionar con imagenes nuevas.
- `Overfitting`: cuando el modelo memoriza entrenamiento y falla en validacion o prueba.

## Riesgos iniciales

- El dataset esta desbalanceado, especialmente en la clase `bacteriana`.
- Las imagenes parecen estar tomadas en condiciones controladas.
- La clase `Bacterial Rot` fue confirmada por el equipo como mancha bacteriana.

## Criterio para avanzar

No se debe pasar al ESP32-S3-EYE hasta tener:

- Dataset limpio.
- Metricas sobre conjunto de prueba.
- Matriz de confusion.
- Evidencia de que no hay sobreajuste severo.
- Modelo exportable a TFLite int8.

## Estado despues del primer entrenamiento

- MobileNetV2 entrenado en Python.
- Accuracy en test del modelo Keras: `96.68%`.
- Accuracy en test del modelo TFLite int8: `97.23%`.
- Modelo int8 exportado con tamano aproximado de `2.68 MB`.
