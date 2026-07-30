# Puerta de aceptacion de modelos

Ningun resultado de entrenamiento se publica automaticamente. Despues de
completar los cinco folds, el candidato se evalua sin modificar
`models/registry.json`:

```powershell
python\.venv\Scripts\python.exe ml\src\assess_candidate.py `
  --target eye `
  --candidate mnv2_128_a035 `
  --artifact results\training_multicamera_v1\eye\mnv2_128_a035\final\model_int8.tflite `
  --baseline-target-macro-f1 0.49 `
  --int8-macro-f1 0.76
```

La linea base debe medirse sobre exactamente el mismo conjunto de evaluacion.
Si falta una medicion, el resultado queda `incomplete`; nunca se aprueba por
omision.

La decision `eligible_for_manual_review` tampoco publica el modelo. Todavia
deben revisarse la matriz de confusion, latencia, calibracion, paridad y
compilacion del firmware.

El reporte queda en:

```text
results/training_multicamera_v1/<target>/<candidate>/acceptance_report.json
```
