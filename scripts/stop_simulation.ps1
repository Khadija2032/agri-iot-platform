# Arrete les simulateurs virtuels lances par start_simulation.ps1
$Root = Split-Path -Parent $PSScriptRoot
$pidFile = Join-Path $Root "data\simulation_pids.json"

if (-not (Test-Path $pidFile)) {
    Write-Host "Aucune simulation active enregistree."
    exit 0
}

$entries = Get-Content $pidFile -Raw | ConvertFrom-Json
$stopped = 0
foreach ($entry in @($entries)) {
    $proc = Get-Process -Id $entry.pid -ErrorAction SilentlyContinue
    if ($proc) {
        Stop-Process -Id $proc.Id -Force
        Write-Host ("[SIMULATION ARRETEE] {0} (PID {1})" -f $entry.device_id, $proc.Id) -ForegroundColor Yellow
        $stopped++
    }
}

Remove-Item $pidFile -Force
Write-Host "$stopped simulateur(s) arrete(s)." -ForegroundColor Green
