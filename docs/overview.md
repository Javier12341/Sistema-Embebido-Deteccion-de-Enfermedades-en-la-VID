# Explicacion detallada del avance funcional

## 1. Que problema se esta resolviendo

El proyecto busca reconocer enfermedades en hojas de vid usando imagenes. La idea principal es que una camara observe una hoja y un modelo de inteligencia artificial clasifique la imagen en una de cuatro clases:

- `bacteriana`
- `mildiu`
- `oidio`
- `saludables`

El enfoque tiene dos etapas:

1. Desarrollo y validacion en computadora con Python.
2. Despliegue embebido en la ESP32-S3-EYE.

La computadora permite entrenar, evaluar, graficar metricas y probar imagenes con comodidad. La placa permite demostrar que el reconocimiento puede ejecutarse en un dispositivo pequeno, con camara y pantalla, sin depender de la laptop para la inferencia.

## 2. Que se ha logrado hasta ahora

Ya se tiene un flujo funcional completo:

1. Se preparo una base limpia.
2. Se normalizaron los nombres de clases.
3. Se eliminaron duplicados exactos.
4. Se dividio la base en `train`, `val` y `test`.
5. Se entreno un modelo MobileNetV2.
6. Se evaluo el modelo con metricas y matriz de confusion.
7. Se exporto el modelo a TensorFlow Lite int8.
8. Se creo una interfaz Python para probar imagenes en laptop.
9. Se integro el modelo en firmware ESP-IDF.
10. Se cargo el firmware en la ESP32-S3-EYE.
11. Se verifico que la camara, pantalla, PSRAM, flash e inferencia funcionan en placa.
12. Se corrigio la superposicion visual quitando el monitor de FPS/CPU de LVGL.

## 3. Como esta organizada la base limpia

La base funcional esta en:

```text
data/splits/
```

Su estructura es:

```text
splits/
  train/
    bacteriana/
    mildiu/
    oidio/
    saludables/
  val/
    bacteriana/
    mildiu/
    oidio/
    saludables/
  test/
    bacteriana/
    mildiu/
    oidio/
    saludables/
```

El objetivo de cada division es:

- `train`: imagenes usadas para ajustar los pesos del modelo.
- `val`: imagenes usadas durante el entrenamiento para revisar si el modelo esta aprendiendo sin memorizar.
- `test`: imagenes separadas para medir el rendimiento final con datos no usados en el ajuste.

Esta separacion es importante porque si se evalua con las mismas imagenes usadas para entrenar, el resultado puede parecer muy bueno aunque el modelo no generalice.

## 4. Que significa entrenar la IA

El modelo recibe una imagen y devuelve cuatro puntajes, uno por cada clase. Durante el entrenamiento, la red ve muchas imagenes con su etiqueta correcta. Al inicio sus predicciones son malas, porque sus parametros internos son casi aleatorios. En cada iteracion compara su salida con la etiqueta real y calcula un error.

Luego el algoritmo de optimizacion ajusta los parametros internos de la red para reducir ese error. Este ajuste se hace capa por capa mediante retropropagacion. En terminos simples:

```text
imagen -> modelo -> prediccion -> comparacion con etiqueta -> error -> ajuste de pesos
```

El entrenamiento se repite por varias epocas. Una epoca significa que el modelo recorrio el conjunto de entrenamiento una vez.

## 5. Modelo usado

El modelo principal es MobileNetV2.

MobileNetV2 es una arquitectura de red neuronal convolucional pensada para dispositivos con recursos limitados. No es tan pesada como redes grandes de escritorio, pero mantiene buena capacidad para reconocer patrones visuales.

En este proyecto se usa porque:

- Ya esta probada en clasificacion de imagenes.
- Es compatible con TensorFlow/Keras.
- Se puede exportar a TensorFlow Lite.
- Tiene una version razonable para dispositivos embebidos si se cuantiza.

El modelo final funcional en la carpeta organizada esta en:

```text
models/grape_leaf_mobilenetv2_int8.tflite
```

## 6. Que es TensorFlow Lite int8

TensorFlow Lite es un formato optimizado para ejecutar modelos en dispositivos con menos recursos. La version `int8` significa que los pesos y operaciones principales usan enteros de 8 bits en lugar de numeros flotantes de 32 bits.

