# Guion narrativo de 28 diapositivas

La presentación debe contar una historia técnica, no reproducir el informe
capítulo por capítulo. Cada diapositiva debe responder una pregunta concreta.

## 1. Portada

**Pregunta:** ¿Qué se desarrolló?

Título del sistema, universidad, facultad, escuela, curso, docente e
integrantes. Usar los logos originales con proporción correcta.

## 2. Una necesidad real en la vid

**Pregunta:** ¿Por qué importa reconocer síntomas en hojas?

Mostrar una hoja en primer plano y explicar el valor de una inspección rápida,
trazable y portátil en la región Piura.

## 3. El problema no es solo entrenar una red

**Pregunta:** ¿Qué convierte esto en un problema de PDS2?

Representar la cadena completa: luz, cámara, color, ROI, resolución,
cuantización, inferencia y decisión.

## 4. Objetivo y alcance

**Pregunta:** ¿Qué hace y qué no hace el sistema?

Cinco clases operativas. Aclarar que clasifica una imagen o ROI y no reemplaza
el diagnóstico de un especialista.

## 5. Arquitectura multicámara

**Pregunta:** ¿Cómo se conectan todos los componentes?

Diagrama con tres rutas: ESP32-S3-EYE, ESP32-S3 N16R8 con iPhone y computadora.

## 6. Plataforma ESP32-S3-EYE

**Pregunta:** ¿Por qué puede ejecutar IA?

Presentar SoC, flash, PSRAM, OV2640, LCD, Wi-Fi y función concreta en el
proyecto.

## 7. Plataforma ESP32-S3 N16R8 e iPhone

**Pregunta:** ¿Cómo se obtiene mejor imagen sin ejecutar la IA en el teléfono?

Explicar que el iPhone captura y prepara; el ESP32-S3 recibe 76800 bytes y
ejecuta la inferencia.

## 8. Ambiente de adquisición

**Pregunta:** ¿Qué condiciones debían controlarse?

Altura, fondo mate, iluminación neutra, hoja dentro de ROI, ausencia de manos y
LED directos.

## 9. Una sola base de datos

**Pregunta:** ¿Cómo se integraron imágenes públicas y propias?

2937 imágenes, 2138 grupos, dos secciones de procedencia y tres dominios de
cámara.

## 10. Composición por clase y dominio

**Pregunta:** ¿Qué balance y diferencias contiene la base?

Usar las gráficas de composición y participación de dominios. Resaltar la alta
representación pública de mildiu y la presencia de no hoja solo en capturas
propias.

## 11. Calidad y prevención de filtración

**Pregunta:** ¿Cómo se evita una métrica engañosa?

Duplicados, grupos de origen, cinco particiones agrupadas y aumentación solo en
entrenamiento.

## 12. Cadena de procesamiento digital

**Pregunta:** ¿Qué transformaciones recibe cada imagen?

Mostrar el flujo completo desde captura hasta decisión, con una frase por
etapa.

## 13. RGB565 no es int8

**Pregunta:** ¿Qué representa cada formato?

Comparación visual y conceptual. RGB565 pertenece a la captura; int8 pertenece
al tensor y al modelo cuantizado.

## 14. Región de interés real

**Pregunta:** ¿Cómo se evita que el modelo aprenda LEDs y paredes?

Mostrar fotograma 240 x 240, ROI y redimensionamiento. Aclarar que el recorte es
funcional, no solamente una guía dibujada.

## 15. Iluminación, histograma y color

**Pregunta:** ¿Por qué una misma hoja puede cambiar de predicción?

Explicar exposición, dominante cromática, saturación y diferencia entre cámaras.
Usar el caso de iluminación magenta frente a iluminación neutra.

## 16. Aumentación y preparación

**Pregunta:** ¿Cómo se mejora la variabilidad sin inventar enfermedades?

Rotación, escala, perspectiva, exposición, gamma, saturación, ruido,
desenfoque moderado, compresión y simulación RGB565.

## 17. ¿Por qué varios modelos?

**Pregunta:** ¿Por qué no usar una única red para todo?

Comparar restricciones de EYE, N16R8 y computadora. “Más robusto” significa
mejor desempeño dentro del presupuesto, no simplemente más tamaño.

## 18. Legacy V1

**Pregunta:** ¿Qué aporta conservar el modelo anterior?

Modelo de cuatro clases, compatibilidad con imágenes públicas y referencia
histórica. No presentarlo como sustituto de las versiones multicámara.

## 19. Modelo compacto para EYE

**Pregunta:** ¿Cuál es la versión de mínima huella?

MobileNetV2 alpha 0.35, 128 x 128, int8, tamaño cercano a 650 kB, exactitud
80.42% y macro F1 79.52%.

## 20. Modelo embebido seleccionado

**Pregunta:** ¿Cuál ofrece el mejor equilibrio para ESP32-S3?

MobileNetV2 alpha 0.75, 160 x 160, int8, exactitud 87.15% y macro F1 87.17%.

## 21. Modelo robusto de computadora

**Pregunta:** ¿Qué se obtiene con más capacidad de cómputo?

EfficientNetV2-B0, 224 x 224, float32, exactitud 94.71% y macro F1 94.70%.

## 22. Cómo se evaluó

**Pregunta:** ¿Qué significan exactitud, recall y macro F1?

Explicación breve con énfasis en macro F1 por desbalance de clases. Diferenciar
validación agrupada, validación cruzada y prueba histórica.

## 23. Comparación global de modelos

**Pregunta:** ¿Qué muestran los resultados principales?

Usar la gráfica de exactitud y macro F1. Evitar declarar un ganador absoluto
sin indicar el protocolo.

## 24. Sensibilidad y matrices de confusión

**Pregunta:** ¿En qué clases funciona mejor y dónde debe mejorar?

Usar recall por clase y una matriz de confusión. Resaltar no hoja y saludables;
explicar la debilidad de mildiu embebido en capturas propias.

## 25. Memoria, tamaño y latencia

**Pregunta:** ¿Cabe y responde en el hardware real?

Modelo, aplicación, arena, partición e inferencia EYE de 1.59 a 1.61 s.
Comparar con aproximadamente 48 ms en computadora.

## 26. Interfaces y trazabilidad

**Pregunta:** ¿Cómo interactúa una persona con el sistema?

Mostrar interfaz PySide6 e interfaz móvil. Vista de cámara, ROI, análisis,
probabilidades, captura e historial.

## 27. Demostración y lectura responsable

**Pregunta:** ¿Cómo se presentará funcionando?

Secuencia breve: colocar hoja, estabilizar exposición, analizar, observar cinco
probabilidades y guardar evidencia. La confianza no equivale a certeza
agronómica.

## 28. Conclusiones y siguiente avance

**Pregunta:** ¿Qué quedó demostrado?

Cerrar con tres mensajes:

1. integración completa de PDS2, CNN y sistemas embebidos;
2. versiones funcionales para EYE, N16R8 y computadora;
3. mejora futura mediante más hojas físicas independientes y diversidad de
   dominio.

Terminar con una imagen limpia de hoja y una frase breve, no con una lista larga.

