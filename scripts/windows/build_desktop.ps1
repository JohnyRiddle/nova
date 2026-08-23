param()

$ErrorActionPreference = "Stop"
$RepoRoot = (Resolve-Path (Join-Path $PSScriptRoot "..\..")).Path
$DesktopShellPath = Join-Path $RepoRoot "apps\desktop_shell"
$BundlePath = Join-Path $DesktopShellPath "src-tauri\target\release\bundle"
$ReleaseExe = Join-Path $DesktopShellPath "src-tauri\target\release\NOVA.exe"

function Test-Command {
    param([string]$Name)
    return $null -ne (Get-Command $Name -ErrorAction SilentlyContinue)
}

function Use-UserCargoBinIfPresent {
    $cargoBin = Join-Path $env:USERPROFILE ".cargo\bin"
    if ((-not (Test-Command "cargo")) -and (Test-Path -LiteralPath (Join-Path $cargoBin "cargo.exe"))) {
        $env:Path = "$cargoBin;$env:Path"
        Write-Host "Added user Cargo bin to this process PATH: $cargoBin"
    }
}

if (-not (Test-Path -LiteralPath $DesktopShellPath)) {
    throw "Desktop shell directory was not found: $DesktopShellPath"
}

if (-not (Test-Path -LiteralPath (Join-Path $DesktopShellPath "package.json"))) {
    throw "Desktop shell package.json was not found: $DesktopShellPath"
}

if (-not (Test-Command "node")) {
    throw "Node.js was not found on PATH. Install Node.js or use a shell where node is available."
}

if (-not (Test-Command "npm")) {
    throw "npm was not found on PATH. Install npm or use a shell where npm is available."
}

Use-UserCargoBinIfPresent

if (-not (Test-Command "cargo")) {
    throw "Rust cargo was not found on PATH. Install Rust/Cargo before building the Tauri desktop app."
}

Set-Location $DesktopShellPath

if (-not (Test-Path -LiteralPath (Join-Path $DesktopShellPath "node_modules"))) {
    Write-Host "node_modules not found. Running npm install..."
    npm install
}
else {
    Write-Host "node_modules already exists. Skipping npm install."
}

Write-Host "Building NOVA frontend..."
npm run build

Write-Host "Building NOVA Windows desktop bundle..."
npm run tauri build

Write-Host ""
Write-Host "NOVA desktop build finished."
if (Test-Path -LiteralPath $ReleaseExe) {
    Write-Host "Executable:"
    Write-Host "  $ReleaseExe"
}
if (Test-Path -LiteralPath $BundlePath) {
    Write-Host "Bundle output:"
    Write-Host "  $BundlePath"
    Get-ChildItem -LiteralPath $BundlePath -Recurse -File |
        Where-Object { $_.Extension -in @(".exe", ".msi") } |
        ForEach-Object { Write-Host "  $($_.FullName)" }
}
