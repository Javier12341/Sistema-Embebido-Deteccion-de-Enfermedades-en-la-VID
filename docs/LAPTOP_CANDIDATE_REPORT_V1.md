# Informe preliminar del candidato laptop V1

## Candidato evaluado

- Destino: laptop
- Arquitectura: EfficientNetV2-B0
- Entrada: `224x224x3`
- Formato: Keras float32
- Tamano: 43,003,646 bytes
- Validacion completada: fold 0 de 5
- Estado: experimental, no publicado

## Resultado del fold 0

| Dominio | Accuracy | Macro F1 |
|---|---:|---:|
| Combinado | 94.71% | 94.70% |
| Dataset anterior | 96.45% | 95.24% |
| ESP32-S3-EYE | 90.74% | 90.18% |
| iPhone 13 | 83.02% | 70.46% |

## Recall por clase

| Clase | Combinado | iPhone 13 | ESP32-S3-EYE |
|---|---:|---:|---:|
| Bacteriana | 97.83% | 100.00% | 100.00% |
| Mildiu | 91.74% | 75.00% | 66.67% |
| Oidio | 89.13% | 0.00% | 100.00% |
| Saludables | 99.04% | 100.00% | 92.86% |
| No hoja | 100.00% | 100.00% | 100.00% |

## Interpretacion

El candidato mejora el resultado combinado del primer fold y conserva muy bien
el dominio anterior. Sin embargo, falla por completo en el grupo iPhone de
oidio de este fold. El conjunto contiene solo seis imagenes iPhone de oidio en
esta particion, pero todas pertenecen a grupos que el modelo no vio durante el
entrenamiento; por eso el fallo no debe descartarse.

El modelo puede probarse de forma controlada con
`tools/test_laptop_candidate.ps1`, pero no se copia a `models/releases`, no se
habilita en la interfaz principal y no reemplaza a `legacy_v1`.

## Trabajo pendiente

1. Entrenar y evaluar los folds 1 a 4, preferiblemente en Colab.
2. Revisar los grupos iPhone de oidio y confirmar sus etiquetas.
3. Evaluar el conjunto externo de imagenes de internet.
4. Comparar el resultado agregado con MobileNetV3-Large y EfficientNet-B0.
5. Publicar solo si todos los recalls y criterios de retencion se cumplen.
