# Limpieza inicial del dataset NGLD

## Objetivo

Crear una version limpia y reproducible del dataset para entrenar una IA de
clasificacion de enfermedades en hojas de vid, sin modificar los archivos
originales.

## Decisiones tomadas

- Semilla aleatoria fija: `42`.
- Division estratificada: `70%` train, `15%` val, `15%` test.
- Se removieron duplicados exactos usando hash MD5.
- Se conservaron los formatos originales de imagen.
- Se normalizaron los nombres de carpetas/clases para el flujo de Python.

## Mapeo de clases

| Carpeta original | Etiqueta usada | Nota |
| --- | --- | --- |
| Bacterial Rot | bacteriana | Confirmado por el equipo como la clase de mancha bacteriana. |
| Downey Mildew | mildiu | La carpeta original dice Downey; el termino usual en ingles es Downy. |
| Healthy Leaves | saludables |  |
| Powdery Mildew | oidio |  |

## Conteo limpio por clase

| Clase | Imagenes unicas |
| --- | ---: |
| bacteriana | 100 |
| mildiu | 966 |
| oidio | 400 |
| saludables | 927 |

## Division train/val/test

| Split | bacteriana | mildiu | oidio | saludables | Total |
| --- | ---: | ---: | ---: | ---: | ---: |
| train | 70 | 676 | 280 | 648 | 1674 |
| val | 15 | 144 | 60 | 139 | 358 |
| test | 15 | 146 | 60 | 140 | 361 |

## Incidencias

- Imagenes invalidas: `0`.
- Duplicados exactos removidos: `333`.

## Recomendaciones para entrenamiento

- Usar `class_weight` por el desbalance entre clases.
- Usar aumentacion de datos en entrenamiento, no en validacion ni prueba.
- Reportar accuracy, precision, recall, F1-score y matriz de confusion.
- Separar un conjunto de prueba que no se toque durante el ajuste de parametros.
- Validar despues con fotos propias tomadas en condiciones reales de campo.