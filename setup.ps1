# One-command setup for LOOM.
#   powershell -ExecutionPolicy Bypass -File .\setup.ps1             Studio and its app features (Motion, mesh tools, PDF drawings, the helper's voice)
#   powershell -ExecutionPolicy Bypass -File .\setup.ps1 -Extras     also the opt-in extras: Claude as the chat model, pytest for developers
#   powershell -ExecutionPolicy Bypass -File .\setup.ps1 -SkipModels Studio only: no app features, voice files or Ollama models
# Finds or installs Python 3.12 and Node.js 24 in user folders (no admin rights and
# no permanent PATH change), then creates .venv, installs packages and builds the UI.
param([string]$Python = '', [switch]$SkipModels, [switch]$Extras)

$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'
Set-Location $PSScriptRoot

# The UI build fails on network drives because Vite mishandles their UNC paths, so
# stop before anything is installed.
$root = [IO.Path]::GetPathRoot($PSScriptRoot)
if ($root.StartsWith('\\') -or ([IO.DriveInfo]::new($root).DriveType -eq [IO.DriveType]::Network)) {
    throw "This folder is on a network drive ($PSScriptRoot), where the UI build fails. Clone or move the repo to a local drive such as C:\Users\$env:USERNAME\LOOM and run this script there."
}

$PythonVersion = '3.12'
$NodeMajor = '24'
$NodeRoot = Join-Path $env:LOCALAPPDATA "MTStudio\node$NodeMajor"

# Returns 'major.minor bits' for a real interpreter, or $null. The Microsoft Store
# placeholder and missing launcher versions simply fail this check.
function Get-PythonInfo([string]$Exe, [string[]]$PrefixArgs = @()) {
    $ErrorActionPreference = 'Continue'
    try {
        # Single quotes only: Windows PowerShell 5.1 drops the double quotes inside an argument it passes to a program, so a probe
        # written with them reached Python as a syntax error and every Python looked missing.
        $code = "import struct,sys;print('%d.%d' % sys.version_info[:2], struct.calcsize('P')*8, sys.executable)"
        $out = & $Exe @PrefixArgs -c $code 2>$null
        if ($LASTEXITCODE -ne 0 -or -not $out) { return $null }
        $parts = "$out".Trim() -split ' ', 3
        return [pscustomobject]@{ Version = $parts[0]; Bits = $parts[1]; Path = $parts[2] }
    } catch {
        return $null
    }
}

function Find-Python {
    $candidates = @(
        @{ Exe = 'py'; Args = @("-$PythonVersion") },
        @{ Exe = 'python'; Args = @() },
        @{ Exe = (Join-Path $env:LOCALAPPDATA 'Programs\Python\Python312\python.exe'); Args = @() },
        @{ Exe = (Join-Path $env:ProgramFiles 'Python312\python.exe'); Args = @() }
    )
    foreach ($candidate in $candidates) {
        if (-not (Get-Command $candidate.Exe -ErrorAction SilentlyContinue)) { continue }
        $info = Get-PythonInfo $candidate.Exe $candidate.Args
        # The version is checked because py can answer -3.x with a different release.
        if ($info -and $info.Version -eq $PythonVersion -and $info.Bits -eq '64') { return $info.Path }
    }
    return $null
}

function Install-Python {
    if (-not (Get-Command winget -ErrorAction SilentlyContinue)) {
        throw "Python $PythonVersion is missing and winget is not available. Install 64-bit Python $PythonVersion, then run: powershell -ExecutionPolicy Bypass -File .\setup.ps1 -Python <path to python.exe>"
    }
    Write-Host "Installing Python $PythonVersion for this user (no admin rights, no PATH change)..."
    & winget install --id Python.Python.3.12 --exact --scope user --silent --disable-interactivity `
        --accept-package-agreements --accept-source-agreements `
        --override '/quiet InstallAllUsers=0 PrependPath=0 Include_test=0'
    if ($LASTEXITCODE -ne 0) {
        Write-Host "winget exited with code $LASTEXITCODE; checking whether Python $PythonVersion is usable anyway."
    }
}

function Find-Node {
    $local = Get-ChildItem $NodeRoot -Directory -Filter "node-v$NodeMajor.*-win-x64" -ErrorAction SilentlyContinue |
        Where-Object { Test-Path (Join-Path $_.FullName 'npm.cmd') } |
        Select-Object -First 1
    if ($local) {
        # The downloaded copy may be blocked by group policy (AppLocker/WDAC); only use it if it runs.
        try {
            if ((& (Join-Path $local.FullName 'node.exe') --version) -like "v$NodeMajor.*") { return $local.FullName }
        } catch {
            Write-Host "Downloaded Node.js in $($local.FullName) cannot run (blocked by policy?); looking for an installed Node.js."
        }
    }

    # Fall back to an installed Node.js that Vite supports (22.12+ or newer).
    $node = Get-Command node.exe -ErrorAction SilentlyContinue
    if ($node -and (Test-Path (Join-Path (Split-Path $node.Source) 'npm.cmd'))) {
        try {
            $v = [version]((& $node.Source --version).TrimStart('v'))
            if ($v -ge [version]'22.12') { return (Split-Path $node.Source) }
        } catch {}
    }
    return $null
}

