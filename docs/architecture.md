# Implementación ESP32-S3-EYE e interfaz Python

## 1. Objetivo de esta versión

Esta versión conserva el modelo TFLite int8 actual y añade la infraestructura
necesaria para observar qué recibe realmente la cámara. El propósito inmediato
no es afirmar una precisión de campo, sino separar dos posibles causas de error:

1. Diferencias entre el preprocesamiento de la ESP32 y el de la laptop.
2. Falta de generalización del modelo ante imágenes de la cámara.

La inferencia embebida continúa siendo la demostración principal. La laptop
sirve como monitor, control y herramienta de validación.

## 2. Arquitectura

```text
OV2640, 240 x 240, RGB565
            |
            v
     último fotograma
       /     |      \
      /      |       \
 JPEG     TFLite     RGB565 exacto
 Wi-Fi    Micro      descargable
   |         |             |
   v         v             v
 Video    resultado     TFLite laptop
          ESP32         y métricas
```

El callback de cámara solo copia el fotograma más reciente. La codificación
JPEG y la inferencia se ejecutan en tareas separadas, de modo que una inferencia
de aproximadamente 1.6 segundos no detiene la captura.

## 3. Memoria de la placa

El firmware usa PSRAM para:

- Tensor arena de 1.5 MB.
- Último fotograma RGB565.
- Fotograma exacto de inferencia.
- Espacios de trabajo RGB565/RGB888 para JPEG.
- JPEG publicado por el servidor.

La arena anterior reservaba 5 MB, aunque la medición real era cercana a 940 KB.
La reducción deja memoria para Wi-Fi y video sin modificar el modelo.

El binario compilado ocupa aproximadamente 4.15 MB en una partición de 6 MB.

## 4. Pantalla de la ESP32-S3-EYE

La LCD ya no muestra la cámara. Permanece en blanco y funciona como iluminador.
La retroiluminación se controla por PWM desde la interfaz:

- Encendido o apagado.
- Brillo entre 0% y 100%.

Esto evita tener que mirar simultáneamente la placa y la laptop.

## 5. Red y API

La placa trabaja como punto de acceso Wi-Fi:

```text
SSID: VID-ESP32-EYE
Clave: uva-esp32
IP: 192.168.4.1
```

El control usa el puerto 80. El video usa otro servidor en el puerto 81 para
que una conexión MJPEG persistente no bloquee los comandos.

La conexión a `VID-ESP32-EYE` es manual. El firmware, la interfaz y los
lanzadores no desconectan ni cambian redes de Windows automáticamente. En una
laptop con un solo adaptador Wi-Fi, conectarse a la placa implica pausar
temporalmente la conexión Wi-Fi a Internet.

| Método | Ruta | Función |
|---|---|---|
| GET | `/api/v1/status` | Estado, memoria, ajustes y última predicción |
| GET | `/api/v1/stream.mjpeg` | Video JPEG, puerto 81 |
| POST | `/api/v1/infer` | Solicita una inferencia manual |
| GET | `/api/v1/prediction` | Obtiene la última predicción |
| GET | `/api/v1/inference-frame.rgb565?id=N` | Descarga el frame exacto |
| POST | `/api/v1/light` | Controla la luz LCD |
| POST | `/api/v1/settings` | Configura intervalo, JPEG y FPS |

Cada resultado incluye `frame_id`, cuatro probabilidades, clase principal,
confianza, margen y latencia. El `frame_id` enlaza inequívocamente la predicción
con el fotograma guardado.

## 6. Preprocesamiento y paridad

El modelo recibe `160 x 160 x 3`, tipo int8. Su cuantización de entrada es:

```text
scale = 1.0
zero_point = -128
```

Por tanto, un canal RGB de 0 a 255 se convierte a int8 restando 128. No se
normaliza a 0..1 antes de cuantizar.

El firmware:

1. Lee RGB565 en little-endian.
2. Expande 5/6 bits a RGB888.
3. Redimensiona de 240 a 160 con el mismo índice entero por vecino cercano.
4. Aplica la escala y el punto cero del tensor.
5. Ejecuta TFLite Micro.

La laptop reproduce exactamente esos pasos cuando procesa un frame de la
placa. El script `validate_esp32_parity.py` ejecuta 20 comparaciones. El criterio
es 100% de coincidencia de clase y diferencia máxima de dos unidades int8.
El lanzador `tools/validar_paridad_esp32.bat` guía esta prueba sin
modificar por sí mismo la conexión de Windows.

## 7. Interfaz PySide6

La interfaz tiene tres pestañas:

### ESP32 en vivo

- Video con guía central.
- Reconexión automática.
- Diagnóstico ESP32 y laptop.
- Barras para las cuatro clases.
- Indicador de paridad.
- Análisis automático o manual.
- Control de luz, brillo, FPS y calidad JPEG.
- Etiqueta real opcional, notas y guardado.
- Brillo, contraste, nitidez, sombras y sobreexposición.

