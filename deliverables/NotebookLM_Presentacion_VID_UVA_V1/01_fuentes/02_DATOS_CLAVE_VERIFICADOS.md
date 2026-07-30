# Datos clave verificados del proyecto VID-UVA V1

Este documento fija las cifras que deben aparecer en la presentación. No
redondear de forma que cambie su interpretación y no inventar resultados.

## Identidad académica

- Universidad Nacional de Piura.
- Facultad de Ciencias.
- Escuela Profesional de Ingeniería Electrónica y Telecomunicaciones.
- Curso: Procesamiento Digital de Señales 2.
- Docente: Mg. Ing. Yonatan Roosebelt Carmen Aguirre.

## Propósito

Clasificar imágenes de hojas de vid en cinco categorías operativas:

1. bacteriana;
2. mildiu;
3. oídio;
4. saludables;
5. no hoja.

“No hoja” permite rechazar capturas sin una muestra válida. El sistema es una
herramienta de apoyo y registro; no sustituye una evaluación fitopatológica.

## Base de datos unificada

Existe una sola base de datos descrita por un manifiesto maestro:

- 2937 imágenes utilizables;
- 2138 grupos de origen;
- 2393 imágenes de la sección pública obtenida de Internet;
- 544 capturas propias multicámara;
- 282 capturas ESP32-S3-EYE;
- 262 fotografías iPhone 13.

### Composición por clase

| Clase | Pública | ESP32-S3-EYE | iPhone 13 | Total |
|---|---:|---:|---:|---:|
| Bacteriana | 100 | 60 | 67 | 227 |
| Mildiu | 966 | 54 | 54 | 1074 |
| Oídio | 400 | 54 | 34 | 488 |
| Saludables | 927 | 62 | 56 | 1045 |
| No hoja | 0 | 52 | 51 | 103 |
| **Total** | **2393** | **282** | **262** | **2937** |

Control de calidad:

- 333 duplicados exactos fueron eliminados de la colección inicial.
- Se identificaron 154 pares potencialmente casi duplicados entre particiones
  históricas, involucrando 300 imágenes.
- La división nueva se realiza por grupo de origen con cinco particiones,
  usando `StratifiedGroupKFold` y semilla 42.
- Todas las vistas de una misma hoja permanecen en una sola partición.
- Las aumentaciones se aplican solo después de dividir y únicamente sobre
  entrenamiento.

## Hardware

### ESP32-S3-EYE

- SoC ESP32-S3 de dos núcleos Xtensa LX7, hasta 240 MHz.
- 8 MB de flash y 8 MB de PSRAM octal.
- Cámara OV2640 de 2 megapíxeles.
- Captura usada: RGB565 a 240 x 240.
- Región de interés real, configurable.
- XCLK configurado a 20 MHz.
- Pantalla LCD de 1.3 pulgadas utilizada como iluminación blanca regulable.
- Vista previa por Wi-Fi y aplicación PySide6 en la computadora.

### ESP32-S3 N16R8

- 16 MB de flash y 8 MB de PSRAM octal.
- No utiliza cámara incorporada.
- Recibe desde iPhone 13 una entrada RGB de 160 x 160.
- El navegador envía 76800 bytes.
- La inferencia se ejecuta dentro del ESP32-S3, no en el teléfono.
- La página web funciona mediante la red local creada por el microcontrolador.

## Procesamiento digital

Flujo principal:

`captura -> decodificación/conversión -> ROI -> resize -> RGB -> cuantización -> modelo -> decisión`

- RGB565 es el formato de imagen de cámara: 5 bits rojo, 6 bits verde y
  5 bits azul.
- int8 es el formato numérico del tensor de la red: valores entre -128 y 127.
- RGB565 e int8 no son la misma operación.
- La ROI elimina paredes, bordes y fuentes LED que no pertenecen a la hoja.
- El modelo no recibe el cuadro guía visual: recibe el recorte real.
- El redimensionamiento adapta la entrada al tamaño exigido por cada modelo.

Contenidos de PDS2 aplicados:

- representación digital RGB y RGB565;
- operaciones aritméticas y normalización;
- transformaciones geométricas;
- histogramas y evaluación de iluminación;
- filtros espaciales y nitidez;
- convolución en imágenes y CNN;
- segmentación conceptual mediante ROI;
- morfología y limpieza como herramientas complementarias;
- cuantización y procesamiento embebido.

## Catálogo de modelos

| Modelo | Arquitectura | Entrada | Formato | Exactitud | Macro F1 | Destino |
|---|---|---:|---|---:|---:|---|
| Legacy V1 | MobileNetV2 | 160 x 160 | int8 | 97.23% | 95.44% | Referencia de 4 clases |
| EYE compacto V1 | MobileNetV2 alpha 0.35 | 128 x 128 | int8 | 80.42% | 79.52% | ESP32-S3-EYE |
| Embebido V1 float | MobileNetV2 alpha 0.75 | 160 x 160 | float32 | 92.55% | 91.42% | Referencia antes de cuantizar |
| Embebido V1 int8 | MobileNetV2 alpha 0.75 | 160 x 160 | int8 | 87.15% | 87.17% | ESP32-S3 |
| Laptop robusto V1 | EfficientNetV2-B0 | 224 x 224 | float32 | 94.71% | 94.70% | Computadora |

Los protocolos de evaluación no son idénticos:

- Legacy V1: prueba histórica de cuatro clases.
- Modelos embebidos nuevos: validación cruzada agrupada de cinco particiones.
- Laptop robusto V1: holdout agrupado de 586 imágenes.

Por eso no se debe afirmar que todos los porcentajes constituyen una
competencia directa bajo exactamente el mismo conjunto.

## Recall por clase

### Embebido V1 int8, global

- bacteriana: 85.43%;
- mildiu: 75.74%;
- oídio: 89.54%;
- saludables: 97.03%;
- no hoja: 99.00%.

### Laptop robusto V1

- bacteriana: 97.83%;
- mildiu: 91.74%;
- oídio: 89.13%;
- saludables: 99.04%;
- no hoja: 100.00%.

La principal debilidad embebida se encuentra en mildiu de los dominios
propios. Esto justifica ampliar hojas reales de esa clase.

## Recursos y latencia

### ESP32-S3-EYE

- modelo embebido: aproximadamente 1.77 MB;
- aplicación: aproximadamente 3.18 MB;
- arena utilizada: aproximadamente 910 kB;
- partición: aproximadamente 6.29 MB;
- inferencia física observada: 1.59 a 1.61 segundos.

### ESP32-S3 N16R8

- modelo embebido: aproximadamente 1.77 MB;
- aplicación: aproximadamente 2.74 MB;
- arena utilizada: aproximadamente 910 kB;
- partición: aproximadamente 8.39 MB.

### Computadora

- modelo EfficientNetV2-B0: aproximadamente 43.0 MB;
- inferencia caliente observada: aproximadamente 48 ms por imagen.

## Conclusión que debe comunicarse

El proyecto demuestra que una cadena completa de procesamiento de imágenes e
inferencia puede ejecutarse en hardware ESP32-S3 y también escalar a un modelo
robusto en computadora. Las versiones son funcionales y verificables. Su
generalización puede aumentar incorporando más plantas y hojas independientes,
especialmente de mildiu y oídio, con nuevos ambientes, cámaras y condiciones de
iluminación.

