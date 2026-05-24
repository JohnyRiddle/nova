param(
    [int]$Retries = 5,
    [int]$TimeoutSeconds = 1000
)

$ErrorActionPreference = "Stop"

function Invoke-PipInstall {
    param(
        [string[]]$Arguments,
        [int]$Attempts
    )

    for ($attempt = 1; $attempt -le $Attempts; $attempt++) {
        Write-Host "pip attempt $attempt/$Attempts: $($Arguments -join ' ')"
        try {
            python -m pip @Arguments
            return
        }
        catch {
            if ($attempt -eq $Attempts) {
                throw
            }
            Write-Warning "pip failed. Retrying in 5 seconds..."
            Start-Sleep -Seconds 5
        }
    }
}

Write-Host "Upgrading pip..."
Invoke-PipInstall -Arguments @("install", "--upgrade", "pip") -Attempts 3

Write-Host "Installing NOVA core/dev dependencies..."
Invoke-PipInstall -Arguments @(
    "install",
    "--timeout", "$TimeoutSeconds",
    "--retries", "10",
    "-e", ".[dev]"
) -Attempts $Retries

Write-Host "Verifying PySide6 import..."
python -c "import PySide6; print('PySide6 OK:', PySide6.__version__)"

Write-Host "Running tests..."
python -m pytest

Write-Host "NOVA dev environment is ready."
