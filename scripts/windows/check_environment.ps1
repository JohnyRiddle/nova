param(
    [string]$HealthUrl = "http://127.0.0.1:8000/health"
)

$ErrorActionPreference = "Continue"
$RepoRoot = (Resolve-Path (Join-Path $PSScriptRoot "..\..")).Path
$DesktopShellPath = Join-Path $RepoRoot "apps\desktop_shell"
$PackageJsonPath = Join-Path $DesktopShellPath "package.json"
$errors = 0
$warnings = 0

function Write-Check {
    param(
        [string]$Name,
        [bool]$Ok,
        [string]$Detail = "",
        [bool]$Required = $true
    )

    if ($Ok) {
        Write-Host "[OK]   $Name $Detail" -ForegroundColor Green
        return
    }

    if ($Required) {
        $script:errors++
        Write-Host "[FAIL] $Name $Detail" -ForegroundColor Red
    }
    else {
        $script:warnings++
        Write-Host "[WARN] $Name $Detail" -ForegroundColor Yellow
    }
}

function Test-Command {
    param([string]$Name)
    return $null -ne (Get-Command $Name -ErrorAction SilentlyContinue)
}

function Use-UserCargoBinIfPresent {
    $cargoBin = Join-Path $env:USERPROFILE ".cargo\bin"
    if ((-not (Test-Command "cargo")) -and (Test-Path -LiteralPath (Join-Path $cargoBin "cargo.exe"))) {
        $env:Path = "$cargoBin;$env:Path"
        Write-Host "[INFO] Added user Cargo bin to this process PATH: $cargoBin"
    }
}

function Get-CommandVersion {
    param(
        [string]$Command,
        [string[]]$Arguments = @("--version")
    )

    try {
        $output = & $Command @Arguments 2>&1 | Select-Object -First 1
        return "$output"
    }
    catch {
        return $_.Exception.Message
    }
}

Write-Host "Checking NOVA development environment in $RepoRoot"
Use-UserCargoBinIfPresent

$pythonOk = Test-Command "python"
Write-Check "Python" $pythonOk "$(if ($pythonOk) { Get-CommandVersion "python" @("--version") })"

$pipOk = $false
if ($pythonOk) {
    try {
        $pipVersion = python -m pip --version 2>&1
        $pipOk = $LASTEXITCODE -eq 0
    }
    catch {
        $pipVersion = $_.Exception.Message
    }
}
Write-Check "pip" $pipOk "$(if ($pipVersion) { $pipVersion })"

$nodeOk = Test-Command "node"
Write-Check "Node.js" $nodeOk "$(if ($nodeOk) { Get-CommandVersion "node" @("--version") })"

$npmOk = Test-Command "npm"
Write-Check "npm" $npmOk "$(if ($npmOk) { Get-CommandVersion "npm" @("--version") })"

$cargoOk = Test-Command "cargo"
Write-Check "Rust cargo" $cargoOk "$(if ($cargoOk) { Get-CommandVersion "cargo" @("--version") })"

Write-Check "Desktop shell directory" (Test-Path -LiteralPath $DesktopShellPath) $DesktopShellPath
Write-Check "Desktop shell package.json" (Test-Path -LiteralPath $PackageJsonPath) $PackageJsonPath

try {
    $response = Invoke-WebRequest -Uri $HealthUrl -UseBasicParsing -TimeoutSec 2
    Write-Check "Local runtime health" ($response.StatusCode -ge 200 -and $response.StatusCode -lt 300) "$HealthUrl returned $($response.StatusCode)" $false
}
catch {
    Write-Check "Local runtime health" $false "$HealthUrl is not reachable. Start backend with scripts/windows/start_backend.ps1." $false
}

$sttProvider = ""
if ($env:NOVA_VOICE_RUNTIME_STT_PROVIDER) {
    $sttProvider = $env:NOVA_VOICE_RUNTIME_STT_PROVIDER.Trim().ToLowerInvariant()
}
if ($sttProvider -in @("whisper_cpp", "whisper-cpp")) {
    $binary = $env:NOVA_STT_WHISPER_CPP_BINARY_PATH
    $model = $env:NOVA_STT_WHISPER_CPP_MODEL_PATH
    Write-Check "whisper.cpp binary env" ([bool]$binary) "NOVA_STT_WHISPER_CPP_BINARY_PATH"
    if ($binary) {
        Write-Check "whisper.cpp binary file" (Test-Path -LiteralPath $binary) $binary
    }
    Write-Check "whisper.cpp model env" ([bool]$model) "NOVA_STT_WHISPER_CPP_MODEL_PATH"
    if ($model) {
        Write-Check "whisper.cpp model file" (Test-Path -LiteralPath $model) $model
    }
}
else {
    Write-Host "[INFO] whisper.cpp STT checks skipped; NOVA_VOICE_RUNTIME_STT_PROVIDER is not whisper_cpp."
}

Write-Host ""
Write-Host "Environment check finished with $errors error(s) and $warnings warning(s)."

if ($errors -gt 0) {
    exit 1
}

exit 0
