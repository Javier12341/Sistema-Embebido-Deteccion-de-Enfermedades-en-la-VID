# Guion del video explicativo

Duración recomendada: 9 a 12 minutos. Resolución recomendada: 1080p, 30 fps.
La grabación principal debe salir desde la computadora. Use OBS Studio,
Xbox Game Bar o una herramienta equivalente.

## 0:00-0:35 — Presentación

- Nombre del proyecto y curso.
- Problema: variabilidad de enfermedades, cámaras e iluminación.
- Objetivo: clasificación local y trazable en tres perfiles de cómputo.

## 0:35-1:20 — Arquitectura

Mostrar el diagrama del informe.

- ESP32-S3-EYE: cámara, ROI e inferencia integrada.
- ESP32-S3 N16R8: recibe la fotografía del teléfono.
- Laptop: aplicación, modelo robusto e historial.
- Aclarar que la inferencia no depende de una nube.

## 1:20-2:10 — Dataset

- Base única: 2,937 imágenes y 2,138 grupos.
- Sección pública NGLD y sección propia multicámara.
- Cinco clases, incluida `no_hoja`.
- Explicar que la separación se hace por hoja, no por archivo.

## 2:10-3:00 — Procesamiento digital

Mostrar una captura con ROI.

- RGB565 de cámara y conversión a RGB.
- Recorte real de la región de interés.
- Redimensionamiento a 128, 160 o 224 según plataforma.
- Indicadores de iluminación y nitidez.
- Cuantización int8 para microcontroladores.

## 3:00-4:25 — Demostración ESP32-S3-EYE

1. Mostrar brevemente la caja, iluminación, placa y hoja.
2. Volver a la captura de pantalla de la laptop.
3. Conectar a `VID-ESP32-EYE`.
4. Abrir `tools\run_app.bat`.
5. Mostrar video, ROI y estado de conexión.
6. Analizar una hoja y explicar probabilidades, confianza y margen.
7. Guardar una evidencia y abrir el historial.

No prolongar la toma externa. La funcionalidad debe verse principalmente en
la grabación de pantalla.

## 4:25-5:40 — Demostración iPhone-ESP32-S3

1. Mostrar la ESP32-S3 N16R8 durante pocos segundos.
2. Conectar el teléfono a `VID-IPHONE-AI`.
3. Abrir `192.168.4.1`.
4. Tomar o seleccionar una foto.
5. Ejecutar “Analizar hoja”.
6. Explicar que el teléfono captura, pero la ESP32-S3 infiere.

Puede insertarse una grabación vertical del iPhone dentro del video 16:9.

## 5:40-6:40 — Aplicación de computadora

- Pestaña `Imagen local`.
- Selector de modelos.
- Clasificar una imagen.
- Comparar modelo legacy y modelo robusto.
- Mostrar que las clases y el tamaño de entrada cambian según el perfil.

## 6:40-7:40 — Resultados

Mostrar tablas o gráficas del informe.

- Embebido int8: 87.17 % macro F1.
- Laptop robusto: 94.70 % macro F1.
- Clase `no_hoja`: 99 % de recall en el modelo embebido evaluado.
- Inferencia física EYE: aproximadamente 1.6 s.
- Laptop: aproximadamente 48 ms en inferencia caliente.

No comparar como si todos los modelos usaran el mismo protocolo. Indicar
validación agrupada y resultados por dominio.

## 7:40-8:35 — Aporte al curso

Relacionar el proyecto con:

- representación y ecualización de color;
- transformaciones geométricas;
- convolución;
- filtros e indicadores de calidad;
- segmentación mediante ROI;
- cuantización;
- evaluación estadística y matriz de confusión.

## 8:35-9:25 — Limitaciones y mejoras

- Pocas hojas físicas independientes en la sección propia.
- Mildiu tiene menor recall en cámaras propias.
- La iluminación cambia la distribución de color.
- El diagnóstico debe confirmarse con un especialista.
- Próximo paso: más especímenes, sesiones y calibración por cámara.

## 9:25-10:00 — Cierre

- Mostrar brevemente el README y la estructura del repositorio.
- Resumir que el sistema funciona en EYE, S3 con teléfono y computadora.
- Finalizar con el principal resultado técnico y la utilidad académica.

## Configuración de grabación

- Lienzo: 1920 x 1080.
- Salida: MP4 H.264.
- 30 fps.
- Audio: 48 kHz.
- Fuente de pantalla: aplicación completa, no ventanas recortadas ilegibles.
- Escalar Windows a 100 % o 125 %.
- Silenciar notificaciones.
- Ocultar correos, claves institucionales y pestañas personales.
- Hacer una prueba de 30 segundos antes de la toma final.
