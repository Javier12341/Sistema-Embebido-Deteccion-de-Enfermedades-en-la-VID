# Informe del candidato S3 V1

## Candidato evaluado

- Destino: ESP32-S3 N16R8
- Arquitectura: MobileNetV2, `alpha=0.75`
- Entrada: `160x160x3`
- Formato embebido: TFLite int8
- Tamano: 1,772,432 bytes
- Validacion: 5 folds agrupados por hoja
- Estado: rechazado para publicacion

## Resultado agregado

| Dominio | Macro F1 float | Macro F1 int8 | Caida |
|---|---:|---:|---:|
| Combinado | 91.42% | 87.17% | 4.25 puntos |
| iPhone 13 | 79.88% | 69.96% | 9.92 puntos |
| ESP32-S3-EYE | 80.15% | 75.15% | 5.00 puntos |
| Dataset anterior | 92.02% | 87.41% | 4.61 puntos |

La desviacion entre folds fue 1.96 puntos de macro F1 en el conjunto combinado,
8.70 puntos en ESP32-S3-EYE y 10.43 puntos en iPhone 13. La dispersion de los
dominios de camara confirma que el numero de hojas fisicas independientes sigue
siendo una limitacion mas importante que el numero total de fotografias.

## Recall int8 por clase

| Clase | Combinado | iPhone 13 | ESP32-S3-EYE |
|---|---:|---:|---:|
| Bacteriana | 85.43% | 84.29% | 80.00% |
| Mildiu | 75.74% | 26.67% | 41.67% |
| Oidio | 89.54% | 60.00% | 75.00% |
| Saludables | 97.03% | 96.18% | 97.14% |
| No hoja | 99.00% | 100.00% | 98.00% |

## Dictamen

El candidato pasa el limite de 3.5 MB, el rechazo de `no_hoja` y los recalls
int8 de bacteriana y saludables. Falla los siguientes criterios:

- Recall iPhone de mildiu: 26.67%, requerido al menos 70%.
- Recall iPhone de oidio: 60.00%, requerido al menos 70%.
- Caida float32 a int8 en iPhone: 9.92 puntos, maximo permitido 2.
- Retencion del dominio anterior: caida de 8.03 puntos respecto a la referencia,
  maximo permitido 3.

Por tanto, el modelo no se publica, no se incorpora al firmware y no se agrega
como disponible al registro. `legacy_v1` permanece como unica version
productiva.

## Siguiente iteracion

1. Revisar representatividad y diversidad de hojas iPhone de mildiu y oidio.
2. Ensayar calibracion int8 con muestreo estratificado reforzado por dominio y
   clase.
3. Probar QAT solamente con una cadena TensorFlow/Keras validada; no reutilizar
   la exportacion QAT que colapso en el candidato EYE.
4. Comparar MobileNetV3-Small int8 antes de incrementar el tamano del modelo.
5. Ejecutar paridad en el ESP32-S3 N16R8 solo cuando un candidato supere las
   metricas offline.

Los resultados completos estan en
`results/training_multicamera_v1/s3/mnv2_160_a075/cross_validation_summary.json`
y el dictamen automatizado en `acceptance_report.json`.
