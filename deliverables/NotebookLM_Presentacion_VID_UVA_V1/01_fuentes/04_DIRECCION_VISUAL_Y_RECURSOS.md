# Dirección visual y recursos

## Personalidad

La presentación debe sentirse como una herramienta científica botánica
contemporánea: rigurosa, clara, natural y tecnológica. No debe parecer una
plantilla genérica de inteligencia artificial ni un dashboard comercial.

## Paleta sugerida

- verde estructural oscuro: `#123B2C`;
- verde principal: `#23845E`;
- verde suave: `#DDEBE2`;
- fondo: blanco o `#F3F6F2`;
- texto: `#17251E`;
- texto secundario: `#66746C`;
- bacteriana: `#C9563C`;
- mildiu: `#768B3E`;
- oídio: `#C28A24`;
- saludable: `#23845E`;
- no hoja: `#68746D`.

No usar morado dominante, degradados brillantes, fondos negros continuos,
efectos de neón, esferas decorativas, hojas artificiales flotantes ni
ilustraciones médicas genéricas.

## Composición

- Formato 16:9.
- Una idea principal por diapositiva.
- Títulos informativos, no títulos genéricos como “Información”.
- Fotografías grandes cuando la diapositiva trate de adquisición o síntomas.
- Diagramas horizontales para procesos.
- Gráficas con anotaciones puntuales, no leyendas innecesarias.
- Tablas solamente cuando una comparación precise valores exactos.
- Máximo aproximado de 35 a 45 palabras visibles por diapositiva, salvo una
  tabla técnica estrictamente necesaria.
- Evitar seis tarjetas idénticas o la misma cuadrícula repetida.
- Alternar fotografía dominante, diagrama, comparación, cifra y gráfica.
- Mantener márgenes amplios y alineación consistente.
- No deformar fotografías ni logos.

## Recursos disponibles

La carpeta `02_recursos_visuales` contiene:

- `dataset_composition.png`: distribución de clases por dominio;
- `dataset_domains.png`: participación de fuentes;
- `sample_grid.png`: ejemplos de clases y cámaras;
- `roi_schematic.png`: recorte y redimensionamiento de ROI;
- `training_curves_laptop.png`: evolución de entrenamiento;
- `model_performance.png`: comparación de exactitud y macro F1;
- `recall_by_class.png`: sensibilidad por clase;
- `confusion_embedded.png`: matriz del modelo embebido;
- `confusion_laptop.png`: matriz del modelo robusto;
- `resource_footprint.png`: tamaños de modelos;
- `interface_laptop.png`: aplicación PySide6;
- `interface_mobile.png`: interfaz web iPhone--ESP32-S3;
- `esp32_s3_n16r8.jpg`: tarjeta genérica de inferencia.

Usar preferentemente estas figuras. Si NotebookLM genera una visual nueva,
debe representar fielmente la arquitectura descrita y no inventar sensores,
placas, enfermedades ni porcentajes.

## Logos

Los logos originales que agregue el usuario tienen prioridad sobre cualquier
recreación. Usarlos:

- en la portada, de forma proporcionada;
- opcionalmente en la diapositiva final;
- pequeños y discretos en separadores, si el diseño lo requiere.

No recolorear, estirar, recortar ni generar versiones aproximadas.

## Movimiento y ritmo

La presentación debe tener ritmo visual aunque el PDF no posea animaciones:

- usar secuencias de proceso claras;
- revelar complejidad de forma gradual entre diapositivas;
- variar la escala de imágenes;
- mantener transiciones conceptuales visibles;
- evitar repetir exactamente la misma estructura.

En PowerPoint, aplicar después transiciones discretas de 0.3 a 0.5 segundos,
preferentemente desvanecimiento. No usar giros, rebotes ni movimientos
decorativos.

