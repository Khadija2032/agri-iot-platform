# Verification de la plateforme Agri IoT
# A lancer depuis la racine du projet, environnement .venv active,
# avec Mosquitto et les 6 services deja demarres.

$script:echecs = 0

function Resultat($nom, $ok, $detail) {
    if ($ok) {
        Write-Host "[OK]    $nom $detail" -ForegroundColor Green
    } else {
        Write-Host "[ECHEC] $nom $detail" -ForegroundColor Red
        $script:echecs++
    }
}

function TestSante($nom, $url) {
    try {
        $r = Invoke-RestMethod $url -TimeoutSec 5
        $ok = ($r.status -eq "ok")
        $infos = @()
        foreach ($champ in "database", "mqtt") {
            if ($r.$champ) {
                $infos += "$champ=$($r.$champ)"
                if ($r.$champ -ne "connected") { $ok = $false }
            }
        }
        Resultat $nom $ok ($infos -join " ")
    } catch {
        Resultat $nom $false $_.Exception.Message
    }
}

# Reessaie pendant 15 secondes, le traitement MQTT etant asynchrone
function Attendre($nom, $url, $minimum) {
    $nombre = 0
    $erreur = ""
    for ($i = 0; $i -lt 15; $i++) {
        try {
            $r = Invoke-RestMethod $url -TimeoutSec 5
            $nombre = @($r).Count
            if ($nombre -ge $minimum) { break }
        } catch {
            $erreur = $_.Exception.Message
        }
        Start-Sleep -Seconds 1
    }
    Resultat $nom ($nombre -ge $minimum) "($nombre trouve(s), attendu >= $minimum) $erreur"
}

Write-Host "`n--- 1. Broker MQTT ---"
$port = Test-NetConnection 127.0.0.1 -Port 1883 -InformationLevel Quiet -WarningAction SilentlyContinue
Resultat "Mosquitto (1883)" $port ""

Write-Host "`n--- 2. Sante directe des services ---"
TestSante "API Gateway (8000)" "http://127.0.0.1:8000/health"
TestSante "Device      (8001)" "http://127.0.0.1:8001/health"
TestSante "Ingestion   (8002)" "http://127.0.0.1:8002/health"
TestSante "Analysis    (8003)" "http://127.0.0.1:8003/health"
TestSante "Alert       (8004)" "http://127.0.0.1:8004/health"
TestSante "Monitoring  (8005)" "http://127.0.0.1:8005/health"

Write-Host "`n--- 3. Sante via la Gateway ---"
$gw = "http://127.0.0.1:8000/api/v1"
foreach ($s in "devices", "ingestion", "analysis", "alerts", "monitoring") {
    TestSante "Gateway -> $s" "$gw/$s/health"
}

Write-Host "`n--- 4. Bout en bout ---"
$id = "CHECK_" + (Get-Date -Format "yyyyMMddHHmmss")
$body = @{ device_id = $id; name = "Test verification"; zone = "Test" } | ConvertTo-Json

try {
    $null = Invoke-RestMethod -Method Post -Uri "$gw/devices/api/v1/devices" -ContentType "application/json" -Body $body
    Resultat "Creation equipement" $true $id
} catch {
    Resultat "Creation equipement" $false $_.Exception.Message
}

$Root = Split-Path -Parent $PSScriptRoot
$VenvPython = Join-Path $Root ".venv\Scripts\python.exe"
$PythonExe = if (Test-Path $VenvPython) { $VenvPython } else { "python" }
$PublishScript = Join-Path $Root "simulator\publish_mqtt_sample.py"
$pubOk = $false
try {
    & $PythonExe $PublishScript --device-id $id --temperature 46 --air-humidity 97 --soil-moisture 8 | Out-Null
    $pubOk = ($LASTEXITCODE -eq 0)
} catch {
    $pubOk = $false
}
Resultat "Publication mesure anormale" $pubOk ""

Attendre "Ingestion : mesure stockee" "$gw/ingestion/api/v1/measurements?device_id=$id" 1
Attendre "Analysis  : analyse produite" "$gw/analysis/api/v1/analyses?device_id=$id" 1
Attendre "Alert     : alertes creees" "$gw/alerts?device_id=$id" 1
Attendre "Monitoring: equipement suivi" "$gw/monitoring/api/v1/monitoring/devices/$id" 1

# Desactive l'equipement de test (suppression logique)
try {
    $null = Invoke-RestMethod -Method Delete -Uri "$gw/devices/api/v1/devices/$id"
} catch {
    Write-Host "Equipement de test non desactive : $id"
}

Write-Host ""
if ($script:echecs -eq 0) {
    Write-Host "RESULTAT : toutes les verifications ont reussi." -ForegroundColor Green
} else {
    Write-Host "RESULTAT : $script:echecs verification(s) en echec." -ForegroundColor Red
}
