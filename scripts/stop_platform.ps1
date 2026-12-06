# Arret propre des microservices et du serveur dashboard (ports 8000..8005 et 8080)
$Root = Split-Path -Parent $PSScriptRoot
$ports = @(8000, 8001, 8002, 8003, 8004, 8005, 8080)
$stopped = 0

foreach ($port in $ports) {
    $conns = Get-NetTCPConnection -LocalPort $port -State Listen -ErrorAction SilentlyContinue
    foreach ($c in $conns) {
        try {
            $proc = Get-Process -Id $c.OwningProcess -ErrorAction SilentlyContinue
            if ($proc -and $proc.ProcessName -match "python|uvicorn") {
                Stop-Process -Id $proc.Id -Force
                Write-Host ("[ARRETE] Port {0} (PID {1})" -f $port, $proc.Id) -ForegroundColor Yellow
                $stopped++
            }
        } catch {
            Write-Host ("[INFO] Impossible d'arreter le PID {0} : {1}" -f $c.OwningProcess, $_.Exception.Message)
        }
    }
}

$pidFile = Join-Path $Root "data\platform_pids.json"
if (Test-Path $pidFile) {
    Remove-Item $pidFile -Force
}

if ($stopped -eq 0) {
    Write-Host "Aucun service Python actif sur les ports 8000..8005 / 8080."
} else {
    Write-Host "$stopped processus arrete(s)." -ForegroundColor Green
}
