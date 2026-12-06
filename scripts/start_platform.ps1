# Demarrage complet de la plateforme Agri IoT (Mosquitto + 6 services + Dashboard)
$ErrorActionPreference = "Stop"

$Root = Split-Path -Parent $PSScriptRoot
$Python = Join-Path $Root ".venv\Scripts\python.exe"
if (-not (Test-Path $Python)) {
    throw "Environnement virtuel introuvable : $Python"
}

$LogDir = Join-Path $Root "data\logs"
New-Item -ItemType Directory -Force $LogDir | Out-Null

Write-Host "1/3 Demarrage du broker MQTT Mosquitto..." -ForegroundColor Cyan
Push-Location $Root
try {
    docker compose up -d | Out-Null
} finally {
    Pop-Location
}

$services = @(
    @{ Name = "device-service";     Port = 8001; Args = @("-m","uvicorn","services.device_service.app.main:app","--host","127.0.0.1","--port","8001") },
    @{ Name = "ingestion-service";  Port = 8002; Args = @("-m","uvicorn","services.ingestion_service.app.main:app","--host","127.0.0.1","--port","8002") },
    @{ Name = "analysis-service";   Port = 8003; Args = @("-m","uvicorn","services.analysis_service.app.main:app","--host","127.0.0.1","--port","8003") },
    @{ Name = "alert-service";      Port = 8004; Args = @("-m","uvicorn","services.alert_service.app.main:app","--host","127.0.0.1","--port","8004") },
    @{ Name = "monitoring-service"; Port = 8005; Args = @("-m","uvicorn","services.monitoring_service.app.main:app","--host","127.0.0.1","--port","8005") },
    @{ Name = "api-gateway";        Port = 8000; Args = @("-m","uvicorn","app.main:app","--app-dir",(Join-Path $Root "services\api_gateway"),"--host","127.0.0.1","--port","8000") },
    @{ Name = "dashboard-http";     Port = 8080; Args = @("-m","http.server","8080","--bind","127.0.0.1","--directory",(Join-Path $Root "dashboard")) }
)

Write-Host "2/3 Lancement des microservices et du dashboard..." -ForegroundColor Cyan
$pids = @()
foreach ($svc in $services) {
    $busy = Get-NetTCPConnection -LocalPort $svc.Port -State Listen -ErrorAction SilentlyContinue
    if ($busy) {
        Write-Host ("  [DEJA ACTIF] {0} sur le port {1}" -f $svc.Name, $svc.Port) -ForegroundColor Yellow
        continue
    }
    $outLog = Join-Path $LogDir "$($svc.Name).out.log"
    $errLog = Join-Path $LogDir "$($svc.Name).err.log"
    $proc = Start-Process -FilePath $Python -ArgumentList $svc.Args -WorkingDirectory $Root -WindowStyle Hidden -RedirectStandardOutput $outLog -RedirectStandardError $errLog -PassThru
    $pids += [PSCustomObject]@{ name = $svc.Name; port = $svc.Port; pid = $proc.Id }
    Write-Host ("  [DEMARRE]    {0} (port {1}, PID {2})" -f $svc.Name, $svc.Port, $proc.Id) -ForegroundColor Green
}

if ($pids.Count -gt 0) {
    $pids | ConvertTo-Json | Set-Content -Encoding utf8 (Join-Path $Root "data\platform_pids.json")
}

Write-Host "`n3/3 Plateforme prete !" -ForegroundColor Green
Write-Host "  Dashboard   : http://127.0.0.1:8080"
Write-Host "  API Gateway : http://127.0.0.1:8000/docs"
Write-Host "  Logs        : $LogDir"
Write-Host "  Arret       : .\scripts\stop_platform.ps1"
