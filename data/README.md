# Dataset unificado VID-UVA

## Descripción

El proyecto usa una sola base lógica descrita por
`multicamera_v1/manifests/master_manifest_v1.csv`. El manifiesto referencia dos
secciones de procedencia:

1. Imágenes públicas del dataset NGLD.
2. Capturas propias obtenidas con ESP32-S3-EYE e iPhone 13.

Las cinco etiquetas normalizadas son `bacteriana`, `mildiu`, `oidio`,
`saludables` y `no_hoja`.

## Composición

| Clase | Pública | ESP32-S3-EYE | iPhone 13 | Total |
|---|---:|---:|---:|---:|
| Bacteriana | 100 | 60 | 67 | 227 |
| Mildiu | 966 | 54 | 54 | 1,074 |
| Oídio | 400 | 54 | 34 | 488 |
| Saludables | 927 | 62 | 56 | 1,045 |
| No hoja | 0 | 52 | 51 | 103 |
| **Total** | **2,393** | **282** | **262** | **2,937** |

Hay 2,138 grupos de origen. Las vistas de una misma hoja se mantienen en una
sola partición durante la evaluación.

## Fuente pública

Niphad Grape Leaf Disease Dataset (NGLD), versión 4:

- URL: https://data.mendeley.com/datasets/8nnd2ypcv3/4
- DOI: `10.17632/8nnd2ypcv3.4`
- Licencia: CC BY 4.0
- Autores: Madhuri Dharrao, Deepak Dharrao, Rakesh Sonawane y Nilima Zade.

El proyecto conserva 2,393 imágenes utilizables después de normalizar clases,
verificar archivos y eliminar duplicados exactos. No se atribuye la autoría de
las imágenes públicas al grupo.

## Datos propios

Las 544 capturas propias se almacenan en:

```text
data/multicamera_v1/images/
|-- esp32_eye/
`-- iphone/
```

Cada carpeta se divide por clase. El manifiesto registra dispositivo,
espécimen, sesión, orientación, cara, ambiente, grupo de separación y rol de
evaluación cuando la información está disponible.

## Manifiestos

- `esp32_eye_manifest.csv`: capturas de la ESP32-S3-EYE.
- `iphone_manifest.csv`: capturas del iPhone 13.
- `multicamera_manifest.csv`: unión de capturas propias.
- `master_manifest_v1.csv`: unión lógica con la sección pública.
- `master_manifest_v1.summary.json`: conteos, folds, semilla y SHA-256.

La semilla es 42 y la validación usa cinco folds agrupados. Las aumentaciones
se aplican únicamente al entrenamiento después de la división.

## Distribución para la entrega

El repositorio de código debe incluir los manifiestos, scripts y esta
documentación. Las imágenes propias pueden publicarse mediante Git LFS o como
un archivo de datos separado enlazado desde este documento. Las imágenes NGLD
se obtienen desde Mendeley Data para respetar su fuente y licencia.

No deben publicarse rutas absolutas de computadoras personales. Después de
descargar las imágenes, ejecute:

```powershell
tools\validate_multicamera_dataset.py
```

o el verificador integral:

```powershell
tools\verify_project.bat
```
