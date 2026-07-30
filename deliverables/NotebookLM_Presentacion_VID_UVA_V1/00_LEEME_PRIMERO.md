# Paquete para la presentación en NotebookLM

Este paquete está preparado para producir una presentación universitaria de
28 diapositivas sobre el proyecto VID-UVA V1.

## 1. Cree un notebook nuevo

Nombre recomendado:

`VID-UVA V1 | Presentación final PDS2`

NotebookLM trabaja con las fuentes de cada notebook de manera independiente.
Para evitar que mezcle información de otros cursos, use un notebook nuevo.

## 2. Suba estas fuentes

En el panel **Fuentes**, agregue:

1. `01_fuentes/01_Informe_Final_PDS2_VID_UVA_V1.pdf`
2. `01_fuentes/02_DATOS_CLAVE_VERIFICADOS.md`
3. `01_fuentes/03_GUION_DE_28_DIAPOSITIVAS.md`
4. `01_fuentes/04_DIRECCION_VISUAL_Y_RECURSOS.md`
5. Las imágenes de `02_recursos_visuales` que desee priorizar. Se recomienda
   subir las 13 porque NotebookLM admite imágenes como fuentes en computadora.

El PDF es la fuente técnica principal. Los otros documentos ayudan a que
NotebookLM respete la narrativa, las cifras y el estilo de la exposición.
Trabaje desde la versión web de computadora; la aplicación móvil admite menos
tipos de fuente.

## 3. Agregue los logos

Coloque en `03_logos_agregar`:

- logo oficial de la Universidad Nacional de Piura;
- logo de la Facultad de Ciencias;
- logo de la Escuela Profesional de Ingeniería Electrónica y
  Telecomunicaciones.

Use archivos PNG con fondo transparente y buena resolución. Súbalos también al
notebook. Si NotebookLM no reproduce un logo con fidelidad, inserte el archivo
original manualmente después de descargar el PowerPoint.

Los logos deben aparecer solamente en la portada, separadores principales o
cierre. No deben repetirse grandes en todas las diapositivas.

## 4. Genere la presentación

En el panel **Studio**:

1. Seleccione **Presentación**.
2. Abra la personalización con el icono de lápiz.
3. Formato: **Diapositivas del presentador**.
4. Idioma: **Español**.
5. Extensión: **Larga**.
6. Pegue íntegramente el contenido de
   `PROMPT_NOTEBOOKLM_PRESENTACION.txt`.
7. Pulse **Generar**.

El prompt solicita crear directamente el artefacto, no responder con un plan.

## 5. Revise antes de exponer

Compruebe:

- que existan entre 25 y 30 diapositivas, idealmente 28;
- que las métricas coincidan con `02_DATOS_CLAVE_VERIFICADOS.md`;
- que no se confunda exactitud con macro F1;
- que no se presente el sistema como diagnóstico agronómico definitivo;
- que “una base de datos” se mantenga como concepto central;
- que RGB565 no se confunda con int8;
- que la ESP32-S3-EYE y la ESP32-S3 N16R8 tengan funciones distintas;
- que las imágenes no estén deformadas ni los logos sean recreados;
- que ninguna diapositiva parezca una pared de texto.

NotebookLM permite descargar la presentación en PDF o PowerPoint. Descargue
preferentemente el `.pptx` para corregir logos, alineación y textos finales.

Ayuda oficial:
https://support.google.com/notebooklm/answer/16757456?hl=es