Esto ayuda porque:

- Reduce el tamano del modelo.
- Reduce consumo de memoria.
- Puede mejorar la velocidad en microcontroladores.
- Facilita la ejecucion con TensorFlow Lite Micro.

El modelo embebido usado tiene estas caracteristicas:

```text
Entrada: [1, 160, 160, 3]
Tipo de entrada: int8
Salida: [1, 4]
Tipo de salida: int8
Tamano: 2,743,600 bytes
```

La entrada `[1,160,160,3]` significa:

- `1`: una imagen a la vez.
- `160`: alto de la imagen.
- `160`: ancho de la imagen.
- `3`: canales de color RGB.

## 7. Preprocesamiento de imagen

Antes de entrar al modelo, cada imagen debe tener el formato correcto.

En laptop:

1. Se carga la imagen.
2. Se convierte a RGB.
3. Se redimensiona a `160x160`.
4. Se convierte al tipo que espera el modelo.
5. Se ejecuta inferencia.

En la ESP32-S3-EYE:

1. La camara captura un frame `240x240` en formato `RGB565`.
2. Se toma un recorte central.
3. Se reduce a `160x160`.
4. Cada pixel `RGB565` se convierte a `RGB888`.
5. Cada canal se convierte a `int8`.
6. Se ejecuta TensorFlow Lite Micro.
7. Se muestra la clase y porcentaje en la pantalla.

El flujo embebido es:

```text
camara -> frame RGB565 -> resize 160x160 -> RGB int8 -> modelo -> resultado -> LCD
```

## 8. Como identifica una enfermedad

La red no identifica la enfermedad con reglas escritas manualmente. No se le programa algo como "si hay manchas, entonces bacteriana". Lo que hace es aprender patrones visuales durante el entrenamiento.

En sus capas internas aprende caracteristicas como:

- bordes;
- texturas;
- cambios de color;
- patrones de manchas;
- zonas claras u oscuras;
- formas repetidas asociadas a cada clase.

Al final, la red transforma esas caracteristicas en probabilidades. Por ejemplo:

```text
bacteriana: 0.12
mildiu:     0.04
oidio:      0.80
saludables: 0.04
```

En ese caso el diagnostico seria `oidio` con aproximadamente `80%`.

## 9. Metricas academicas importantes

### Accuracy

Es el porcentaje de imagenes clasificadas correctamente.

Ejemplo:

```text
accuracy = aciertos / total de imagenes
```

Es util, pero no suficiente si las clases estan desbalanceadas.

### Precision

Mide que tan confiable es una prediccion cuando el modelo dice una clase.

Ejemplo: de todas las veces que dijo `mildiu`, cuantas eran realmente `mildiu`.

### Recall

Mide que tanto logra encontrar una clase.

Ejemplo: de todas las imagenes reales de `mildiu`, cuantas fueron detectadas como `mildiu`.

### F1-score

Combina precision y recall. Es util cuando se quiere una medida mas equilibrada.

### Matriz de confusion

La matriz de confusion muestra donde se equivoca el modelo. Las filas suelen ser las clases reales y las columnas las clases predichas.

Sirve para responder preguntas como:

- El modelo confunde `mildiu` con `oidio`?
- El modelo reconoce bien hojas saludables?
- Hay una clase que casi siempre falla?

En este proyecto se genero una matriz de confusion para el modelo TensorFlow Lite int8.

### Generalizacion

Generalizar significa funcionar bien con imagenes nuevas, no solo con las imagenes vistas durante el entrenamiento.

Un modelo generaliza bien si:

- tiene buen rendimiento en entrenamiento;
- mantiene buen rendimiento en validacion;
- mantiene buen rendimiento en test;
- responde razonablemente con imagenes externas o capturas reales.

### Overfitting

Overfitting significa que el modelo memoriza demasiado el conjunto de entrenamiento. En ese caso puede tener accuracy muy alta en `train`, pero peor resultado en `val`, `test` o imagenes reales.

Senales de overfitting:

- accuracy de entrenamiento sube mucho;
- accuracy de validacion se estanca o baja;
- perdida de entrenamiento baja, pero perdida de validacion sube;
- el modelo falla con imagenes nuevas.

