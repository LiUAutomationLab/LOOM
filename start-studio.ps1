param([int]$Port = 3031, [string]$HostAddress = '127.0.0.1')
$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
if (-not (Test-Path '.\ui\dist\index.html')) { throw 'Build the UI in .\ui first: npm ci; npm run build' }
$python = if (Test-Path '.\.venv\Scripts\python.exe') { '.\.venv\Scripts\python.exe' } else { 'python' }
& $python -B .\studio_server.py --host $HostAddress --port $Port
