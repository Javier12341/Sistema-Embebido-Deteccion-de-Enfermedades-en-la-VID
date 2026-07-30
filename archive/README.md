# Politica de archivo

`archive/` recibe elementos sustituidos antes de cualquier limpieza. No es una
papelera automatica.

Cada movimiento debe registrarse en `manifest.csv` con:

- fecha UTC;
- ruta original;
- ruta archivada;
- SHA-256;
- motivo;
- responsable.

Los datasets originales, el modelo `legacy_v1` y los firmwares de recuperacion
no se eliminan.
