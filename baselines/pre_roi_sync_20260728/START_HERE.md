# Empieza aquí

## 1. Comprobar la copia

Desde `C:\VID_AI`:

```powershell
tools\verify_project.bat
```

El verificador revisa estructura, código Python, capturas, modelo embebido,
hashes y notebooks sin modificar los datos.

## 2. Preparar Python

Requisitos:

- Windows 10 u 11
- Python 3.11 de 64 bits
- Espacio libre suficiente para TensorFlow

Ejecutar:

```powershell
tools\setup_python.bat
```

No se distribuye `.venv`; contiene rutas personales y se regenera en cada PC.

## 3. Probar imágenes locales

```powershell
python\.venv\Scripts\python.exe python\src\classify_tflite.py foto.jpg
```

También se puede abrir la aplicación y usar la pestaña `Imagen local`:

```powershell
tools\run_app.bat
```

## 4. Usar la ESP32-S3-EYE

1. Conectar la placa por USB.
2. Flashear con `tools\flash_prebuilt_COM9.bat`.
3. Si el puerto no es COM9, ejecutar antes `set ESP_PORT=COMx`.
4. Conectar manualmente Windows a `VID-ESP32-EYE`.
5. Abrir `tools\run_app.bat`.

La conexión a la placa puede reemplazar temporalmente el acceso a Internet si
la laptop solo tiene un adaptador Wi-Fi.

## 5. Analizar los resultados

- Notebook explicativo: `python\notebooks\project_guide.ipynb`
- Auditoría reciente: `python\notebooks\esp32_audit_20260719.ipynb`
- Estado actual: `PROJECT_STATUS.md`
- Resultados de paridad: `results\parity`
- Capturas etiquetadas: `data\captures\captures.csv`

## 6. Compilar firmware

Instalar ESP-IDF 6.0.2 y ejecutar:

```powershell
tools\open_idf.bat
idf.py build
idf.py -p COM9 flash
```

`build` y `managed_components` no se distribuyen porque ESP-IDF los regenera
desde `dependencies.lock`.