function Install-Node {
    $base = "https://nodejs.org/dist/latest-v$NodeMajor.x"
    $temp = Join-Path ([IO.Path]::GetTempPath()) ("mtstudio-node-" + [guid]::NewGuid())
    New-Item -ItemType Directory -Path $temp | Out-Null
    try {
        Write-Host "Downloading Node.js $NodeMajor from nodejs.org..."
        $sums = (Invoke-WebRequest -UseBasicParsing "$base/SHASUMS256.txt").Content
        if ($sums -is [byte[]]) { $sums = [Text.Encoding]::ASCII.GetString($sums) }
        $line = ($sums -split "`n") | Where-Object { $_ -match '^[0-9a-f]{64}\s+node-v[\d.]+-win-x64\.zip\s*$' } | Select-Object -First 1
        if (-not $line) { throw 'Could not find the Node.js Windows zip in SHASUMS256.txt.' }
        $expected, $name = $line.Trim() -split '\s+'

        $zip = Join-Path $temp $name
        Invoke-WebRequest -UseBasicParsing "$base/$name" -OutFile $zip
        $actual = (Get-FileHash $zip -Algorithm SHA256).Hash
        if ($actual -ine $expected) { throw "Checksum mismatch for $name. Nothing was installed." }

        Expand-Archive $zip -DestinationPath $temp
        New-Item -ItemType Directory -Force -Path $NodeRoot | Out-Null
        Move-Item (Join-Path $temp ($name -replace '\.zip$', '')) $NodeRoot
    } finally {
        Remove-Item $temp -Recurse -Force -ErrorAction SilentlyContinue
    }
}

# --- Python ---
if ($Python) {
    $info = Get-PythonInfo $Python
    if (-not $info) { throw "'$Python' is not a working Python interpreter." }
    if ($info.Version -ne $PythonVersion) { Write-Warning "Using Python $($info.Version); release verification uses $PythonVersion." }
    $pythonExe = $info.Path
} else {
    $pythonExe = Find-Python
    if (-not $pythonExe) {
        Install-Python
        $pythonExe = Find-Python
    }
    if (-not $pythonExe) {
        throw "Python $PythonVersion could not be installed, possibly because of IT restrictions. Install it another way, then run: powershell -ExecutionPolicy Bypass -File .\setup.ps1 -Python <path to python.exe>"
    }
}
Write-Host "Python: $pythonExe"

# --- Node.js (added to PATH for this session only) ---
$nodeDir = Find-Node
if (-not $nodeDir) {
    Install-Node
    $nodeDir = Find-Node
}
if (-not $nodeDir) { throw "Node.js $NodeMajor could not be installed in $NodeRoot." }
$env:Path = "$nodeDir;$env:Path"
Write-Host "Node.js: $nodeDir"

# --- Virtual environment and Python packages ---
$venvPython = Join-Path $PSScriptRoot '.venv\Scripts\python.exe'
if (-not (Test-Path $venvPython)) {
    & $pythonExe -m venv .venv
    if ($LASTEXITCODE -ne 0) { throw 'Creating the Python virtual environment failed.' }
}
$venvInfo = Get-PythonInfo $venvPython
if (-not $venvInfo) { throw 'The existing .venv does not work. Delete the .venv folder and run this script again.' }
if (-not $Python -and $venvInfo.Version -ne $PythonVersion) {
    throw "The existing .venv uses Python $($venvInfo.Version), not $PythonVersion. Delete the .venv folder and run this script again."
}

& $venvPython -m ensurepip --upgrade
if ($LASTEXITCODE -ne 0) { throw 'Installing pip into the virtual environment failed.' }
& $venvPython -m pip install -r requirements.txt
if ($LASTEXITCODE -ne 0) { throw 'Installing Python dependencies failed. Check the error above and your network connection.' }

# --- Frontend ---
Push-Location (Join-Path $PSScriptRoot 'ui')
try {
    & npm.cmd ci
    if ($LASTEXITCODE -ne 0) { throw 'Installing frontend dependencies failed.' }
    & npm.cmd run build
    if ($LASTEXITCODE -ne 0) { throw 'Building the frontend failed.' }
} finally {
    Pop-Location
}

# --- Optional extras, listed at the end of requirements.txt ---
# `# optional:`, `# extra:` and `# ollama:` lines: comments to pip, read here. Each is tried on its own; one that cannot be installed is a
# message, not a stop. Nothing in modelling depends on them.
function Get-OptionalLines([string]$kind) {
    $list = Join-Path $PSScriptRoot 'requirements.txt'
    if (-not (Test-Path $list)) { return @() }
    foreach ($line in Get-Content $list) {
        if ($line -match "^#\s*${kind}:\s*(\S+)") { $Matches[1] }
    }
}

