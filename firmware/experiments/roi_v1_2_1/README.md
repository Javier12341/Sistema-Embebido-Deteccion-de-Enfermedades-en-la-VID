# Firmware ROI v1.2.1

Correccion diagnostica sobre v1.2:

- conserva el mismo modelo int8 y el mismo ROI;
- conserva el perfil ANSI para paridad;
- mueve la tarea de vista JPEG al nucleo 0;
- mantiene la inferencia en el nucleo 1;
- evita que una inferencia ANSI de aproximadamente 11 segundos impida
  actualizar por completo la vista previa.

El binario anterior permanece en `../roi_v1_2/ansi`.

Flasheo:

```powershell
tools\flash_firmware_profile.ps1 `
  -ReleaseName roi_v1_2_1 `
  -Profile ansi `
  -Port COM12
```
