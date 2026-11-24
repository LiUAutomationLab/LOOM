# One-command setup for LOOM, including local Ollama chat.
#   powershell -ExecutionPolicy Bypass -File .\setup.ps1
# Finds or installs Python 3.12 and Node.js 24 in user folders (no admin rights and
# no permanent PATH change), then creates .venv, installs packages and builds the UI.
param(
    [string]$Python = '',
    [string]$OllamaModel = '',
    [switch]$SkipLocalAI,
    [switch]$UseLocalAI
)

$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'
Set-Location $PSScriptRoot

# The UI build fails on network drives because Vite mishandles their UNC paths, so
# stop before anything is installed.
$root = [IO.Path]::GetPathRoot($PSScriptRoot)
if ($root.StartsWith('\\') -or ([IO.DriveInfo]::new($root).DriveType -eq [IO.DriveType]::Network)) {
    throw "This folder is on a network drive ($PSScriptRoot), where the UI build fails. Clone or move the repo to a local drive such as C:\Users\$env:USERNAME\MT2\cadagent and run this script there."
}

$PythonVersion = '3.12'
$NodeMajor = '24'
$NodeRoot = Join-Path $env:LOCALAPPDATA "MTStudio\node$NodeMajor"

# Returns 'major.minor bits' for a real interpreter, or $null. The Microsoft Store
# placeholder and missing launcher versions simply fail this check.
function Get-PythonInfo([string]$Exe, [string[]]$PrefixArgs = @()) {
    $ErrorActionPreference = 'Continue'
    try {
        $code = 'import struct,sys;print(str(sys.version_info[0])+chr(46)+str(sys.version_info[1]),struct.calcsize(chr(80))*8,sys.executable)'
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
        throw "Python $PythonVersion is missing and winget is not available. Install 64-bit Python $PythonVersion, then run: pwsh -File .\setup.ps1 -Python <path to python.exe>"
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
    if ($local) { return $local.FullName }

    $node = Get-Command node.exe -ErrorAction SilentlyContinue
    if ($node -and (Test-Path (Join-Path (Split-Path $node.Source) 'npm.cmd'))) {
        if ((& $node.Source --version) -like "v$NodeMajor.*") { return (Split-Path $node.Source) }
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
        throw "Python $PythonVersion could not be installed, possibly because of IT restrictions. Install it another way, then run: pwsh -File .\setup.ps1 -Python <path to python.exe>"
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
& $venvPython -m pip install -r requirements.txt -r requirements-geometry.txt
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

# --- Local model runtime, model download/alias and verified chat settings ---
if (-not $SkipLocalAI) {
    & (Join-Path $PSScriptRoot 'setup-ollama.ps1') -ProjectRoot $PSScriptRoot -Model $OllamaModel -ForceLocal:$UseLocalAI
} else {
    Write-Host 'Local AI installation skipped; existing chat settings are unchanged.'
}

Write-Host 'LOOM is ready. Start with: powershell -ExecutionPolicy Bypass -File .\start-studio.ps1'
Write-Host 'Then open http://127.0.0.1:3031/ . No AI account or API key is needed for modelling.'
