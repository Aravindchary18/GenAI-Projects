$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $MyInvocation.MyCommand.Path
$pidFile = Join-Path $root '.run\processes.json'
if (-not (Test-Path $pidFile)) { Write-Host 'No project-started process record found.'; exit 0 }
$items = Get-Content $pidFile -Raw | ConvertFrom-Json
foreach ($item in @($items)) {
    if ($item.kind -eq 'process') {
        $p = Get-CimInstance Win32_Process -Filter "ProcessId = $([int]$item.pid)" -ErrorAction SilentlyContinue
        if ($p -and $p.CommandLine -like "*$($item.command)*") { Stop-Process -Id ([int]$item.pid) -Force }
    } elseif ($item.kind -eq 'docker' -and $item.name -eq 'unified-ai-qdrant') {
        & docker stop unified-ai-qdrant | Out-Null
    }
}
Remove-Item -LiteralPath $pidFile -Force
Write-Host 'Stopped only processes recorded as started by Unified AI. Persistent Qdrant data is retained.'
