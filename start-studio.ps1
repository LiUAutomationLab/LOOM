param([int]$Port = 3031, [string]$HostAddress = '127.0.0.1')
$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
if (-not (Test-Path '.\ui\dist\index.html')) { throw 'Build the UI in .\ui first: npm ci; npm run build' }
$python = if (Test-Path '.\.venv\Scripts\python.exe') { '.\.venv\Scripts\python.exe' } else { 'python' }
try {
    # Starts an installed local runtime but never downloads software/models at launch.
    & (Join-Path $PSScriptRoot 'setup-ollama.ps1') -ProjectRoot $PSScriptRoot -StartOnly
} catch {
    Write-Warning ("Local AI is not ready: {0} Run setup-ollama.ps1 to repair it. The modelling application will still start." -f $_.Exception.Message)
}
& $python -B .\studio_server.py --host $HostAddress --port $Port
