param(
    [ValidateSet("both", "eye", "s3")]
    [string]$Target = "both"
)

$ErrorActionPreference = "Stop"
$ProjectRoot = Split-Path -Parent $PSScriptRoot
$Candidate = Join-Path $ProjectRoot (
    "results\training_multicamera_v1\s3\mnv2_160_a075\" +
    "fold_0\model_int8.tflite"
)
$ExpectedHash = "4D03F8FA4FB5E382AB162DD294AC7D60986EB5AD6021CDAC3C1F05B7560DEBC3"
$ModelId = "multicamera5_mnv2_160_a075_fold0_exp"
$ReleaseName = "multicamera5_fold0_exp"
$Python = "C:\Espressif\tools\python\v6.0.2\venv\Scripts\python.exe"
$EmbedTool = Join-Path $PSScriptRoot "embed_tflite_model.py"

if (-not (Test-Path -LiteralPath $Candidate)) {
    throw "No se encontro el modelo candidato: $Candidate"
}
$ActualHash = (Get-FileHash -LiteralPath $Candidate -Algorithm SHA256).Hash
if ($ActualHash -ne $ExpectedHash) {
    throw "El hash del candidato no coincide. Esperado=$ExpectedHash Actual=$ActualHash"
}

function Write-ExperimentalProfile {
    param([string]$Path)

    @"
#pragma once

#include <array>
#include <cstddef>
#include <cstdint>

inline constexpr char GRAPE_MODEL_ID[] = "$ModelId";
inline constexpr char GRAPE_MODEL_SHA256[] = "$ExpectedHash";
inline constexpr uint32_t GRAPE_MODEL_INPUT_WIDTH = 160;
inline constexpr uint32_t GRAPE_MODEL_INPUT_HEIGHT = 160;
inline constexpr uint32_t GRAPE_MODEL_INPUT_CHANNELS = 3;
inline constexpr size_t GRAPE_CLASS_COUNT = 5;
inline constexpr size_t GRAPE_TENSOR_ARENA_BYTES = 2560 * 1024;
inline constexpr std::array<const char *, GRAPE_CLASS_COUNT> GRAPE_MODEL_LABELS = {
    "bacteriana",
    "mildiu",
    "oidio",
    "saludables",
    "no_hoja",
};
"@ | Set-Content -LiteralPath $Path -Encoding ascii
}

function Write-PackageMetadata {
    param(
        [string]$ArtifactDir,
        [string]$Board,
        [int64]$PartitionBytes
    )

    Copy-Item -LiteralPath $Candidate -Destination (
        Join-Path $ArtifactDir "model_int8.tflite"
    ) -Force
    $Application = Get-ChildItem -LiteralPath $ArtifactDir -Filter "*.bin" |
        Where-Object Name -NotIn @("bootloader.bin", "partition-table.bin") |
        Sort-Object Length -Descending |
        Select-Object -First 1
    $Metadata = [ordered]@{
        warning = "EXPERIMENTAL: candidato fold_0 rechazado para publicacion; usar solo para integracion fisica"
        board = $Board
        model_id = $ModelId
        model_sha256 = $ExpectedHash
        model_bytes = (Get-Item -LiteralPath $Candidate).Length
        input_shape = @(1, 160, 160, 3)
        input_dtype = "int8"
        labels = @("bacteriana", "mildiu", "oidio", "saludables", "no_hoja")
        tensor_arena_reserved_bytes = 2560 * 1024
        source_fold = 0
        application_bytes = $Application.Length
        application_partition_bytes = $PartitionBytes
        free_partition_bytes = $PartitionBytes - $Application.Length
        built_at = (Get-Date).ToString("o")
    }
    $Metadata | ConvertTo-Json -Depth 4 | Set-Content -LiteralPath (
        Join-Path $ArtifactDir "experimental_model.json"
    ) -Encoding utf8
    @"
# AVISO: firmware experimental

Este paquete usa el fold 0 de MobileNetV2 alpha 0.75 como prueba de
integracion de cinco clases. No reemplaza al firmware legacy ni constituye
el modelo academico final. Conserve los binarios de recuperacion existentes.
"@ | Set-Content -LiteralPath (
        Join-Path $ArtifactDir "EXPERIMENTAL_NOTICE.md"
    ) -Encoding utf8

    Get-ChildItem -LiteralPath $ArtifactDir -File |
        Where-Object Name -ne "sha256.csv" |
        Get-FileHash -Algorithm SHA256 |
        Select-Object @{Name="File";Expression={Split-Path -Leaf $_.Path}},Hash |
        Export-Csv -LiteralPath (
            Join-Path $ArtifactDir "sha256.csv"
        ) -NoTypeInformation -Encoding utf8
}

