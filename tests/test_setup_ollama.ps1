# Run with PowerShell 5.1+; no downloads, model weights or administrator access.
$ErrorActionPreference = 'Stop'
$helper = Join-Path (Split-Path $PSScriptRoot) 'setup-ollama.ps1'
$names = @('MT_CHAT_PROVIDER', 'MT_CHAT_MODEL', 'MT_CHAT_BASE_URL', 'LOCALAPPDATA')
$saved = @{}
foreach ($name in $names) {
    $saved[$name] = if (Test-Path "Env:$name") { [Environment]::GetEnvironmentVariable($name, 'Process') } else { $null }
    Remove-Item "Env:$name" -ErrorAction SilentlyContinue
}
$sandbox = Join-Path ([IO.Path]::GetTempPath()) ('loom-setup-tests-' + [guid]::NewGuid())
New-Item -ItemType Directory $sandbox | Out-Null
$count = 0
function Assert($Condition, [string]$Message) { if (-not $Condition) { throw $Message } }
function Test([string]$Name, [scriptblock]$Body) {
    $folder = Join-Path $sandbox ([guid]::NewGuid().ToString())
    New-Item -ItemType Directory $folder | Out-Null
    & {
        . $helper
        & $Body
    }
    $script:count++
    Write-Host "PASS $Name"
}
try {
    foreach ($file in @($helper, (Join-Path (Split-Path $PSScriptRoot) 'setup.ps1'),
                        (Join-Path (Split-Path $PSScriptRoot) 'setup2 2.ps1'),
                        (Join-Path (Split-Path $PSScriptRoot) 'start-studio.ps1'))) {
        $parseErrors = $null; $tokens = $null
        [Management.Automation.Language.Parser]::ParseFile($file, [ref]$tokens, [ref]$parseErrors) | Out-Null
        Assert ($parseErrors.Count -eq 0) "PowerShell syntax errors in $file"
    }
    Test 'configuration preserves comments, keys and backup; process environment wins' {
        $path = Join-Path $folder '.env'
        $original = "# keep this`r`nMT_CHAT_MODEL='old'`r`nMT_CHAT_API_KEY=test-secret`r`nOTHER=value`r`n"
        [IO.File]::WriteAllText($path, $original)
        Assert ((Get-LoomChatSettings $folder).MT_CHAT_MODEL -eq 'old') 'Quoted model parsing failed'
        Set-LoomChatSettings $folder @{ MT_CHAT_PROVIDER='ollama'; MT_CHAT_MODEL='new'; MT_CHAT_BASE_URL='http://localhost:11434/v1' }
        $content = [IO.File]::ReadAllText($path)
        Assert ($content.Contains('# keep this') -and $content.Contains('MT_CHAT_API_KEY=test-secret') -and $content.Contains('OTHER=value')) 'Unrelated settings changed'
        Assert ([IO.File]::ReadAllText((Join-Path $folder '.env.before-ollama')) -eq $original) 'Backup changed'
        Assert ([IO.File]::ReadAllBytes($path)[0] -ne 239) 'Unexpected UTF-8 BOM'
        $env:MT_CHAT_MODEL = 'override'
        try { Assert ((Get-LoomChatSettings $folder).MT_CHAT_MODEL -eq 'override') 'Environment precedence failed' }
        finally { Remove-Item Env:MT_CHAT_MODEL }
    }
    Test 'cloud and remote configurations are retained without installing' {
        function Install-LoomOllama { throw 'Unexpected install' }
        function Test-LoomOllamaServer { throw 'Unexpected probe' }
        foreach ($configuration in @("MT_CHAT_PROVIDER=openai`n", "MT_CHAT_PROVIDER=ollama`nMT_CHAT_BASE_URL=http://other-host:11434/v1`n")) {
            [IO.File]::WriteAllText((Join-Path $folder '.env'), $configuration)
            Initialize-LoomOllama $folder
            Assert ([IO.File]::ReadAllText((Join-Path $folder '.env')) -eq $configuration) 'Existing provider changed'
        }
    }
    Test 'empty Ollama model list is a healthy server' {
        function Invoke-LoomOllamaApi($Base, $Route, $Body, $Timeout) {
            if ($Route -eq '/api/version') { return @{version='test'} }
            return @{models=@()}
        }
        Assert (Test-LoomOllamaServer 'http://localhost:11434') 'Empty tags rejected'
    }
    Test 'explicit switch from cloud selects a local model' {
        [IO.File]::WriteAllText((Join-Path $folder '.env'), "MT_CHAT_PROVIDER=openai`nMT_CHAT_MODEL=cloud-only-model`nMT_CHAT_BASE_URL=https://cloud.example/v1`n")
        function Test-LoomOllamaServer { return $true }
        function Get-LoomOllamaModel($Base,$Name) {
            Assert ($Name -eq 'cadagent-qwen3:8b') 'Cloud model reused for local installation'
            return @{capabilities=@('tools')}
        }
        function Invoke-LoomOllamaApi { return @{choices=@(@{message=@{content='OK'}})} }
        Initialize-LoomOllama $folder '' $false $true
        $settings=Get-LoomChatSettings $folder
        Assert ($settings.MT_CHAT_PROVIDER -eq 'ollama' -and $settings.MT_CHAT_BASE_URL -eq 'http://127.0.0.1:11434/v1') 'Local provider not selected'
    }
    Test 'fresh installation downloads base then creates alias and tests inference' {
        $state = @{ calls = [Collections.Generic.List[string]]::new(); installed=$false }
        function Test-LoomOllamaServer { return $false }
        function Find-LoomOllama { return $null }
        function Install-LoomOllama { $state.calls.Add('install'); return 'fake.exe' }
        function Start-LoomOllama { $state.calls.Add('start') }
        function Get-LoomOllamaModel { if ($state.installed) { return @{ capabilities=@('tools') } } }
        function Invoke-LoomOllamaApi($Base, $Route, $Body, $Timeout) {
            Assert (-not (Test-Path (Join-Path $folder '.env'))) 'Configuration saved before inference'
            $state.calls.Add($Route)
            if ($Route -eq '/api/create') {
                Assert ($Body.from -eq 'qwen3:8b' -and $Body.parameters.num_ctx -eq 32768) 'Wrong alias'
                $state.installed = $true
            }
            if ($Route -eq '/v1/chat/completions') { return @{choices=@(@{message=@{content='OK'}})} }
        }
        Initialize-LoomOllama $folder
        Assert (($state.calls -join ',') -eq 'install,start,/api/pull,/api/create,/v1/chat/completions') 'Wrong setup order'
        Assert ((Get-LoomChatSettings $folder).MT_CHAT_MODEL -eq 'cadagent-qwen3:8b') 'Model not saved'
    }
    Test 'downloaded base model is reused when only alias is missing' {
        $state = @{ created=$false; context=0 }
        function Test-LoomOllamaServer { return $true }
        function Install-LoomOllama { throw 'Unexpected install' }
        function Get-LoomOllamaModel($Base, $Name) {
            if ($Name -eq 'qwen3:4b' -or $state.created) { return @{capabilities=@('tools')} }
        }
        function Invoke-LoomOllamaApi($Base, $Route, $Body, $Timeout) {
            if ($Route -eq '/api/pull') { throw 'Unexpected pull' }
            if ($Route -eq '/api/create') { $state.created=$true; $state.context=$Body.parameters.num_ctx }
            if ($Route -eq '/v1/chat/completions') { return @{choices=@(@{message=@{content='OK'}})} }
        }
        Initialize-LoomOllama $folder 'cadagent-qwen3:4b'
        Assert ($state.created -and $state.context -eq 16384) 'Small model alias not created'
    }
    Test 'failed inference leaves configuration untouched' {
        $original = "MT_CHAT_PROVIDER=ollama`nMT_CHAT_MODEL=existing`n"
        [IO.File]::WriteAllText((Join-Path $folder '.env'), $original)
        function Test-LoomOllamaServer { return $true }
        function Get-LoomOllamaModel { return @{capabilities=@('tools')} }
        function Invoke-LoomOllamaApi { throw 'inference failed' }
        $failed=$false
        try { Initialize-LoomOllama $folder } catch { $failed=$true }
        Assert $failed 'Inference failure ignored'
        Assert ([IO.File]::ReadAllText((Join-Path $folder '.env')) -eq $original) 'Configuration changed on failure'
    }
    Test 'launch starts existing runtime but never downloads or warms the model' {
        [IO.File]::WriteAllText((Join-Path $folder '.env'), "MT_CHAT_PROVIDER=ollama`nMT_CHAT_MODEL=existing`n")
        $state=@{started=$false}
        function Test-LoomOllamaServer { return $false }
        function Find-LoomOllama { return 'existing.exe' }
        function Start-LoomOllama { $state.started=$true }
        function Get-LoomOllamaModel { return @{capabilities=@('tools')} }
        function Install-LoomOllama { throw 'Unexpected install' }
        function Invoke-LoomOllamaApi { throw 'Unexpected download/inference' }
        Initialize-LoomOllama $folder '' $true
        Assert $state.started 'Runtime not started'
        function Find-LoomOllama { return $null }
        $failed=$false
        try { Initialize-LoomOllama $folder '' $true } catch { $failed=$true }
        Assert $failed 'Missing runtime was not reported'
        function Test-LoomOllamaServer { return $true }
        function Get-LoomOllamaModel { return $null }
        $failed=$false
        try { Initialize-LoomOllama $folder '' $true } catch { $failed=$true }
        Assert $failed 'Missing model was not reported'
    }
    Test 'tool support is required before saving connection' {
        function Test-LoomOllamaServer { return $true }
        function Get-LoomOllamaModel { return @{capabilities=@('completion')} }
        $failed=$false
        try { Initialize-LoomOllama $folder } catch { $failed=$true }
        Assert ($failed -and -not (Test-Path (Join-Path $folder '.env'))) 'Non-tool model accepted'
    }
    Test 'conflicting process configuration is reported before installing' {
        function Test-LoomOllamaServer { throw 'Unexpected network call' }
        $env:MT_CHAT_MODEL='existing'
        try {
            $message=''
            try { Initialize-LoomOllama $folder 'different' } catch { $message=$_.Exception.Message }
            Assert ($message -like 'Environment variable MT_CHAT_MODEL overrides*') 'Conflict not detected early'
        } finally { Remove-Item Env:MT_CHAT_MODEL }
    }
    Test 'startup restores parent process environment after failure' {
        $prior=if (Test-Path Env:OLLAMA_HOST) { $env:OLLAMA_HOST } else { $null }
        function Start-Process { throw 'Simulated process failure' }
        try {
            $env:OLLAMA_HOST='original'
            try { Start-LoomOllama 'fake.exe' 'http://localhost:11434' $folder } catch { }
            Assert ($env:OLLAMA_HOST -eq 'original') 'Parent environment changed'
        } finally {
            if ($null -eq $prior) { Remove-Item Env:OLLAMA_HOST -ErrorAction SilentlyContinue }
            else { $env:OLLAMA_HOST=$prior }
        }
    }
    Test 'installer verifies archive checksum before extracting' {
        $env:LOCALAPPDATA=$folder
        $state=@{valid=$false; extracted=$false}
        function Invoke-RestMethod {
            $architecture=if ($env:PROCESSOR_ARCHITECTURE -eq 'ARM64' -or $env:PROCESSOR_ARCHITEW6432 -eq 'ARM64') { 'arm64' } else { 'amd64' }
            return @{tag_name='test'; assets=@(@{name="ollama-windows-$architecture.zip"; digest=('sha256:' + ('a' * 64)); size=1; browser_download_url='https://example.invalid/unused'})}
        }
        function Invoke-WebRequest($OutFile) { [IO.File]::WriteAllText($OutFile, 'fixture') }
        function Get-FileHash {
            if ($state.valid) { return @{Hash=('a' * 64)} }
            return @{Hash=('b' * 64)}
        }
        function Expand-Archive($DestinationPath) {
            $state.extracted=$true
            New-Item -ItemType Directory -Path $DestinationPath | Out-Null
            [IO.File]::WriteAllText((Join-Path $DestinationPath 'ollama.exe'), 'fixture')
        }
        $message=''
        try { Install-LoomOllama } catch { $message=$_.Exception.Message }
        Assert ($message -like '*checksum mismatch*' -and -not $state.extracted) 'Corrupt archive extracted'
        $state.valid=$true
        $executable=Install-LoomOllama
        Assert ($state.extracted -and (Test-Path $executable)) 'Verified executable not installed'
    }
    Write-Host "$count setup tests passed."
} finally {
    foreach ($name in $names) {
        if ($null -eq $saved[$name]) { Remove-Item "Env:$name" -ErrorAction SilentlyContinue }
        else { [Environment]::SetEnvironmentVariable($name, $saved[$name], 'Process') }
    }
    Remove-Item $sandbox -Recurse -Force
}
