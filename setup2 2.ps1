# Compatibility entry point for the local setup copy. Keep setup logic in setup.ps1.
param(
    [string]$Python = '',
    [string]$OllamaModel = '',
    [switch]$SkipLocalAI,
    [switch]$UseLocalAI
)
$ErrorActionPreference = 'Stop'
& (Join-Path $PSScriptRoot 'setup.ps1') @PSBoundParameters
