# Multicamera v1

Dataset derivado y auditable para hojas de vid capturadas con ESP32-S3-EYE e
iPhone 13. Las fuentes originales se mantienen fuera de esta carpeta.

## Contenido

- `images/esp32_eye`: ROI de la ESP32-S3-EYE.
- `images/iphone`: imagenes originales del iPhone incluidas.
- `rejected/exact_duplicates`: copias exactas excluidas.
- `manifests/multicamera_manifest.csv`: manifiesto maestro.
- `reports`: auditoria, incidencias y candidatos a duplicado.

## Regla principal

Nunca dividir filas individualmente. Utilice `split_group_id` para que todas
las vistas de una misma hoja queden en una sola particion.
