# Linea base estable 2026-07-25

Esta carpeta es una instantanea de recuperacion. No se modifica durante los
experimentos de ROI, sensor, paridad ni reentrenamiento.

Contenido esperado:

- codigo fuente estable comprimido;
- modelo TFLite int8 utilizado;
- binarios de firmware funcionales;
- manifiesto SHA-256;
- resumen de capturas y validaciones disponibles al congelar la version.

Para comparar un experimento se debe registrar:

1. SHA-256 del modelo.
2. SHA-256 del binario de aplicacion.
3. version de ESP-IDF y componentes.
4. configuracion del sensor y ROI.
5. conjunto exacto de fotogramas evaluados.

No copiar un binario experimental sobre esta carpeta. La promocion de una
nueva version estable se hace creando una instantanea nueva y conservando esta.
