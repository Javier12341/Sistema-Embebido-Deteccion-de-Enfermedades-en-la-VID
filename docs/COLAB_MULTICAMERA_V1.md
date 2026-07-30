# Ejecutar el entrenamiento en Colab

El manifiesto maestro conserva rutas absolutas de Windows para auditoria. El
entrenador las reubica automaticamente debajo de `--source-root`, sin editar
el CSV ni cambiar sus hashes.

La carpeta subida a Drive o Colab debe conservar como minimo:

```text
VID_AI/
  data/
  ml/
  models/registry.json
```

Ejemplo en Colab:

```python
from google.colab import drive
drive.mount("/content/drive")
```

```bash
cd /content/drive/MyDrive/VID_AI
pip install -r ml/requirements.txt
python ml/src/train_multicamera.py \
  --target laptop \
  --candidate efficientnetv2b0_224 \
  --fold 0 \
  --source-root /content/drive/MyDrive/VID_AI
```

Se deben ejecutar los folds `0` a `4`. No se debe generar una division
aleatoria nueva desde carpetas. Los resultados se guardan en
`results/training_multicamera_v1/`.

Antes de comparar resultados, confirme que el `manifest_sha256` de cada
`run.json` sea:

```text
C1D3765624789B84BAEB5E98233082F1C62A938591226052A07245DE5AB16E7A
```