function Invoke-TemporaryModelBuild {
    param(
        [string]$MainDir,
        [scriptblock]$BuildAction
    )

    $ModelSource = Join-Path $MainDir "model\grape_leaf_model_data.cc"
    $Profile = Join-Path $MainDir "model_profile.h"
    $BackupDir = Join-Path $env:TEMP ("vid_ai_profile_" + [guid]::NewGuid())
    New-Item -ItemType Directory -Path $BackupDir -Force | Out-Null
    Copy-Item -LiteralPath $ModelSource -Destination (
        Join-Path $BackupDir "grape_leaf_model_data.cc"
    )
    Copy-Item -LiteralPath $Profile -Destination (
        Join-Path $BackupDir "model_profile.h"
    )

    try {
        & $Python $EmbedTool $Candidate $ModelSource
        if ($LASTEXITCODE -ne 0) {
            throw "No se pudo generar el arreglo C++ del modelo"
        }
        Write-ExperimentalProfile -Path $Profile
        & $BuildAction
    } finally {
        Copy-Item -LiteralPath (
            Join-Path $BackupDir "grape_leaf_model_data.cc"
        ) -Destination $ModelSource -Force
        Copy-Item -LiteralPath (
            Join-Path $BackupDir "model_profile.h"
        ) -Destination $Profile -Force
        Remove-Item -LiteralPath $BackupDir -Recurse -Force
    }
}

if ($Target -in @("both", "eye")) {
    $EyeMain = Join-Path $ProjectRoot "firmware\source\main"
    Invoke-TemporaryModelBuild -MainDir $EyeMain -BuildAction {
        & (Join-Path $PSScriptRoot "build_firmware_profiles.ps1") `
            -Profile optimized `
            -ReleaseName $ReleaseName `
            -ModelPath $Candidate
        if ($LASTEXITCODE -ne 0) {
            throw "Fallo la compilacion para ESP32-S3-EYE"
        }
    }
    $EyeArtifacts = Join-Path $ProjectRoot (
        "firmware\experiments\$ReleaseName\optimized"
    )
    Write-PackageMetadata `
        -ArtifactDir $EyeArtifacts `
        -Board "ESP32-S3-EYE 8MB flash / 8MB PSRAM" `
        -PartitionBytes 6291456
}

if ($Target -in @("both", "s3")) {
    $S3Root = Join-Path $ProjectRoot "alternatives\ESP32_iPhone_AI"
    $S3Main = Join-Path $S3Root "main"
    $S3Artifacts = Join-Path $S3Root "firmware_experiments\$ReleaseName"
    Invoke-TemporaryModelBuild -MainDir $S3Main -BuildAction {
        & (Join-Path $S3Root "tools\build.ps1") -OutputDir $S3Artifacts
        if ($LASTEXITCODE -ne 0) {
            throw "Fallo la compilacion para ESP32-S3 N16R8"
        }
    }
    Write-PackageMetadata `
        -ArtifactDir $S3Artifacts `
        -Board "ESP32-S3 N16R8 16MB flash / 8MB PSRAM" `
        -PartitionBytes 8388608
}

Write-Host ""
Write-Host "Perfiles experimentales construidos sin reemplazar los binarios legacy."
