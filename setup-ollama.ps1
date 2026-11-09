# Local AI setup, shared by setup.ps1 and start-studio.ps1 (PowerShell 5.1+).
[CmdletBinding()]
param(
    [string]$ProjectRoot = $PSScriptRoot,
    [string]$Model = '',
    [switch]$StartOnly,
    [switch]$ForceLocal
)

function Get-LoomChatSettings([string]$Folder) {
    $settings = @{}
    $names = @('MT_CHAT_PROVIDER', 'MT_CHAT_MODEL', 'MT_CHAT_BASE_URL')
    $path = Join-Path $Folder '.env'
    if (Test-Path $path) {
        foreach ($line in [IO.File]::ReadAllLines($path)) {
            if ($line -match '^\s*(MT_CHAT_PROVIDER|MT_CHAT_MODEL|MT_CHAT_BASE_URL)\s*=(.*)$') {
                $settings[$matches[1]] = $matches[2].Trim().Trim('"', "'")
            }
        }
    }
    foreach ($name in $names) {
        $value = [Environment]::GetEnvironmentVariable($name, 'Process')
        if (Test-Path "Env:$name") { $settings[$name] = $value.Trim() }
    }
    return $settings
}

function Set-LoomChatSettings([string]$Folder, [hashtable]$Values) {
    # Preserve API keys, unrelated settings and comments; write UTF-8 without BOM.
    $path = Join-Path $Folder '.env'
    $original = if (Test-Path $path) { [IO.File]::ReadAllText($path) } else { '' }
    $newline = if ($original.Contains("`r`n")) { "`r`n" } else { "`n" }
    $lines = [Collections.Generic.List[string]]::new()
    $seen = @{}
    foreach ($line in ($original -split '\r?\n')) {
        if ($line -match '^\s*(MT_CHAT_PROVIDER|MT_CHAT_MODEL|MT_CHAT_BASE_URL)\s*=') {
            $key = $matches[1]
            $lines.Add("$key=$($Values[$key])"); $seen[$key] = $true
        } else { $lines.Add($line) }
    }
    foreach ($key in @('MT_CHAT_PROVIDER', 'MT_CHAT_MODEL', 'MT_CHAT_BASE_URL')) {
        if (-not $seen[$key]) { $lines.Add("$key=$($Values[$key])") }
    }
    $content = (($lines -join $newline).TrimEnd("`r", "`n")) + $newline
    if ($content -eq $original) { return }
    $temporary = Join-Path $Folder ('.env.loom-' + [guid]::NewGuid() + '.tmp')
    try {
        [IO.File]::WriteAllText($temporary, $content, [Text.UTF8Encoding]::new($false))
        if (Test-Path $path) {
            $backup = Join-Path $Folder '.env.before-ollama'
            if (-not (Test-Path $backup)) { Copy-Item $path $backup }
            [IO.File]::Replace($temporary, $path, ($temporary + '.previous'))
        } else { [IO.File]::Move($temporary, $path) }
    } finally {
        if (Test-Path $temporary) { Remove-Item $temporary -Force }
        if (Test-Path ($temporary + '.previous')) { Remove-Item ($temporary + '.previous') -Force }
    }
}

function Invoke-LoomOllamaApi([string]$Base, [string]$Route, $Body = $null, [int]$Timeout = 10) {
    $parameters = @{ Uri = "$($Base.TrimEnd('/'))$Route"; TimeoutSec = $Timeout; ErrorAction = 'Stop' }
    if ($null -ne $Body) {
        $parameters.Method = 'Post'
        $parameters.ContentType = 'application/json'
        $parameters.Body = ConvertTo-Json -InputObject $Body -Depth 20 -Compress
    }
    $result = Invoke-RestMethod @parameters
    if ($result.error) { throw 'Ollama reported a model operation error. Check the local server logs.' }
    return $result
}

function Test-LoomOllamaServer([string]$Base) {
    try {
        $version = Invoke-LoomOllamaApi $Base '/api/version' -Timeout 3
        $tags = Invoke-LoomOllamaApi $Base '/api/tags' -Timeout 3
        return [bool]($version.version -and ($null -ne $tags.models))
    } catch { return $false }
}

function Get-LoomOllamaModel([string]$Base, [string]$Name) {
    try { return Invoke-LoomOllamaApi $Base '/api/show' @{ model = $Name } }
    catch {
        $response = $_.Exception.Response
        if ($response -and [int]$response.StatusCode -eq 404) { return $null }
        throw "Could not inspect local Ollama model '$Name'. Check the server and endpoint."
    }
}

function Find-LoomOllama([string]$Folder) {
    $command = Get-Command ollama.exe -ErrorAction SilentlyContinue
    if ($command) { return $command.Source }
    foreach ($path in @(
        (Join-Path $env:LOCALAPPDATA 'Programs\Ollama\ollama.exe'),
        (Join-Path $env:LOCALAPPDATA 'LOOM\Ollama\runtime\ollama.exe'),
        (Join-Path $Folder 'output\ollama\runtime\ollama.exe')
    )) { if (Test-Path $path) { return $path } }
    return $null
}

