param(
    [ValidateSet("eye", "s3")]
    [string]$Target,
    [string]$Port,
    [int]$Baud = 460800,
    [switch]$Force
)

$ErrorActionPreference = "Stop"
$ProjectRoot = Split-Path -Parent $PSScriptRoot
$ReleaseName = "multicamera5_fold0_exp"

if ([string]::IsNullOrWhiteSpace($Port)) {
    $Port = if ($Target -eq "eye") { "COM12" } else { "COM13" }
}

if (-not $Force) {
    Write-Host ""
    Write-Host "Perfil: $ReleaseName"
    Write-Host "Destino: $Target"
    Write-Host "Puerto: $Port"
    Write-Host "Este firmware es experimental y reemplazara temporalmente el firmware de la placa."
    $Expected = if ($Target -eq "eye") { "EYE" } else { "S3" }
    $Board = Read-Host "Escriba $Expected para confirmar la placa"
    if ($Board -cne $Expected) {
        Write-Host "Operacion cancelada."
        exit 0
    }
    $Confirmation = Read-Host "Escriba FLASH para continuar"
    if ($Confirmation -cne "FLASH") {
        Write-Host "Operacion cancelada."
        exit 0
    }
}

if ($Target -eq "eye") {
    & (Join-Path $PSScriptRoot "flash_firmware_profile.ps1") `
        -Profile optimized `
        -ReleaseName $ReleaseName `
        -Port $Port `
        -Baud $Baud `
        -Force
} else {
    $S3Root = Join-Path $ProjectRoot "alternatives\ESP32_iPhone_AI"
    $BinDir = Join-Path $S3Root "firmware_experiments\$ReleaseName"
    & (Join-Path $S3Root "tools\flash_com13.ps1") `
        -Port $Port `
        -Baud $Baud `
        -BinDir $BinDir `
        -Force
}

if ($LASTEXITCODE -ne 0) {
    throw "El flasheo experimental fallo con codigo $LASTEXITCODE"
}
