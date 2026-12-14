<#
.SYNOPSIS
  Remove the legacy Windows DNS rule for MT Studio's named addresses.

.EXAMPLE
  powershell -ExecutionPolicy Bypass -File tools\studio-dns.ps1 -Action Remove
#>
param([ValidateSet('Remove')][string]$Action = '')
$ErrorActionPreference = 'Stop'
$comment = 'MT Studio names (*.localhost)'

function Test-Admin {
    ([Security.Principal.WindowsPrincipal][Security.Principal.WindowsIdentity]::GetCurrent()).IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)
}

if ($Action -ne 'Remove') {
    Write-Host 'Named Studio addresses are no longer used. To remove an existing Windows DNS rule, run this script as administrator with -Action Remove.'
    exit 0
}
if (-not (Test-Admin)) {
    Write-Host 'Removing the old DNS rule must run as administrator. Re-run this command in an elevated PowerShell.'
    exit 1
}

$rules = @(Get-DnsClientNrptRule -ErrorAction SilentlyContinue | Where-Object { $_.Comment -eq $comment })
if ($rules.Count) {
    $rules | Remove-DnsClientNrptRule -Force
    Clear-DnsClientCache
    Write-Host 'Removed the legacy MT Studio DNS rule.'
} else {
    Write-Host 'There is no legacy MT Studio DNS rule.'
}
