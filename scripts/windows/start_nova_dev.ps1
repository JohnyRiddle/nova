param()

$ErrorActionPreference = "Stop"
$BackendScript = Join-Path $PSScriptRoot "start_backend.ps1"
$DesktopScript = Join-Path $PSScriptRoot "start_desktop_dev.ps1"

if (-not (Test-Path -LiteralPath $BackendScript)) {
    throw "Backend launcher was not found: $BackendScript"
}

if (-not (Test-Path -LiteralPath $DesktopScript)) {
    throw "Desktop launcher was not found: $DesktopScript"
}

Write-Host "Opening NOVA backend in a separate PowerShell window..."
Start-Process powershell.exe -ArgumentList @(
    "-NoExit",
    "-ExecutionPolicy", "Bypass",
    "-File", "`"$BackendScript`""
)

Write-Host "Opening NOVA desktop shell dev server in a separate PowerShell window..."
Start-Process powershell.exe -ArgumentList @(
    "-NoExit",
    "-ExecutionPolicy", "Bypass",
    "-File", "`"$DesktopScript`""
)

Write-Host "NOVA dev launch requested. Keep both PowerShell windows open while developing."
