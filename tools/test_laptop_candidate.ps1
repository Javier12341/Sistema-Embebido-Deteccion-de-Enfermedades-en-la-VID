param(
    [string]$Image,
    [string]$Model = "C:\VID_AI\results\training_multicamera_v1\laptop\efficientnetv2b0_224\fold_0\model.keras"
)

$ErrorActionPreference = "Stop"
$Root = "C:\VID_AI"
$Python = Join-Path $Root "python\.venv\Scripts\python.exe"
$Script = Join-Path $Root "ml\src\predict_keras_experiment.py"

if (-not $Image) {
    $Image = Read-Host "Ruta completa de la imagen que quieres probar"
}

if (-not (Test-Path -LiteralPath $Python -PathType Leaf)) {
    throw "No existe el entorno Python. Ejecuta C:\VID_AI\python\install.bat"
}
if (-not (Test-Path -LiteralPath $Model -PathType Leaf)) {
    throw "No existe el modelo experimental: $Model"
}
if (-not (Test-Path -LiteralPath $Image -PathType Leaf)) {
    throw "No existe la imagen: $Image"
}

& $Python $Script $Image --model $Model
if ($LASTEXITCODE -ne 0) {
    throw "La prueba termino con codigo $LASTEXITCODE"
}
