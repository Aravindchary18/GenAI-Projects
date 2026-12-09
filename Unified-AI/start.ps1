[CmdletBinding()]
param([switch]$ServicesOnly)
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $root
$env:HF_HOME = Join-Path $root 'models\huggingface'
$stateDir = Join-Path $root '.run'
New-Item -ItemType Directory -Force $stateDir | Out-Null
$pidFile = Join-Path $stateDir 'processes.json'
$started = @()
if (Test-Path $pidFile) {
    $prior = Get-Content $pidFile -Raw | ConvertFrom-Json
    foreach ($item in @($prior)) {
        if ($item.kind -eq 'process') {
            $process = Get-CimInstance Win32_Process -Filter "ProcessId = $([int]$item.pid)" -ErrorAction SilentlyContinue
            if ($process -and $process.CommandLine -like "*$($item.command)*") { $started += $item }
        } elseif ($item.kind -eq 'docker' -and $item.name -eq 'unified-ai-qdrant') {
            $running = (& docker inspect -f '{{.State.Running}}' unified-ai-qdrant 2>$null)
            if ($LASTEXITCODE -eq 0 -and $running -eq 'true') { $started += $item }
        }
    }
}
function Save-StartedProcesses { ConvertTo-Json -InputObject @($started) -Depth 4 | Set-Content -Encoding UTF8 $pidFile }
function Test-Port([int]$Port) { try { $c = [Net.Sockets.TcpClient]::new(); $a = $c.BeginConnect('127.0.0.1',$Port,$null,$null); $ok = $a.AsyncWaitHandle.WaitOne(400); if ($ok) { $c.EndConnect($a); $true } else { $false }; $c.Dispose() } catch { $false } }
function Wait-Port([int]$Port,[string]$Name) { for ($i = 0; $i -lt 180; $i++) { if (Test-Port $Port) { return }; Start-Sleep -Seconds 1 }; $stdout = Join-Path $stateDir "$($Name).out.log"; $stderr = Join-Path $stateDir "$($Name).err.log"; if (Test-Path $stdout) { Write-Host "===== $Name stdout ====="; Get-Content $stdout -Tail 100 }; if (Test-Path $stderr) { Write-Host "===== $Name stderr ====="; Get-Content $stderr -Tail 100 }; throw "$Name did not become ready on port $Port within 180 seconds. Check logs in .run." }
if (-not (Test-Path '.env')) { throw 'Missing .env. Run .\install.ps1 first.' }
if (-not (Get-Command docker -ErrorAction SilentlyContinue)) { throw 'Docker is required for the Qdrant service. Run .\install.ps1.' }
& docker info *> $null; if ($LASTEXITCODE) { throw 'Docker Desktop is not running.' }
$qdrant = (& docker ps -a --filter 'name=^/unified-ai-qdrant$' --format '{{.Names}}') -contains 'unified-ai-qdrant'
if (-not $qdrant) { & docker run -d --name unified-ai-qdrant --restart unless-stopped -p 6333:6333 -v unified-ai-qdrant:/qdrant/storage qdrant/qdrant | Out-Null; if ($LASTEXITCODE) { throw 'Could not start Qdrant container.' }; $started += @{ kind='docker'; name='unified-ai-qdrant' }; Save-StartedProcesses }
elseif ((& docker inspect -f '{{.State.Running}}' unified-ai-qdrant) -ne 'true') { & docker start unified-ai-qdrant | Out-Null; if ($LASTEXITCODE) { throw 'Could not restart the existing Qdrant container.' }; $started += @{ kind='docker'; name='unified-ai-qdrant' }; Save-StartedProcesses }
Wait-Port 6333 'Qdrant'
if (-not (Test-Port 11434)) {
    $ollama = Get-Command ollama -ErrorAction SilentlyContinue
    if (-not $ollama) { throw 'Ollama is not installed. Run .\install.ps1.' }
    $p = Start-Process -FilePath $ollama.Source -ArgumentList 'serve' -WorkingDirectory $root -WindowStyle Hidden -PassThru -RedirectStandardOutput (Join-Path $stateDir 'ollama.out.log') -RedirectStandardError (Join-Path $stateDir 'ollama.err.log')
    $started += @{ kind='process'; pid=$p.Id; name='ollama'; command='ollama serve' }; Save-StartedProcesses
}
Wait-Port 11434 'Ollama'
if (-not $ServicesOnly) {
    if (-not (Test-Path '.venv\Scripts\python.exe')) { throw 'Missing .venv. Run .\install.ps1.' }
    $pythonExe = Join-Path $root '.venv\Scripts\python.exe'
    $specs = @(
        @{
            name = 'backend'
            port = 8000
            cwd = Join-Path $root 'backend'
            arguments = @('-m', 'uvicorn', 'main:app', '--host', '127.0.0.1', '--port', '8000')
        },
        @{
            name = 'frontend'
            port = 8501
            cwd = Join-Path $root 'frontend'
            arguments = @('-m', 'streamlit', 'run', 'streamlit_app.py', '--server.address', '127.0.0.1', '--server.port', '8501')
        }
    )
    foreach ($spec in $specs) {
        if (-not (Test-Port $spec.port)) {
            $commandLine = ($spec.arguments -join ' ')
            $stdout = Join-Path $stateDir "$($spec.name).out.log"
            $stderr = Join-Path $stateDir "$($spec.name).err.log"
            $previousHeadless = $env:STREAMLIT_SERVER_HEADLESS
            if ($spec.name -eq 'frontend') {
                # Suppress Streamlit's first-run email prompt so the hidden
                # launcher can start the server non-interactively on Windows.
                $env:STREAMLIT_SERVER_HEADLESS = 'true'
            }
            try {
                $p = Start-Process -FilePath $pythonExe -ArgumentList $spec.arguments -WorkingDirectory $spec.cwd -WindowStyle Hidden -PassThru -RedirectStandardOutput $stdout -RedirectStandardError $stderr
            }
            finally {
                if ($null -eq $previousHeadless) {
                    Remove-Item Env:STREAMLIT_SERVER_HEADLESS -ErrorAction SilentlyContinue
                }
                else {
                    $env:STREAMLIT_SERVER_HEADLESS = $previousHeadless
                }
            }
            if (-not $p -or $p.Id -le 0) { throw "Could not create the $($spec.name) process." }
            $started += @{ kind='process'; pid=$p.Id; name=$spec.name; command=$commandLine }
            Save-StartedProcesses
            Wait-Port $spec.port $spec.name
            $child = Get-Process -Id $p.Id -ErrorAction SilentlyContinue
            if (-not $child) { throw "$($spec.name) exited immediately after its port became ready." }
        }
    }
}
Save-StartedProcesses
Write-Host 'Qdrant and Ollama are ready.'
if (-not $ServicesOnly) { Write-Host 'Backend: http://127.0.0.1:8000  Frontend: http://127.0.0.1:8501' }
