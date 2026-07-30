# Entrenamiento multicamara V1

Para probar candidatos sin publicarlos ni reemplazar `legacy_v1`, consultar
`docs/EXPERIMENTAL_MODEL_TESTING.md`.

## Estado protegido

El modelo anterior permanece publicado como `legacy_v1`. Su TFLite int8 debe
conservar el SHA-256:

`A442E16BAFCE5F98EB3909DC82455508E5821474B92633D75501591B0B6BD77C`

Los tres modelos nuevos aparecen en `models/registry.json` con estado
`candidate`. La interfaz no permite seleccionar un candidato sin archivo,
hash y estado `published`.

## Estructura

```text
ml/
  config/candidates.json
  notebooks/01_multicamera_training_v1.ipynb
  src/build_master_manifest.py
  src/freeze_legacy.py
  src/train_multicamera.py
  src/summarize_cross_validation.py
  src/validate_registry.py
models/
  registry.json
  releases/
results/
  training_multicamera_v1/
archive/
```

Los datos originales no se duplican. `master_manifest_v1.csv` apunta a sus
rutas y asigna cada hoja completa a un solo fold.

## Preparacion

Desde PowerShell:

```powershell
cd C:\VID_AI
python\.venv\Scripts\python.exe ml\src\freeze_legacy.py --copy
python\.venv\Scripts\python.exe ml\src\build_master_manifest.py --verify-hashes
python\.venv\Scripts\python.exe ml\src\validate_registry.py
```

`IPH-O03` e `IPH-O04` quedan como `iphone_review_holdout`: se conservan para
auditoria, pero no participan en entrenamiento ni validacion cruzada hasta que
su identidad se confirme.

## Cribado de candidatos

Primero se ejecuta un fold de cada candidato. Cuando el flujo sea estable, se
ejecutan los cinco:

```powershell
tools\run_multicamera_cv.ps1 -Target eye -Candidate mnv2_128_a035
tools\run_multicamera_cv.ps1 -Target s3 -Candidate mnv2_160_a075
tools\run_multicamera_cv.ps1 -Target laptop -Candidate efficientnetv2b0_224
```

En Colab se usa el mismo manifiesto, configuración y script. No se debe crear
una división aleatoria desde carpetas.

## Lectura de resultados

Cada ejecución guarda:

- historial de cabeza y ajuste fino;
- modelo Keras;
- TFLite int8 para destinos embebidos;
- matriz de confusión;
- macro F1, recall por clase y ECE;
- métricas separadas para legado, ESP32-S3-EYE e iPhone;
- hashes de artefactos y manifiesto.

La métrica del dominio legado usa sus cuatro clases; la combinada y las
cámaras usan cinco.

## Publicacion

No se publica automáticamente el mejor fold. Tras elegir arquitectura por
validación cruzada se entrena una versión final versionada y se evalúa contra
los conjuntos externos. Solo entonces:

1. se copia el artefacto a `models/releases/<model_id>/`;
2. se registra su SHA-256;
3. se cambia `status` a `published`;
4. se valida el registro;
5. para modelos embebidos se compila un firmware nuevo y se prueba paridad.

Un archivo que cabe en flash todavía no es un firmware aceptado.
