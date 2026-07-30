# Empieza aqui

## 1. Comprobar la copia

Desde `C:\VID_AI`:

```powershell
tools\verify_project.bat
```

El verificador revisa codigo Python, dataset estable, particion agrupada,
capturas, modelo embebido, linea base congelada, perfiles de firmware, hashes y
notebooks sin modificar los datos.

## 2. Preparar Python

Requisitos:

- Windows 10 u 11
- Python 3.11 de 64 bits
- ESP-IDF 6.0.2 para compilar o flashear

Ejecutar una sola vez:

```powershell
tools\setup_python.bat
```

No se distribuye `.venv`; contiene rutas personales y se regenera en cada PC.

## 3. Probar imagenes locales

```powershell
python\.venv\Scripts\python.exe python\src\classify_tflite.py foto.jpg
```

Tambien se puede usar la pestana `Imagen local`:

```powershell
tools\run_app.bat
```

## 4. Probar ROI y paridad en la ESP32-S3-EYE

La primera prueba debe usar el perfil ANSI:

```powershell
tools\flash_firmware_profile.ps1 -Profile ansi -Port COM9
```

El script muestra el binario elegido y exige escribir `FLASH` antes de
modificar la placa. No se ejecuta automaticamente durante la instalacion.

Despues:

1. Conectar Windows manualmente a `VID-ESP32-EYE`.
2. Ejecutar `tools\run_app.bat`.
3. Activar `Usar ROI`.
4. Mantener la hoja dentro del rectangulo y los LED fuera.
5. Reunir al menos 20 fotogramas fijos para la prueba de paridad.

La entrada debe ser identica, la clase debe coincidir y la diferencia maxima
aceptable es de dos unidades int8. Luego se repite con:

```powershell
tools\flash_firmware_profile.ps1 -Profile optimized -Port COM9
```

Para restaurar la version estable se conserva
`tools\flash_prebuilt_COM9.bat`.

## 5. Registrar capturas validas

Antes de guardar:

- asignar la etiqueta real;
- usar `specimen_id` para una hoja real;
- usar `source_image_id` para una fotografia impresa;
- no guardar repetidamente el mismo `frame_id`.

Cada captura nueva conserva fotograma completo, ROI, RGB565, tensores int8,
ajustes del sensor, firmware y hash del modelo.

## 6. Preparar datos experimentales

La particion agrupada de cuatro clases esta en `data\grouped_splits`. Mantiene
todas las imagenes de un mismo grupo visual en una sola particion.

La futura base de cinco clases se crea solo despues de reunir al menos 30
grupos independientes por clase, incluida `no_hoja`:

```powershell
python\.venv\Scripts\python.exe python\src\export_camera_manifest.py
python\.venv\Scripts\python.exe python\src\build_camera_training_splits.py
```

Ninguno de estos comandos reemplaza el modelo ni los datos estables.

## 7. Referencias

- Guia del experimento: `EXPERIMENT_ROI_START.md`
- Detalle tecnico: `docs\experimental_roi_v1_2.md`
- Estado historico: `PROJECT_STATUS.md`
- Resultados de paridad: `results\parity`
- Capturas: `data\captures\captures.csv`
