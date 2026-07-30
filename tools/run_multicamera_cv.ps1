param(
    [Parameter(Mandatory = $true)]
    [ValidateSet("eye", "s3", "laptop")]
    [string]$Target,

    [Parameter(Mandatory = $true)]
    [string]$Candidate,

    [switch]$DryRun
)

$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
$Python = Join-Path $Root "python\.venv\Scripts\python.exe"
$Trainer = Join-Path $Root "ml\src\train_multicamera.py"
$Summary = Join-Path $Root "ml\src\summarize_cross_validation.py"

if (-not (Test-Path -LiteralPath $Python)) {
    throw "No existe el entorno Python esperado: $Python"
}

for ($Fold = 0; $Fold -lt 5; $Fold++) {
    $Arguments = @(
        $Trainer,
        "--target", $Target,
        "--candidate", $Candidate,
        "--fold", $Fold
    )
    if ($DryRun) {
        $Arguments += "--dry-run"
    }
    & $Python @Arguments
    if ($LASTEXITCODE -ne 0) {
        throw "Fallo $Target/$Candidate en fold $Fold"
    }
}

if (-not $DryRun) {
    & $Python $Summary --target $Target --candidate $Candidate
    if ($LASTEXITCODE -ne 0) {
        throw "No se pudo resumir la validacion cruzada."
    }
}
