# Informe del candidato EYE V1

## Candidato evaluado

- Arquitectura: MobileNetV2, `alpha=0.35`
- Entrada: `128x128x3`
- Clases: bacteriana, mildiu, oidio, saludables y no_hoja
- Artefacto: TFLite int8
- Tamano por fold: aproximadamente 650 KB
- Validacion: cinco folds agrupados por hoja/origen

## Resultado agregado

| Dominio | Macro F1 float | Macro F1 int8 |
|---|---:|---:|
| Combinado | 80.43% | 79.52% |
| ESP32-S3-EYE | 67.47% | 68.76% |
| iPhone 13 | 59.92% | 60.96% |
| Dataset anterior | 77.71% | 76.43% |

La perdida media combinada por cuantizacion es de 0.91 puntos de macro F1.
Por tanto, int8 no es la causa principal de los errores.

## Recall int8 en ESP32-S3-EYE

| Clase | Recall | Criterio |
|---|---:|---:|
| Bacteriana | 76.67% | >= 70% |
| Mildiu | 36.67% | >= 70% |
| Oidio | 50.00% | >= 70% |
| Saludables | 94.83% | >= 70% |
| No hoja | 96.00% | >= 90% |

## Decision

El candidato queda disponible unicamente para pruebas experimentales locales.
No se publica en `models/registry.json`, no se incorpora a la interfaz
principal y no se flashea.

Falla los criterios de recall de mildiu y oidio, y pierde mas rendimiento del
permitido sobre el dominio anterior. Aun asi, confirma tres hallazgos utiles:

1. El tamano y la cuantizacion int8 son adecuados para el microcontrolador.
2. La clase `no_hoja` funciona por encima del criterio establecido.
3. El siguiente esfuerzo debe concentrarse en datos y generalizacion de las
   enfermedades tomadas con la EYE, no en aumentar el peso del modelo.

## QAT

El modelo float entrenado con QAT mantuvo un macro F1 combinado de 83.05%.
Sin embargo, la exportacion TFLite realizada con TensorFlow 2.21 y TFMOT 0.8.1
produjo una salida casi constante hacia `no_hoja`. El artefacto QAT queda
rechazado por incompatibilidad de exportacion y no debe usarse en firmware.
