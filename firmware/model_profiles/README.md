# Perfiles de modelos embebidos

Cada firmware publicado contiene un solo modelo. No se reemplaza el archivo
estable directamente.

Perfiles previstos:

| Perfil | Registro | Entrada | Formato | Limite del modelo |
|---|---|---:|---|---:|
| `legacy_v1` | publicado | 160x160 | int8 | 2.74 MB actuales |
| `multicam_eye_v1` | candidato | 128x128 | int8 | 3.5 MB |
| `multicam_s3_v1` | candidato | 160x160 | int8 | 3.5 MB |

Para publicar un perfil nuevo deben coincidir:

1. El binario TFLite y su SHA-256 en `models/registry.json`.
2. `model_id`, `model_sha256`, `input_shape` y `labels` del endpoint de estado.
3. Los operadores registrados en TFLite Micro.
4. La entrada generada por Python y la entrada generada por el firmware.
5. Las salidas int8 dentro de una diferencia maxima de dos unidades.

MobileNetV3 requiere verificar `HARD_SWISH` antes de compilar. El modelo no
se considera publicable solo porque quepa en flash.
