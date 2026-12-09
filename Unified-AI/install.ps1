[CmdletBinding()]
param([switch]$SkipModelDownloads)
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $root

function Require-Command([string]$Name, [string]$Hint) {
    if (-not (Get-Command $Name -ErrorAction SilentlyContinue)) { throw "$Name is required. $Hint" }
}

$py = Get-Command py -ErrorAction SilentlyContinue
if ($py) {
    & py -3.11 --version 2>$null
    if ($LASTEXITCODE -eq 0) { $python = 'py'; $pythonArgs = @('-3.11') }
    else {
        & py -3 --version 2>$null
        if ($LASTEXITCODE -eq 0) {
            $pyVersion = (& py -3 -c 'import sys; print("%d.%d" % sys.version_info[:2])').Split('.') | ForEach-Object { [int]$_ }
            if ($pyVersion[0] -eq 3 -and $pyVersion[1] -ge 11) { $python = 'py'; $pythonArgs = @('-3') }
        }
    }
}
if (-not $python) {
    $pythonCmd = Get-Command python -ErrorAction SilentlyContinue
    if ($pythonCmd) {
        $version = & python -c 'import sys; print("%d.%d" % sys.version_info[:2])'
        $parts = $version.Split('.') | ForEach-Object { [int]$_ }
        if ($parts[0] -eq 3 -and $parts[1] -ge 11) { $python = 'python'; $pythonArgs = @() }
    }
}
if (-not $python) { throw 'Python 3.11 or newer is required. Install it from https://www.python.org/downloads/windows/ and rerun.' }
$driveName = (Split-Path -Qualifier $root).TrimEnd('\', ':')
$freeGb = [math]::Floor((Get-PSDrive -Name $driveName).Free / 1GB)
if ($freeGb -lt 12) { throw "At least 12 GB free disk space is recommended for Python packages and the configured Qwen 2.5 coder 3B, MiniLM, and BGE reranker models. Available: $freeGb GB." }
Write-Host "Disk space check passed: $freeGb GB free. Plan for at least 12 GB during first-time dependency and configured model downloads."

if (-not (Test-Path '.env')) { Copy-Item '.env.example' '.env'; Write-Host 'Created .env from .env.example; add credentials only for optional integrations.' }
$envLines = @(Get-Content '.env')
$tokenLine = $envLines | Where-Object { $_ -match '^ASSISTANT_API_TOKEN=' } | Select-Object -First 1
if (-not $tokenLine -or -not ($tokenLine -replace '^ASSISTANT_API_TOKEN=', '').Trim()) {
    $bytes = New-Object byte[] 48
    $rng = [Security.Cryptography.RandomNumberGenerator]::Create()
    $rng.GetBytes($bytes)
    $rng.Dispose()
    $token = [Convert]::ToBase64String($bytes).TrimEnd('=').Replace('+','-').Replace('/','_')
    if ($tokenLine) { $envLines = @($envLines | ForEach-Object { if ($_ -match '^ASSISTANT_API_TOKEN=') { "ASSISTANT_API_TOKEN=$token" } else { $_ } }) }
    else { $envLines += "ASSISTANT_API_TOKEN=$token" }
    Set-Content -Path '.env' -Value $envLines -Encoding UTF8
    Write-Host 'Generated a local ASSISTANT_API_TOKEN in .env for the authenticated UI and API.'
}
if (-not (Test-Path '.venv\Scripts\python.exe')) { & $python @pythonArgs -m venv .venv; if ($LASTEXITCODE) { throw 'Could not create .venv.' } }
$venvPython = Join-Path $root '.venv\Scripts\python.exe'
& $venvPython -m pip install --upgrade pip
if ($LASTEXITCODE) { throw 'Could not upgrade pip.' }
# CPU-only PyTorch keeps a recruiter workstation from pulling CUDA packages.
& $venvPython -m pip install --index-url https://download.pytorch.org/whl/cpu torch
if ($LASTEXITCODE) { throw 'CPU PyTorch installation failed.' }
& $venvPython -m pip install -r backend\requirements.txt -r frontend\requirements.txt
if ($LASTEXITCODE) { throw 'Python dependency installation failed.' }
& $venvPython -m playwright install chromium
if ($LASTEXITCODE) { throw 'Playwright Chromium installation failed.' }

Require-Command docker 'Install Docker Desktop and enable Linux containers; Qdrant runs as a persistent local service container.'
& docker info *> $null
if ($LASTEXITCODE) { throw 'Docker Desktop is installed but not running. Start it and rerun install.ps1.' }
if (-not (Get-Command ollama -ErrorAction SilentlyContinue)) {
    Require-Command winget 'Install Ollama from https://ollama.com/download/windows, then rerun.'
    & winget install --id Ollama.Ollama --exact --accept-package-agreements --accept-source-agreements
    if ($LASTEXITCODE) { throw 'Ollama installation failed.' }
    $env:Path = [Environment]::GetEnvironmentVariable('Path','Machine') + ';' + [Environment]::GetEnvironmentVariable('Path','User')
    Require-Command ollama 'Restart PowerShell after installing Ollama, then rerun.'
}
& (Join-Path $root 'start.ps1') -ServicesOnly

if (-not $SkipModelDownloads) {
    & ollama pull qwen2.5-coder:3b-instruct
    if ($LASTEXITCODE) { throw 'Could not download configured Ollama model qwen2.5-coder:3b-instruct.' }
    & ollama pull qwen3:4b
    if ($LASTEXITCODE) { throw 'Could not download the Qwen3 model required by the career mentor endpoints.' }
$env:HF_HOME = Join-Path $root 'models\huggingface'
    & $venvPython -c "from sentence_transformers import SentenceTransformer, CrossEncoder; SentenceTransformer('sentence-transformers/all-MiniLM-L6-v2'); CrossEncoder('BAAI/bge-reranker-base'); print('Embedding and reranker models cached.')"
    if ($LASTEXITCODE) { throw 'Could not cache the configured sentence-transformer and BGE reranker models.' }
}
Write-Host 'Installation complete. Run .\start.ps1 to launch Unified AI.'
