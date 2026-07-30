param(
    [string]$Port = "COM13",
    [int]$Baud = 460800,
    [string]$BinDir,
    [switch]$Force
)

$ErrorActionPreference = "Stop"
$ProjectRoot = Split-Path -Parent $PSScriptRoot
if ([string]::IsNullOrWhiteSpace($BinDir)) {
    $BinDir = Join-Path $ProjectRoot "firmware_bin"
}
$Python = "C:\Espressif\tools\python\v6.0.2\venv\Scripts\python.exe"
$Required = @(
    "bootloader.bin",
    "partition-table.bin",
    "vid_iphone_ai.bin"
)

foreach ($Name in $Required) {
    if (-not (Test-Path -LiteralPath (Join-Path $BinDir $Name))) {
        throw "Falta $Name. Ejecute tools\build.ps1 primero."
    }
}

if (-not $Force) {
    Write-Host ""
    Write-Host "Placa esperada: ESP32-S3 generico, 16 MB flash, 8 MB PSRAM"
    Write-Host "Puerto: $Port"
    Write-Host "No use este firmware en una ESP32-S3-EYE."
    $Confirmation = Read-Host "Escriba FLASH para continuar"
    if ($Confirmation -cne "FLASH") {
        Write-Host "Operacion cancelada."
        exit 0
    }
}

Push-Location $BinDir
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
        --flash-size 16MB `
        0x0 bootloader.bin `
        0x8000 partition-table.bin `
        0x10000 vid_iphone_ai.bin
    if ($LASTEXITCODE -ne 0) {
        throw "El flasheo fallo con codigo $LASTEXITCODE"
    }
} finally {
    Pop-Location
}
