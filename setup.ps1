param([string]$Python = 'python')

$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot

if (-not (Get-Command $Python -ErrorAction SilentlyContinue)) {
    throw 'Python was not found. Install 64-bit Python 3.12, add it to PATH, and reopen PowerShell.'
}
if (-not (Get-Command npm.cmd -ErrorAction SilentlyContinue)) {
    throw 'npm was not found. Install Node.js 24 (including npm) and reopen PowerShell.'
}

if (-not (Test-Path '.\.venv\Scripts\python.exe')) {
    & $Python -m venv .venv
    if ($LASTEXITCODE -ne 0) { throw 'Creating the Python virtual environment failed.' }
}

$venvPython = Join-Path $PSScriptRoot '.venv\Scripts\python.exe'
& $venvPython -m ensurepip --upgrade
if ($LASTEXITCODE -ne 0) { throw 'Installing pip into the virtual environment failed.' }
& $venvPython -m pip install -r requirements.txt -r requirements-geometry.txt
if ($LASTEXITCODE -ne 0) { throw 'Installing Python dependencies failed. Check the error above and your network connection.' }

Push-Location (Join-Path $PSScriptRoot 'ui')
try {
    & npm.cmd ci
    if ($LASTEXITCODE -ne 0) { throw 'Installing frontend dependencies failed.' }
    & npm.cmd run build
    if ($LASTEXITCODE -ne 0) { throw 'Building the frontend failed.' }
} finally {
    Pop-Location
}

Write-Host 'MT Studio is ready. Start with: powershell -ExecutionPolicy Bypass -File .\start-studio.ps1'
Write-Host 'Then open http://127.0.0.1:3031/ . No AI account or API key is needed for modelling.'