# Installs one package and says which; returns whether it worked.
function Install-OptionalPackage([string]$package) {
    $name = ($package -split '[<>=!~\[ ]', 2)[0]
    Write-Host "  $name..."
    $ErrorActionPreference = 'Continue'   # a native command that fails is a message here, not a stop
    $null = & $venvPython -m pip install $package 2>&1
    $ok = $LASTEXITCODE -eq 0
    $global:LASTEXITCODE = 0              # an optional package that cannot be installed must not make setup look failed
    $ErrorActionPreference = 'Stop'
    if (-not $ok) { Write-Host "  Could not install $package. It is optional: only the feature it serves is missing." }
    return $ok
}

# App features (`# optional:` lines): Motion, the mesh tools, PDF drawings, the helper's Kokoro voice. Kokoro also needs its two voice files.
function Install-OptionalFeatures {
    $packages = @(Get-OptionalLines 'optional')
    if ($SkipModels -or -not $packages) { return }
    Write-Host 'Optional app features (see the end of requirements.txt):'
    $kokoro = $false
    foreach ($package in $packages) {
        $ok = Install-OptionalPackage $package
        if ($ok -and $package -like 'kokoro-onnx*') { $kokoro = $true }
    }
    if (-not ($packages | Where-Object { $_ -like 'kokoro-onnx*' })) { return }
    Write-Host "The helper's Kokoro voice files (about 120 MB, once)..."
    $failed = $true
    if ($kokoro) {
        $ErrorActionPreference = 'Continue'
        & $venvPython -m mtstudio.studio.studio_voice --install-kokoro 2>&1 | ForEach-Object { Write-Host "  $_" }
        $failed = $LASTEXITCODE -ne 0
        $global:LASTEXITCODE = 0
        $ErrorActionPreference = 'Stop'
    }
    if ($failed) { Write-Host '  Could not set up Kokoro. This is optional; Oscar uses this computer''s voice instead. Try later: python -m mtstudio.studio.studio_voice --install-kokoro' }
    else { Write-Host '  Kokoro is ready: Oscar picks it automatically (Settings, Assistant, Oscar speaks).' }
}
try { Install-OptionalFeatures } catch { Write-Host "Optional app features skipped: $($_.Exception.Message)" }

# Opt-in extras (`# extra:` lines): only with -Extras.
function Install-Extras {
    $packages = @(Get-OptionalLines 'extra')
    if (-not $packages) { return }
    if (-not $Extras) {
        Write-Host "Opt-in extras not installed: $(($packages | ForEach-Object { ($_ -split '[<>=!~\[ ]', 2)[0] }) -join ', '). Add them with: powershell -ExecutionPolicy Bypass -File .\setup.ps1 -Extras"
        return
    }
    Write-Host 'Opt-in extras:'
    foreach ($package in $packages) { $null = Install-OptionalPackage $package }
}
try { Install-Extras } catch { Write-Host "Opt-in extras skipped: $($_.Exception.Message)" }

# --- Optional Ollama models (`# ollama:` lines of requirements.txt) ---
# The helper's voice (phonon) is optional: it needs Ollama 0.40.9 or later and, for now, Apple Silicon. Setup tries to pull each listed
# model, says plainly if it cannot, and carries on. Modelling never depends on it; Oscar then uses this computer's own voice.
function Install-OptionalModels {
    $models = @(Get-OptionalLines 'ollama')
    if ($SkipModels -or -not $models) { return }
    $ollama = Get-Command ollama -ErrorAction SilentlyContinue
    if (-not $ollama) {
        Write-Host 'Optional: install Ollama (https://ollama.com) if you want Oscar to speak with the phonon voice. Until then he uses this computer''s voice.'
        return
    }
    foreach ($model in $models) {
        Write-Host "Optional model $model (Ollama)..."
        $ErrorActionPreference = 'Continue'   # a native command that fails is a message here, not a stop
        $output = & $ollama.Source pull $model 2>&1 | Out-String
        $failed = $LASTEXITCODE -ne 0
        $global:LASTEXITCODE = 0               # an optional model that cannot be pulled must not make setup look failed
        $ErrorActionPreference = 'Stop'
        if ($failed) {
            $reason = ($output -split "`n" | Where-Object { $_ -match 'Error' } | Select-Object -Last 1)
            Write-Host "  Could not pull ${model}: $("$reason".Trim()). This is optional; Oscar uses this computer's voice instead."
        } else {
            Write-Host "  $model is ready. Choose it in Settings, Assistant, Oscar speaks."
        }
    }
}
try { Install-OptionalModels } catch { Write-Host "Optional models skipped: $($_.Exception.Message)" }

Write-Host 'LOOM is ready. Start with: powershell -NoProfile -ExecutionPolicy Bypass -File .\studio.ps1 start'
Write-Host 'Then open http://127.0.0.1:3031/ . No AI account or API key is needed for modelling.'
