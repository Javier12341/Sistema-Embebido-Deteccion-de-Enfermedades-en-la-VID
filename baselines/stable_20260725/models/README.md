# Modelos

- `best_initial_model.keras`: mejor checkpoint de la fase congelada.
- `best_finetuned_model.keras`: mejor checkpoint durante fine-tuning.
- `final_model.keras`: estado final del entrenamiento.
- `inference_model.keras`: modelo limpio para exportación.
- `grape_leaf_mobilenetv2_float32.tflite`: referencia float32.
- `grape_leaf_mobilenetv2_int8.tflite`: modelo int8 usado por laptop y ESP32.

Modelo embebido validado:

```text
SHA-256:
a442e16bafce5f98eb3909dc82455508e5821474b92633d75501591b0b6bd77c
Entrada: 1 x 160 x 160 x 3, int8
Salida: 1 x 4, int8
```

No sustituir el modelo int8 estable hasta resolver la paridad ESP32/laptop y
superar los criterios descritos en `PROJECT_STATUS.md`.

