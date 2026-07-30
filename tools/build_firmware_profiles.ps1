param(
    [ValidateSet("optimized", "ansi")]
    [string]$Profile = "optimized",
    [string]$ReleaseName = "roi_v1_2",
    [string]$ModelPath = ""
)

$ErrorActionPreference = "Stop"
$ProjectRoot = Split-Path -Parent $PSScriptRoot
$SourceDir = Join-Path $ProjectRoot "firmware\source"
$IdfExport = "C:\Espressif\tools\Microsoft.v6.0.2.PowerShell_profile.ps1"

if (-not (Test-Path -LiteralPath $IdfExport)) {
    throw "No se encontro ESP-IDF v6.0.2 en $IdfExport"
}

. $IdfExport

# The EIM profile can retain stale PATH entries after tool upgrades. Keep this
# correction local to the build process instead of changing the global setup.
$env:PATH = (
    "C:\Espressif\tools\xtensa-esp-elf\esp-15.2.0_20251204\xtensa-esp-elf\bin;" +
    "C:\Espressif\tools\ninja\1.12.1;" +
    "C:\Espressif\tools\ccache\4.12.1\ccache-4.12.1-windows-x86_64;" +
    "C:\Program Files\Git\usr\bin;" +
    $env:PATH
)
$env:CC = "C:\Espressif\tools\xtensa-esp-elf\esp-15.2.0_20251204\xtensa-esp-elf\bin\xtensa-esp32s3-elf-gcc.exe"
$env:CXX = "C:\Espressif\tools\xtensa-esp-elf\esp-15.2.0_20251204\xtensa-esp-elf\bin\xtensa-esp32s3-elf-g++.exe"
$env:ASM = $env:CC
$env:GIT_CONFIG_COUNT = "1"
$env:GIT_CONFIG_KEY_0 = "safe.directory"
$env:GIT_CONFIG_VALUE_0 = "C:/esp/v6.0.2/esp-idf"
$env:IDF_CCACHE_ENABLE = "0"

if ($Profile -eq "ansi") {
    $Sdkconfig = Join-Path $SourceDir "sdkconfig.ansi"
    $BuildDir = "build_ansi"
} else {
    $Sdkconfig = Join-Path $SourceDir "sdkconfig"
    $BuildDir = "build"
}

Push-Location $SourceDir
try {
    $CMake = "C:\Espressif\tools\cmake\4.0.3\bin\cmake.exe"
    $Ninja = "C:\Espressif\tools\ninja\1.12.1\ninja.exe"
    $Python = "C:\Espressif\tools\python\v6.0.2\venv\Scripts\python.exe"
    & $CMake `
        -G Ninja `
        -S $SourceDir `
        -B $BuildDir `
        "-DPYTHON_DEPS_CHECKED=1" `
        "-DPYTHON=$Python" `
        "-DESP_PLATFORM=1" `
        "-DSDKCONFIG=$Sdkconfig" `
        "-DCMAKE_MAKE_PROGRAM=$Ninja" `
        "-DCCACHE_ENABLE=0"
    if ($LASTEXITCODE -ne 0) {
        throw "CMake fallo con codigo $LASTEXITCODE"
    }
    & $Ninja -C $BuildDir
    if ($LASTEXITCODE -ne 0) {
        throw "Ninja fallo con codigo $LASTEXITCODE"
    }

    $ResolvedBuild = Join-Path $SourceDir $BuildDir
    $ArtifactDir = Join-Path (
        Join-Path $ProjectRoot "firmware\experiments\$ReleaseName"
    ) $Profile
    New-Item -ItemType Directory -Path $ArtifactDir -Force | Out-Null

    $Artifacts = @(
        @{ Source = "esp32_s3_eye_grape_ai.bin"; Target = "esp32_s3_eye_grape_ai.bin" },
        @{ Source = "esp32_s3_eye_grape_ai.elf"; Target = "esp32_s3_eye_grape_ai.elf" },
        @{ Source = "flash_args"; Target = "flash_args" },
        @{ Source = "flasher_args.json"; Target = "flasher_args.json" },
        @{ Source = "bootloader\bootloader.bin"; Target = "bootloader.bin" },
        @{ Source = "partition_table\partition-table.bin"; Target = "partition-table.bin" }
    )
    foreach ($Artifact in $Artifacts) {
        Copy-Item -LiteralPath (
            Join-Path $ResolvedBuild $Artifact.Source
        ) -Destination (
            Join-Path $ArtifactDir $Artifact.Target
        ) -Force
    }
    Copy-Item -LiteralPath $Sdkconfig -Destination $ArtifactDir -Force
    Copy-Item -LiteralPath (
        Join-Path $SourceDir "dependencies.lock"
    ) -Destination $ArtifactDir -Force

    $HashRows = Get-ChildItem -LiteralPath $ArtifactDir -File |
        Where-Object Name -NotIn @("sha256.csv", "build_info.json") |
        Get-FileHash -Algorithm SHA256 |
        ForEach-Object {
            [pscustomobject]@{
                File = Split-Path -Leaf $_.Path
                SHA256 = $_.Hash
            }
        }
    $HashRows | Export-Csv -LiteralPath (
        Join-Path $ArtifactDir "sha256.csv"
    ) -NoTypeInformation -Encoding utf8

    $Application = Get-Item -LiteralPath (
        Join-Path $ResolvedBuild "esp32_s3_eye_grape_ai.bin"
    )
    if ([string]::IsNullOrWhiteSpace($ModelPath)) {
        $ModelPath = Join-Path (
            Join-Path $ProjectRoot "models"
        ) "grape_leaf_mobilenetv2_int8.tflite"
    }
    $ModelHash = if (Test-Path -LiteralPath $ModelPath) {
        (Get-FileHash -Algorithm SHA256 -LiteralPath $ModelPath).Hash
    } else {
        "model file not present; see embedded model data"
    }
    $BuildInfo = [ordered]@{
        profile = $Profile
        project_version = if ($ReleaseName -eq "roi_v1_2_1") { "1.2.1" } else { "1.2.0" }
        built_at = (Get-Date).ToString("o")
        esp_idf = "6.0.2"
        esp_nn = "1.2.3"
        model_sha256 = $ModelHash
        application_size_bytes = $Application.Length
        application_partition_bytes = 6291456
        free_partition_bytes = 6291456 - $Application.Length
        xclk_hz = 20000000
        camera_format = "RGB565"
        camera_frame = "240x240"
        default_roi = @{
            enabled = $true
            x = 32
            y = 40
            width = 176
            height = 176
        }
    }
    $BuildInfo | ConvertTo-Json -Depth 4 | Set-Content -LiteralPath (
        Join-Path $ArtifactDir "build_info.json"
    ) -Encoding utf8
    Write-Host "Artefactos guardados en $ArtifactDir"
} finally {
    Pop-Location
}
