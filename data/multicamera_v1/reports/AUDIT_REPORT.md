# Auditoria del dataset multicamara v1

## Alcance

Esta version deriva de fuentes inmutables recibidas de la ESP32-S3-EYE y del
iPhone 13. La unidad del manifiesto es una imagen. Las imagenes no deben
dividirse al azar: `split_group_id` es la unidad minima para train/val/test.

## Inventario validado

| Fuente | Registros | Incluidos | Observaciones |
|---|---:|---:|---|
| ESP32-S3-EYE | 282 | 282 | ROI exacto usado para adquisicion |
| iPhone 13 | 263 | 262 | Un duplicado exacto aislado |
| Total | 545 | 544 | Dos dominios de camara |

### Distribucion incluida

| Clase | ESP32-S3-EYE | iPhone 13 | Total |
|---|---:|---:|---:|
| bacteriana | 60 | 67 | 127 |
| mildiu | 54 | 54 | 108 |
| oidio | 54 | 34 | 88 |
| saludables | 62 | 56 | 118 |
| no_hoja | 52 | 51 | 103 |

## Hallazgos

1. **Alta:** las dos camaras representan dominios distintos. Deben conservarse
   en columnas y carpetas separadas, y las metricas deben reportarse por camara.
2. **Alta:** todas las imagenes de una misma hoja, incluso si proceden de ambas
   camaras, deben permanecer en la misma particion mediante `split_group_id`.
3. **Media:** 69 ROI de ESP32-S3-EYE quedaron marcados
   por la regla automatica de calidad. Se conservan, pero requieren revision
   antes del entrenamiento.
4. **Media:** existen dos cambios de `plant_id` durante la captura de una misma
   hoja (`H013` y `H034`). El origen permanece intacto y el manifiesto usa el ID
   mayoritario como canonico.
5. **Media:** 10 imagenes del iPhone
   pertenecen a grupos locales cuya correspondencia exacta con una hoja ESP32
   no es suficientemente segura. Grupos: IPH-O03, IPH-O04.
6. **Baja:** un nombre de negativo contiene una llave final accidental. Se
   normaliza solo en el manifiesto derivado.
7. **Informativa:** los ROI ESP32 tienen tamanos 160x160: 222, 167x160: 60.
   El entrenamiento debe aplicar un preprocesamiento documentado y unico.

## Duplicados

- Grupos de duplicados exactos: 1.
- Pares candidatos a casi duplicado por dHash: 36.
- Solo los duplicados exactos se excluyeron automaticamente. Los candidatos
  cercanos necesitan revision visual y no se eliminaron.

## Uso recomendado

1. Revisar `reports/issues.csv` y `reports/near_duplicates.csv`.
2. Confirmar o corregir los grupos locales `IPH-O03` e `IPH-O04`.
3. Asignar train/val/test por `split_group_id`, con estratificacion por clase.
4. Aplicar aumentacion solo despues de crear la division.
5. Entrenar un candidato combinado y evaluar por separado ESP32-S3-EYE e iPhone.
6. Mantener un conjunto de prueba con hojas fisicas nunca vistas en entrenamiento.

## Criterio para combinar

Se recomienda un unico modelo robusto a ambas camaras, pero no una mezcla
indiscriminada de archivos. El manifiesto conserva `source_device`, y la
evaluacion debe publicar macro F1, recall por clase y matriz de confusion para
cada camara, ademas del resultado combinado.