function Install-LoomOllama {
    # Official standalone distribution: no administrator account or PATH change.
    $architecture = if ($env:PROCESSOR_ARCHITECTURE -eq 'ARM64' -or $env:PROCESSOR_ARCHITEW6432 -eq 'ARM64') { 'arm64' } else { 'amd64' }
    $release = Invoke-RestMethod -Uri 'https://api.github.com/repos/ollama/ollama/releases/latest' `
        -Headers @{ 'User-Agent' = 'LOOM-local-setup' } -TimeoutSec 60
    $asset = $release.assets | Where-Object { $_.name -eq "ollama-windows-$architecture.zip" } | Select-Object -First 1
    if (-not $asset -or $asset.digest -notmatch '^sha256:[0-9a-f]{64}$') {
        throw 'The official Ollama Windows release has no matching archive/checksum. Install Ollama from https://ollama.com/download/windows and rerun setup.'
    }
    $temporary = Join-Path ([IO.Path]::GetTempPath()) ('loom-ollama-' + [guid]::NewGuid())
    $destination = Join-Path $env:LOCALAPPDATA 'LOOM\Ollama\runtime'
    New-Item -ItemType Directory -Force -Path $temporary | Out-Null
    try {
        Write-Host ("Downloading official Ollama {0} ({1:N0} MB)..." -f $release.tag_name, ($asset.size / 1MB))
        $archive = Join-Path $temporary 'ollama.zip'
        Invoke-WebRequest -UseBasicParsing -Uri $asset.browser_download_url -OutFile $archive -TimeoutSec 7200
        $digest = (Get-FileHash $archive -Algorithm SHA256).Hash.ToLowerInvariant()
        if ("sha256:$digest" -ne $asset.digest) { throw 'Ollama archive checksum mismatch; nothing was installed.' }
        $expanded = Join-Path $temporary 'runtime'
        Expand-Archive -Path $archive -DestinationPath $expanded
        if (-not (Test-Path (Join-Path $expanded 'ollama.exe'))) { throw 'Ollama archive does not contain ollama.exe.' }
        New-Item -ItemType Directory -Force -Path (Split-Path $destination) | Out-Null
        if (Test-Path $destination) { throw "An incomplete Ollama runtime exists at $destination. Move it aside and rerun setup." }
        Move-Item -Path $expanded -Destination $destination
        return (Join-Path $destination 'ollama.exe')
    } finally { Remove-Item $temporary -Recurse -Force -ErrorAction SilentlyContinue }
}

function Start-LoomOllama([string]$Executable, [string]$Base, [string]$Folder) {
    $uri = [uri]$Base
    $settings = @{ OLLAMA_HOST = $uri.Authority; OLLAMA_NO_CLOUD = '1';
                   OLLAMA_CONTEXT_LENGTH = '32768'; OLLAMA_NUM_PARALLEL = '1'; OLLAMA_KEEP_ALIVE = '30m' }
    $projectModels = Join-Path $Folder 'output\ollama\models'
    if (-not $env:OLLAMA_MODELS -and (Test-Path (Join-Path $projectModels 'manifests'))) {
        $settings.OLLAMA_MODELS = $projectModels
    }
    $previous = @{}
    $logs = Join-Path $Folder 'output'
    New-Item -ItemType Directory -Force -Path $logs | Out-Null
    try {
        foreach ($key in $settings.Keys) {
            $previous[$key] = if (Test-Path "Env:$key") { [Environment]::GetEnvironmentVariable($key, 'Process') } else { $null }
            [Environment]::SetEnvironmentVariable($key, $settings[$key], 'Process')
        }
        $process = Start-Process -FilePath $Executable -ArgumentList 'serve' -PassThru -WindowStyle Hidden `
            -WorkingDirectory (Split-Path $Executable) -RedirectStandardOutput (Join-Path $logs 'ollama-server.stdout.log') `
            -RedirectStandardError (Join-Path $logs 'ollama-server.stderr.log')
    } finally {
        foreach ($key in $previous.Keys) {
            if ($null -eq $previous[$key]) { Remove-Item "Env:$key" -ErrorAction SilentlyContinue }
            else { [Environment]::SetEnvironmentVariable($key, $previous[$key], 'Process') }
        }
    }
    $deadline = [DateTime]::UtcNow.AddSeconds(60)
    while ([DateTime]::UtcNow -lt $deadline) {
        if (Test-LoomOllamaServer $Base) { return }
        if ($process.HasExited) { break }
        Start-Sleep -Seconds 1
    }
    throw "Ollama did not become ready at $Base. See output/ollama-server.stderr.log."
}

function Initialize-LoomOllama([string]$Folder, [string]$RequestedModel = '', [bool]$OnlyStart = $false, [bool]$SelectLocal = $false) {
    $settings = Get-LoomChatSettings $Folder
    if (-not $SelectLocal -and $settings.MT_CHAT_PROVIDER -and $settings.MT_CHAT_PROVIDER -ne 'ollama') {
        Write-Host 'Existing non-Ollama chat configuration retained; local model setup skipped.'
        return
    }
    if ($OnlyStart -and $settings.MT_CHAT_PROVIDER -ne 'ollama') { return }
    $base = if ($settings.MT_CHAT_BASE_URL -and -not $SelectLocal) { $settings.MT_CHAT_BASE_URL.TrimEnd('/') } else { 'http://127.0.0.1:11434/v1' }
    $uri = $null
    if (-not [uri]::TryCreate($base, [UriKind]::Absolute, [ref]$uri) -or
        $uri.Scheme -ne 'http' -or $uri.Host -notin @('localhost', '127.0.0.1', '[::1]', '::1') -or $uri.AbsolutePath -notin @('', '/', '/v1')) {
        if (-not $SelectLocal) {
            Write-Host 'Existing custom/remote Ollama endpoint retained; automatic local setup skipped.'
            return
        }
        throw 'Local Ollama requires a loopback HTTP endpoint.'
    }
    $base = $base -replace '/v1$', ''
    $target = if ($RequestedModel) { $RequestedModel } elseif ($settings.MT_CHAT_MODEL -and (-not $SelectLocal -or $settings.MT_CHAT_PROVIDER -eq 'ollama')) { $settings.MT_CHAT_MODEL } else { 'cadagent-qwen3:8b' }
    if ($target -notmatch '^[A-Za-z0-9][A-Za-z0-9._:/+-]*$' -or $target -match ':cloud$') {
        throw 'Choose a local, downloadable, tool-capable Ollama model (for example cadagent-qwen3:8b).'
    }
    $values = @{ MT_CHAT_PROVIDER = 'ollama'; MT_CHAT_MODEL = $target; MT_CHAT_BASE_URL = "$base/v1" }
    if (-not $OnlyStart) {
        foreach ($key in $values.Keys) {
            $override = [Environment]::GetEnvironmentVariable($key, 'Process')
            if ($key -eq 'MT_CHAT_BASE_URL' -and $override) { $override = $override.TrimEnd('/') }
            if ($override -and $override -ne $values[$key]) { throw "Environment variable $key overrides this setup. Update/remove that variable and rerun setup." }
        }
    }
    if (-not (Test-LoomOllamaServer $base)) {
        $executable = Find-LoomOllama $Folder
        if (-not $executable -and $OnlyStart) { throw 'Ollama is not installed. Run setup-ollama.ps1 or setup.ps1 first.' }
        if (-not $executable) { $executable = Install-LoomOllama }
        Write-Host 'Starting local Ollama...'
        Start-LoomOllama $executable $base $Folder
    }
    $details = Get-LoomOllamaModel $base $target
    if (-not $details -and $OnlyStart) { throw "Local model '$target' is missing. Run setup-ollama.ps1 to install/restore it." }
    if (-not $details) {
        $source = $target
        if ($target -match '^cadagent-(qwen3:(?:4b|8b))$') { $source = $matches[1] }
        if (-not (Get-LoomOllamaModel $base $source)) {
            Write-Host "Downloading $source (several GB on first installation; this can take a while)..."
            Invoke-LoomOllamaApi $base '/api/pull' @{ model = $source; stream = $false } -Timeout 7200 | Out-Null
        }
        if ($source -ne $target) {
            Write-Host "Creating $target with the MT context window..."
            $context = if ($source -eq 'qwen3:4b') { 16384 } else { 32768 }
            Invoke-LoomOllamaApi $base '/api/create' @{ model = $target; from = $source; stream = $false;
                parameters = @{ num_ctx = $context; temperature = 0.2 } } -Timeout 180 | Out-Null
        }
        $details = Get-LoomOllamaModel $base $target
    }
    if (-not $details -or 'tools' -notin $details.capabilities) { throw "Model '$target' does not advertise tool calling. Choose a tool-capable model such as cadagent-qwen3:8b." }
    if ($OnlyStart) { return }
    Write-Host 'Testing local model inference (first load can take a few minutes)...'
    $reply = Invoke-LoomOllamaApi $base '/v1/chat/completions' @{
        model = $target; messages = @(@{ role = 'user'; content = 'Reply with OK.' });
        stream = $false; max_tokens = 16; reasoning_effort = 'none'
    } -Timeout 300
    if (-not $reply.choices -or -not $reply.choices[0].message.content) { throw 'The local model did not return a completion. Chat configuration was not changed.' }
    Set-LoomChatSettings $Folder $values
    Write-Host "Local AI ready: $target at $base. No API key is required."
}

if ($MyInvocation.InvocationName -ne '.') {
    $ErrorActionPreference = 'Stop'
    if ([Environment]::OSVersion.Platform -ne [PlatformID]::Win32NT) { throw 'This installer is for Windows. On macOS, start the project runtime with: .venv/bin/python studio_chat.py start-ollama' }
    Initialize-LoomOllama $ProjectRoot $Model ([bool]$StartOnly) ([bool]$ForceLocal)
}
