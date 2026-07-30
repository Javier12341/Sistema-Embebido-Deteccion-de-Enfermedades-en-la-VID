param(
    [switch]$Clean,
    [string]$OutputDir
)

$ErrorActionPreference = "Stop"
$ProjectRoot = Split-Path -Parent $PSScriptRoot
$BuildDir = Join-Path $ProjectRoot "build"
if ([string]::IsNullOrWhiteSpace($OutputDir)) {
    $OutputDir = Join-Path $ProjectRoot "firmware_bin"
}
$IdfProfile = "C:\Espressif\tools\Microsoft.v6.0.2.PowerShell_profile.ps1"
$CMake = "C:\Espressif\tools\cmake\4.0.3\bin\cmake.exe"
$Ninja = "C:\Espressif\tools\ninja\1.12.1\ninja.exe"
$Python = "C:\Espressif\tools\python\v6.0.2\venv\Scripts\python.exe"

if (-not (Test-Path -LiteralPath $IdfProfile)) {
    throw "No se encontro ESP-IDF 6.0.2 en $IdfProfile"
}

. $IdfProfile
$env:PATH = (
    "C:\Espressif\tools\xtensa-esp-elf\esp-15.2.0_20251204\xtensa-esp-elf\bin;" +
    "C:\Espressif\tools\ninja\1.12.1;" +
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
$env:IDF_COMPONENT_MANAGER = "0"

if ($Clean -and (Test-Path -LiteralPath $BuildDir)) {
    Remove-Item -LiteralPath $BuildDir -Recurse -Force
}

& $CMake `
    -G Ninja `
    -S $ProjectRoot `
    -B $BuildDir `
    "-DPYTHON_DEPS_CHECKED=1" `
    "-DPYTHON=$Python" `
    "-DESP_PLATFORM=1" `
    "-DIDF_COMPONENT_MANAGER=0" `
    "-DSDKCONFIG=$(Join-Path $ProjectRoot 'sdkconfig')" `
    "-DCMAKE_MAKE_PROGRAM=$Ninja" `
    "-DCCACHE_ENABLE=0"
if ($LASTEXITCODE -ne 0) {
    throw "CMake fallo con codigo $LASTEXITCODE"
}

& $Ninja -C $BuildDir
if ($LASTEXITCODE -ne 0) {
    throw "Ninja fallo con codigo $LASTEXITCODE"
}

New-Item -ItemType Directory -Path $OutputDir -Force | Out-Null
$Artifacts = @(
    "vid_iphone_ai.bin",
    "vid_iphone_ai.elf",
    "bootloader\bootloader.bin",
    "partition_table\partition-table.bin",
    "flash_args",
    "flasher_args.json"
)
foreach ($RelativePath in $Artifacts) {
    $Source = Join-Path $BuildDir $RelativePath
    if (Test-Path -LiteralPath $Source) {
        Copy-Item -LiteralPath $Source -Destination (
            Join-Path $OutputDir (Split-Path -Leaf $RelativePath)
        ) -Force
    }
}

Get-ChildItem -LiteralPath $OutputDir -File |
    Where-Object { $_.Name -ne "sha256.csv" } |
    Get-FileHash -Algorithm SHA256 |
    Select-Object @{Name="File";Expression={Split-Path -Leaf $_.Path}},Hash |
    Export-Csv -LiteralPath (Join-Path $OutputDir "sha256.csv") -NoTypeInformation

Write-Host "Firmware listo en $OutputDir"