Para reducirlo se usan:

- separacion correcta de datos;
- data augmentation durante entrenamiento;
- regularizacion;
- dropout;
- early stopping;
- modelo mas pequeno si hace falta.

## 10. Interfaz en laptop

La interfaz Python esta en:

```text
python/src/app.py
```

Permite:

- seleccionar una imagen desde la laptop;
- cargar el modelo `.tflite`;
- ejecutar inferencia;
- mostrar el diagnostico principal;
- mostrar porcentajes por clase.

Esto sirve como etapa intermedia entre el entrenamiento y la placa. Es ideal para presentacion porque permite demostrar el reconocimiento con imagenes cargadas manualmente.

Comando:

```powershell
cd C:\VID_AI
tools\run_app.bat
```

## 11. Firmware en ESP32-S3-EYE

El firmware funcional esta en:

```text
firmware/source/
```

Este firmware:

1. Inicializa pantalla LCD.
2. Inicializa camara OV2640.
3. Carga el modelo TFLite Micro.
4. Reserva memoria en PSRAM.
5. Ejecuta una inferencia de prueba.
6. Captura imagenes reales de la camara.
7. Preprocesa cada frame seleccionado.
8. Ejecuta inferencia cada cierto numero de frames.
9. Dibuja el diagnostico en la pantalla.

La placa usada reporto:

```text
ESP32-S3
Flash: 8 MB
PSRAM: 8 MB
Pantalla: 240x240
Camara: OV2640
Puerto probado: COM9
```

## 12. Por que se uso ESP-IDF

ESP-IDF es el framework oficial de Espressif para programar ESP32. Para este proyecto es mejor que MicroPython porque:

- permite usar TensorFlow Lite Micro con mejor control;
- permite manejar memoria PSRAM;
- permite integrar camara y pantalla usando BSP oficial;
- ofrece mejor rendimiento;
- permite configurar particiones de flash;
- es mas adecuado para firmware final.

MicroPython es practico para prototipos simples, pero para IA embebida con camara y LCD se vuelve limitado.

## 13. Como se integro el modelo a la placa

El archivo `.tflite` no se lee desde una microSD. Se convirtio a un arreglo C/C++ y se compilo dentro del firmware.

En el firmware aparece como:

```text
main/model/grape_leaf_model_data.cc
main/model/grape_leaf_model_data.h
```

Eso permite que el modelo quede dentro de la memoria flash del microcontrolador.

Ademas, se creo una tabla de particiones personalizada:

```text
partitions.csv
```

porque la aplicacion con modelo ocupa mas que una aplicacion normal.

## 14. Resultados reales medidos en placa

Mediciones obtenidas:

```text
Binario final: 0x34df00 bytes
Particion de aplicacion: 0x600000 bytes
Espacio libre aproximado: 45%
Modelo embebido: 2,743,600 bytes
Tensor arena usada: 939,540 bytes
Inferencia con camara: aproximadamente 1.62 s
```

Esto confirma que:

- el modelo cabe en la flash;
- la PSRAM funciona;
- TensorFlow Lite Micro ejecuta el modelo;
- la camara entrega frames;
- el resultado se muestra en LCD.

## 15. Correccion visual realizada

Al inicio aparecia un texto superpuesto con datos como FPS, CPU y ms. Ese texto provenia del monitor de rendimiento de LVGL.

Se corrigio desactivando:

```text
CONFIG_LV_USE_SYSMON
CONFIG_LV_USE_PERF_MONITOR
```

Ahora la pantalla debe mostrar solo:

```text
clase detectada
porcentaje
```

## 16. Que queda pendiente

Lo siguiente recomendado es:

1. Probar la placa con hojas reales de cada clase.
2. Registrar distancia, iluminacion, clase real, prediccion y porcentaje.
3. Comparar resultados con la matriz de confusion.
4. Ajustar preprocesamiento si la camara de la placa ve colores distintos.
5. Evaluar si conviene entrenar un modelo mas liviano para reducir el tiempo de inferencia.
6. Preparar una presentacion con:
   - problema;
   - metodologia;
   - dataset;
   - modelo;
   - metricas;
   - matriz de confusion;
   - despliegue en ESP32-S3-EYE;
   - limitaciones y trabajo futuro.

