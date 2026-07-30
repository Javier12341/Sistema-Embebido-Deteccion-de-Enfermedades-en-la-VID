# VID Capture Station

Aplicacion independiente para construir un conjunto de imagenes de hojas de vid
con la camara de la ESP32-S3-EYE. No clasifica enfermedades y no necesita
TensorFlow.

## Objetivo

- Mostrar el video de la ESP32-S3-EYE en una vista grande.
- Mostrar el ROI ampliado sin bandas negras.
- Aplicar el ROI real en el firmware y descargar ese recorte.
- Guardar el fotograma completo y el ROI vinculados por el mismo `frame_id`.
- Registrar trazabilidad de planta, hoja, ambiente y operador.
- Calcular indicadores de calidad sobre el ROI, no sobre la vista completa.

## Instalacion

Se recomienda Windows 10 u 11 y Python 3.11 o 3.12.

1. Ejecute `install.bat`.
2. Espere a que termine la instalacion.
3. Ejecute `verify.bat`.
4. Conecte la laptop a `VID-ESP32-EYE`.
5. Ejecute `run.bat`.

La aplicacion usa PySide6, Requests, Pillow y NumPy. El instalador tambien
incluye `esptool` para poder cargar el firmware precompilado sin una
instalacion completa de ESP-IDF.

En la computadora principal tambien puede ejecutarse
`run_with_vid_env.bat`. Este lanzador reutiliza el entorno existente en
`C:\VID_AI\python\.venv` y permite probar la aplicacion sin reinstalar
dependencias. Para otra laptop se deben usar `install.bat` y `run.bat`.

## ROI aprobado

La configuracion inicial es:

```text
x = 40
y = 55
ancho = 160
alto = 160
```

`ROI ampliado` recorta la vista previa para facilitar el encuadre. Al capturar,
la aplicacion descarga el RGB565 completo y el ROI RGB565 asociado al mismo
fotograma. Por tanto, el rectangulo no es solamente visual.

## Registro requerido

Para hojas reales se solicitan:

- Etiqueta real.
- Planta ID.
- Especimen ID.
- Cara de la hoja.
- Orientacion.
- Tamano.
- Operador.
- Sesion ID.
- Ambiente ID.

La clase `no_hoja` no exige planta ni especimen.

## Archivos generados

```text
data/captures/
|-- captures.csv
|-- images/
|   |-- full/
|   `-- roi/
|-- raw/
|   |-- full_rgb565/
|   `-- roi_rgb565/
`-- metadata/
```

El PNG del ROI es la imagen principal para el futuro entrenamiento. El
fotograma completo, RGB565 y JSON permiten auditar o reconstruir la captura.

## Compatibilidad de firmware

La aplicacion utiliza primero `POST /api/v1/capture`, que congela el frame sin
ejecutar la IA. Si la placa conserva el firmware anterior, utiliza
temporalmente `/api/v1/infer` para congelar el mismo RGB565 y oculta cualquier
prediccion. Ese modo es compatible, pero tarda mas.

El firmware incluido es exclusivamente para una **ESP32-S3-EYE**. No debe
flashearse en el ESP32-S3 generico conectado actualmente como `COM13`, porque
esa placa no comparte la camara, pantalla ni asignacion de pines de la S3-EYE.
El puerto COM de la S3-EYE puede cambiar; debe confirmarse antes de ejecutar
`flash_firmware.bat`.

El flasheador solicita escribir `EYE` antes de continuar. Esta confirmacion
evita elegir por descuido el puerto del ESP32-S3 generico.

## Reglas de adquisicion

- Una hoja por ROI.
- Fondo mate y neutro.
- Luz blanca uniforme, sin dominante morada.
- Mismo montaje y distancia durante una sesion.
- Evitar reflejos y sombras pronunciadas.
- No guardar varias veces el mismo `frame_id`.
- Originales y variaciones de una misma hoja deben compartir `specimen_id`.

## Continuar el trabajo

Los nombres acordados para reanudar cada linea de desarrollo estan en
`ACTIVATION_MARKERS.md`.
