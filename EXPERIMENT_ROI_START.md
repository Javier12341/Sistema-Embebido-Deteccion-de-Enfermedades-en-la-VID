# Inicio del experimento ROI

La version funcional anterior permanece en `baselines/stable_20260725`.
Los cambios nuevos son experimentales y no se flashean automaticamente.

## 1. Verificar Python

```powershell
tools\setup_python.bat
python\.venv\Scripts\python.exe -m unittest discover -s python\tests -v
```

## 2. Flashear el perfil de paridad

```powershell
tools\flash_firmware_profile.ps1 -Profile ansi -Port COM9
```

## 3. Abrir la interfaz

1. Conecte Windows a `VID-ESP32-EYE`.
2. Ejecute `tools\run_app.bat`.
3. Active `Usar ROI`.
4. Mantenga la hoja dentro del rectangulo y los LED fuera.
5. Complete etiqueta, `specimen_id` o `source_image_id` antes de guardar.

La interfaz conserva fotograma completo, ROI, RGB565, tensor int8 y ajustes de
sensor. No guarde varias veces el mismo `frame_id` salvo que sea intencional.

## 4. Paridad

Reuna al menos 20 fotogramas fijos con ANSI. El criterio es:

- entrada laptop/ESP32 identica;
- clase coincidente en 100%;
- diferencia maxima de dos unidades int8.

Despues repita con el perfil `optimized`.

## 5. Preparar cinco clases

```powershell
python\.venv\Scripts\python.exe python\src\export_camera_manifest.py
python\.venv\Scripts\python.exe python\src\build_camera_training_splits.py
```

El segundo comando no avanzara hasta reunir 30 grupos independientes por
clase, incluida `no_hoja`. Ninguno modifica los splits ni el modelo estables.
