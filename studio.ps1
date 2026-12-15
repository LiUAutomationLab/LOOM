<#
.SYNOPSIS
  Start, stop and update LOOM on Windows. One file, one word for what you want:

    .\studio.ps1                     start it (same as: .\studio.ps1 start)
    .\studio.ps1 start -Background   start it with no window of its own (the log is output\studio-<port>.log)
    .\studio.ps1 stop                stop it
    .\studio.ps1 update              bring it up to the latest code: pull, rebuild the interface, restart
    .\studio.ps1 list                show every Studio running on this computer, and where each one is from
    .\studio.ps1 stable -Port 3040   run the Studio on that port from a checkout nobody edits (see README)

  If PowerShell refuses to run scripts, put this in front:  powershell -NoProfile -ExecutionPolicy Bypass -File
  macOS and Linux use ./studio.sh with the same words. The work is done in mtstudio\studio\studio_ctl.py, shared by both.

.DESCRIPTION
  start   Runs it in this window (Ctrl+C stops it). If a Studio of this checkout is already running it says where and opens that instead.
          -Port N       the port. Without it: 3031, or the next free one when another checkout has a Studio on 3031.
          -Background   no window of its own;   -Open / -NoOpen  open the page in the browser (default: open it when you are at a terminal)
          -Restart      stop the running Studio of this checkout first, so the newest code loads;   -Build  rebuild the interface first
          -HostAddress  the address to bind (default 127.0.0.1)
  stop    Stops the Studio on -Port (default 3031).
          stop, update and start -Restart refuse while an agent run or a Chat build is working there, and say which one.
          -Force  stop it all the same.
  update  A Studio never updates itself. This pulls (merging origin into a checkout with commits of its own), rebuilds ui/dist and restarts,
          for every Studio of this checkout or just -Port N. It never touches another checkout's Studio and never pushes; it stops, changing
          nothing, when a file the pull would change has uncommitted edits here, or undoes a merge that conflicts.
          -Check  only say what is out of date;   -DryRun  say what it would do;   -NoPull, -NoBuild, -NoRestart  skip that step
          -NoMerge  stop instead of merging origin in;   -Force  rebuild the interface even when it looks current, and restart even when an agent is working
  stable  -Port N: make the stable checkout (<this folder>-stable, following origin/main) and move that Studio into it. -Path DIR, -Ref REF.
#>
param(
    [Parameter(Position = 0)][ValidateSet('start', 'stop', 'update', 'list', 'stable', 'help')][string]$Command = 'start',
    [int]$Port = 0, [string]$HostAddress = '',
    [switch]$Background, [switch]$Open, [switch]$NoOpen, [switch]$Restart, [switch]$Build,
    [switch]$Check, [switch]$DryRun, [switch]$NoPull, [switch]$NoBuild, [switch]$NoRestart, [switch]$NoMerge, [switch]$Force,
    [string]$Path = '', [string]$Ref = ''
)
$ErrorActionPreference = 'Stop'
if ($Command -eq 'help') { Get-Help $PSCommandPath -Full; exit 0 }
# Push/Pop, not Set-Location: run as .\studio.ps1 from another folder, the caller's shell was left in the checkout afterwards.
Push-Location $PSScriptRoot
$code = 1
try {
    $python = if (Test-Path '.\.venv\Scripts\python.exe') { '.\.venv\Scripts\python.exe' }
              elseif (Get-Command python -ErrorAction SilentlyContinue) { Write-Warning 'No .venv here: using the system Python, which has no Open CASCADE (solids will fail). Run setup.ps1 first.'; 'python' }
              elseif (Get-Command py -ErrorAction SilentlyContinue) { 'py' }
              else { throw 'Python was not found. Run setup.ps1 first.' }

    # Each option goes to studio_ctl only for the command that has it, so a stray switch is ignored rather than refused.
    $a = @('-B', '-m', 'mtstudio.studio.studio_ctl', $Command)
    if ($Port) { $a += @('--port', "$Port") }
    switch ($Command) {
        'start' {
            if ($HostAddress) { $a += @('--host', $HostAddress) }
            if ($Background) { $a += '--background' }
            if ($Open) { $a += '--open' } elseif ($NoOpen) { $a += '--no-open' }
            if ($Restart) { $a += '--restart' }
            if ($Build) { $a += '--build' }
            if ($Force) { $a += '--force' }
        }
        'stop' { if ($Force) { $a += '--force' } }
        'update' {
            if ($Check) { $a += '--check' }
            if ($DryRun) { $a += '--dry-run' }
            if ($NoPull) { $a += '--no-pull' }
            if ($NoBuild) { $a += '--no-build' }
            if ($NoRestart) { $a += '--no-restart' }
            if ($NoMerge) { $a += '--no-merge' }
            if ($Force) { $a += '--force' }
        }
        'stable' {
            if ($Path) { $a += @('--path', $Path) }
            if ($Ref) { $a += @('--ref', $Ref) }
        }
        'list' { $a = @('-B', '-m', 'mtstudio.studio.studio_ctl', 'list') }
    }
    & $python @a
    $code = $LASTEXITCODE
} finally {
    Pop-Location
}
exit $code
