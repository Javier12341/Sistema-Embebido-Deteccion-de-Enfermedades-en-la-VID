# Firmware experimental ROI v1.2

Esta carpeta no reemplaza `firmware/bin` ni la instantanea de
`baselines/stable_20260725`.

Perfiles:

- `optimized`: firmware normal con kernels ESP-NN 1.2.3.
- `ansi`: diagnostico con `CONFIG_NN_ANSI_C=y`, destinado a resolver paridad.

Ambos usan el mismo modelo int8 de cuatro clases, XCLK de 20 MHz, camara
RGB565 de 240x240 y ROI inicial `x=32, y=40, width=176, height=176`.

Compilar:

```powershell
tools\build_firmware_profiles.ps1 -Profile optimized
tools\build_firmware_profiles.ps1 -Profile ansi
```

Flashear de forma explicita:

```powershell
tools\flash_firmware_profile.ps1 -Profile ansi -Port COM9
```

El script solicita escribir `FLASH` antes de modificar la placa. Para volver al
comportamiento de fotograma completo no es necesario reflashear: desactive
`Usar ROI` en la interfaz.

Secuencia recomendada:

1. Flashear `ansi`.
2. Ejecutar paridad con una imagen fija.
3. Exigir misma clase y diferencia maxima de dos unidades int8.
4. Repetir con `optimized`.
5. Conservar ambos reportes en `results/parity`.
