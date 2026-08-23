param()

$ErrorActionPreference = "Stop"
$RepoRoot = (Resolve-Path (Join-Path $PSScriptRoot "..\..")).Path

function Test-Command {
    param([string]$Name)
    return $null -ne (Get-Command $Name -ErrorAction SilentlyContinue)
}

Set-Location $RepoRoot

$venvCandidates = @(
    (Join-Path $RepoRoot ".venv\Scripts\Activate.ps1"),
    (Join-Path $RepoRoot "venv\Scripts\Activate.ps1")
)

foreach ($activateScript in $venvCandidates) {
    if (Test-Path -LiteralPath $activateScript) {
        Write-Host "Activating virtual environment: $activateScript"
        . $activateScript
        break
    }
}

if (-not (Test-Command "python")) {
    throw "Python was not found on PATH. Install Python 3.11+ or activate an environment that provides it."
}

if (-not $env:NOVA_HOME) {
    $env:NOVA_HOME = Join-Path $RepoRoot ".nova"
    Write-Host "NOVA_HOME set to $env:NOVA_HOME"
}
else {
    Write-Host "NOVA_HOME already set to $env:NOVA_HOME"
}

Write-Host "Starting NOVA local backend..."
python -m apps.local_server.main
