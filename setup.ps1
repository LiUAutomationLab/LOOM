$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
if (-not (Test-Path '.\.venv\Scripts\python.exe')) { python -m venv .venv }
Write-Host 'MT-only Python environment ready. No Python packages or AI models are required.'
