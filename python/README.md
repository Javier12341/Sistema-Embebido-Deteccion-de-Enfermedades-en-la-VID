# Python

## Entorno

```powershell
cd C:\VID_AI
tools\setup_python.bat
```

## Aplicación integrada

Con Windows conectado a `VID-ESP32-EYE`:

```powershell
tools\run_app.bat
```

La aplicación también clasifica archivos locales sin conectar la placa.

## Comandos académicos

```powershell
python\.venv\Scripts\python.exe python\src\evaluate_tflite.py
python\.venv\Scripts\python.exe python\src\evaluate_camera_captures.py
python\.venv\Scripts\python.exe python\src\audit_near_duplicates.py
python\.venv\Scripts\python.exe python\src\create_grouped_splits.py --materialize
```

Preparar nuevamente el dataset original:

```powershell
python\.venv\Scripts\python.exe python\src\prepare_dataset.py `
  --source "C:\ruta\Grapes Disease Dataset"
```

El comando solo reemplaza `data\clean_all`, `data\splits` y
`results\dataset`; no borra paridad, capturas ni entrenamiento.

## Entrenamiento

```powershell
python\.venv\Scripts\python.exe python\src\train_mobilenetv2.py
python\.venv\Scripts\python.exe python\src\export_tflite.py
```

Los candidatos para cámara se entrenan después de resolver la paridad:

```powershell
python\.venv\Scripts\python.exe python\src\train_camera_candidates.py
```

