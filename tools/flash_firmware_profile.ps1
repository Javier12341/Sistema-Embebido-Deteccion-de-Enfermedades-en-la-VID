param(
    [ValidateSet("optimized", "ansi")]
    [string]$Profile = "optimized",
    [string]$ReleaseName = "roi_v1_2",
    [string]$Port = $(if ($env:ESP_PORT) { $env:ESP_PORT } else { "COM9" }),
    [int]$Baud = 460800,
    [switch]$Force
)

$ErrorActionPreference = "Stop"
$ProjectRoot = Split-Path -Parent $PSScriptRoot
$ArtifactDir = Join-Path (
    Join-Path $ProjectRoot "firmware\experiments\$ReleaseName"
) $Profile
$Python = "C:\Espressif\tools\python\v6.0.2\venv\Scripts\python.exe"

$Required = @(
    "bootloader.bin",
    "partition-table.bin",
    "esp32_s3_eye_grape_ai.bin"
)
foreach ($Name in $Required) {
    $Path = Join-Path $ArtifactDir $Name
    if (-not (Test-Path -LiteralPath $Path)) {
        throw "Falta el artefacto $Path"
    }
}
if (-not (Test-Path -LiteralPath $Python)) {
    throw "No se encontro el Python de ESP-IDF 6.0.2: $Python"
}

if (-not $Force) {
    Write-Host ""
    Write-Host "Version: $ReleaseName"
    Write-Host "Perfil: $Profile"
    Write-Host "Puerto: $Port"
    Write-Host "Esta operacion reemplazara el firmware de la placa."
    $Confirmation = Read-Host "Escriba FLASH para continuar"
    if ($Confirmation -cne "FLASH") {
        Write-Host "Operacion cancelada."
        exit 0
    }
}

Push-Location $ArtifactDir
try {
    & $Python -m esptool `
        --chip esp32s3 `
        --port $Port `
        --baud $Baud `
        --before default-reset `
        --after hard-reset `
        write-flash `
        --flash-mode dio `
        --flash-freq 80m `
        --flash-size 8MB `
        0x0 bootloader.bin `
        0x8000 partition-table.bin `
        0x10000 esp32_s3_eye_grape_ai.bin
    if ($LASTEXITCODE -ne 0) {
        throw "El flasheo fallo con codigo $LASTEXITCODE"
    }
} finally {
    Pop-Location
}