### Imagen local

Mantiene la posibilidad de seleccionar una imagen de la computadora y
clasificarla con el TFLite.

### Historial

Muestra las capturas guardadas y permite filtrar por etiqueta real y
coincidencia ESP32/laptop.

Red, video e inferencia se ejecutan en hilos separados para que la ventana no
se congele.

## 8. Capturas y trazabilidad

Las capturas se almacenan en:

```text
data/captures/
  images/
  captures.csv
```

El PNG se genera desde el RGB565 exacto usado por la IA, no desde el JPEG del
video. El CSV registra predicciones, probabilidades, calidad de imagen, brillo
LCD, latencia, etiqueta real y notas.

## 9. Evaluación académica

El proceso recomendado es:

1. Ejecutar al menos 20 pruebas de paridad.
2. Reunir un piloto de 10 capturas por clase.
3. Llegar a 30 imágenes independientes por clase.
4. Ejecutar `evaluate_camera_captures.py`.
5. Revisar matriz de confusión, macro F1 y recall por clase.
6. Entrenar candidatos solo después de corregir duplicados y balance.
7. Ejecutar `compare_camera_models.py` sobre las mismas capturas.

Un candidato reemplaza al actual únicamente si aumenta al menos 0.05 el macro
F1 y conserva recall mínimo de 0.70 en cada clase.

### División por grupos visuales

`create_grouped_splits.py` calcula un hash perceptual de 64 bits y une imágenes
visualmente cercanas antes de asignar `train`, `val` y `test`. Así, todas las
variantes detectadas de una misma fotografía permanecen en una sola división.

La auditoría reproducible del conjunto limpio obtuvo:

- 2393 imágenes.
- 2074 grupos visuales.
- 307 grupos con más de una imagen.
- Grupo mayor de 4 imágenes.
- Cero grupos compartidos entre divisiones.

La nueva asignación conserva exactamente `70%`, `15%` y `15%` por clase. El
manifiesto está en
`results/dataset/manifest_grouped_splits.csv`. Las imágenes no se copian
hasta ejecutar explícitamente:

```powershell
python\.venv\Scripts\python.exe python\src\create_grouped_splits.py --materialize
```

### Modelos candidatos

`train_camera_candidates.py` prepara una comparación controlada de:

- MobileNetV2 `160x160`, `alpha=1.0`.
- MobileNetV2 `128x128`, `alpha=0.35`.
- CNN separable compacta `128x128`.

Los tres usan pesos por clase, parada temprana y aumentación que representa
variaciones de cámara: giro, traslación, escala, contraste, brillo y ruido. El
script exporta cada candidato a int8. Por seguridad metodológica, exige que
exista primero un registro de capturas de cámara etiquetadas.

## 10. No concluyente

La interfaz muestra `No concluyente` cuando:

```text
confianza < 60%
o
margen entre las dos primeras clases < 15%
```

El modelo sigue produciendo cuatro probabilidades; esta regla evita presentar
una decisión débil como diagnóstico seguro. Los umbrales deberán calibrarse con
capturas reales.

## 11. Limitaciones

- Las fotos impresas validan integración técnica, no precisión agronómica.
- El modelo actual puede haber aprendido fondos o estilos fotográficos.
- La clase bacteriana está menos representada.
- Las métricas del conjunto original pueden ser optimistas por imágenes casi
  duplicadas entre divisiones.
- La evaluación de campo requiere hojas reales de Piura, iluminación variable
  y etiquetado confiable.

## 12. Verificación técnica realizada

La versión instalada en la placa fue comprobada por monitor serial:

- ESP32-S3 revisión 0.2, flash de 8 MB y PSRAM octal de 8 MB.
- LCD inicializada a `240x240` y brillo al 100%.
- Cámara OV2640 detectada y flujo RGB565 `240x240` iniciado.
- Modelo int8 de 2 743 600 bytes cargado.
- Tensor arena: 939 544 bytes usados de 1 572 864 bytes reservados.
- Calentamiento e inferencias automáticas de aproximadamente 1.6 a 1.9 s.
- SoftAP iniciado en `192.168.4.1`.
- API de control iniciada en el puerto 80.
- servidor MJPEG iniciado en el puerto 81.
- Sin reinicios después del ajuste que ubica la pila del servidor MJPEG en
  PSRAM.

Windows también confirmó asociación WPA2 con la placa, dirección
`192.168.4.2`, canal 1 y señal del 100%. La prueba automatizada de 20 pares se
deja como procedimiento reproducible para ejecutarla durante la sesión de
demostración, cuando la laptop esté conectada manualmente a la placa.
