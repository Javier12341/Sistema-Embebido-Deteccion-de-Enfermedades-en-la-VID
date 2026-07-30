# Flujo del conjunto de camara

1. Capture desde la interfaz y asigne `etiqueta_real`.
2. Complete `specimen_id` para hojas reales o `source_image_id` para una
   fotografia impresa. Varias tomas de la misma hoja usan el mismo ID.
3. Exporte un manifiesto deduplicado:

```powershell
python python\src\export_camera_manifest.py
```

4. Revise `camera_manifest.csv` y su resumen JSON.
5. Materialice el dataset experimental de cinco clases:

```powershell
python python\src\build_camera_training_splits.py
```

El segundo comando exige por defecto 30 grupos independientes de cada clase.
No modifica `data/grouped_splits` ni el modelo estable. Para una comprobacion
tecnica temprana se puede usar `--allow-incomplete`, pero ese resultado no es
valido para seleccionar el modelo final.

La clase `no_hoja` debe contener negativos variados: caja vacia, papel,
objetos, manos, paredes y escenas sin una hoja de vid. Una fotografia repetida
muchas veces cuenta como un solo `source_image_id`.
