# Prueba controlada de modelos experimentales

Los modelos nuevos se prueban fuera de la interfaz principal hasta superar la
validacion cruzada, la paridad ESP32 y los criterios de publicacion. El modelo
`legacy_v1`, los firmwares funcionales y sus hashes no se modifican.

## Prueba rapida con una imagen

Ejecutar:

```powershell
C:\VID_AI\tools\test_eye_candidate.ps1
```

El script solicita la ruta completa de una imagen y usa por defecto el
MobileNetV2 int8 ligero del fold 0:

```text
C:\VID_AI\results\training_multicamera_v1\eye\
mnv2_128_a035\fold_0\model_int8.tflite
```

Tambien puede indicarse otro modelo:

```powershell
C:\VID_AI\tools\test_eye_candidate.ps1 `
  -Image "C:\ruta\hoja.jpg" `
  -Model "C:\ruta\modelo_int8.tflite"
```

Para probar el candidato intermedio del ESP32-S3 N16R8:

```powershell
C:\VID_AI\tools\test_eye_candidate.ps1 `
  -Image "C:\ruta\foto_iphone.jpg" `
  -Model "C:\VID_AI\results\training_multicamera_v1\s3\mnv2_160_a075\fold_0\model_int8.tflite"
```

Para probar el primer fold del candidato robusto de laptop:

```powershell
C:\VID_AI\tools\test_laptop_candidate.ps1
```

Tambien admite una ruta directa:

```powershell
C:\VID_AI\tools\test_laptop_candidate.ps1 `
  -Image "C:\ruta\hoja.jpg" `
  -Model "C:\VID_AI\results\training_multicamera_v1\laptop\efficientnetv2b0_224\fold_0\model.keras"
```

La salida muestra las cinco probabilidades, la clase principal, el margen,
la latencia y si el resultado supera los umbrales provisionales.

## Interpretacion

- Es una prueba experimental local; no demuestra que el modelo pueda
  publicarse ni que ya este incorporado al firmware.
- Una fotografia de la misma hoja tomada varias veces no cuenta como varias
  observaciones biologicas independientes.
- Las comparaciones deben usar imagenes con etiqueta real conocida.
- Deben anotarse tambien los errores y los resultados `no concluyente`.
- El modelo no se copia a `models/` ni se habilita en la interfaz principal
  hasta superar los cinco folds y las pruebas de paridad.
- El candidato de laptop completo solo tiene terminado el fold 0. Su macro F1
  combinado es prometedor, pero fallo en oidio iPhone; se mantiene experimental.

## Estado QAT

El entrenamiento consciente de cuantizacion conserva las metricas del modelo
float, pero TensorFlow 2.21 con TFMOT 0.8.1 produjo en esta estacion una
exportacion TFLite casi constante hacia `no_hoja`. Ese artefacto queda
rechazado y no debe probarse en la placa. El candidato PTQ convencional es el
unico modelo ligero habilitado para pruebas locales mientras se completa la
validacion cruzada.
