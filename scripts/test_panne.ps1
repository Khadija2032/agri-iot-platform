# Scenario de panne et de reprise (Docker Compose)
# Prouve :
# 1) L'isolation de panne HTTP (502 Bad Gateway sur /api/v1/alerts quand alert-service est arrete)
# 2) La continuite de service (Device, Ingestion, Analysis et Monitoring continuent sans erreur)
# 3) Le rattrapage sans perte ni doublon au redemarrage (MQTT clean_session=False + QoS 1 + idempotence)
$ErrorActionPreference = "Stop"

$Root = Split-Path -Parent $PSScriptRoot
$VenvPython = Join-Path $Root ".venv\Scripts\python.exe"
$PythonExe = if (Test-Path $VenvPython) { $VenvPython } else { "python" }
$PublishScript = Join-Path $Root "simulator\publish_mqtt_sample.py"
$OutDir = Join-Path $Root "docs\experiments"
New-Item -ItemType Directory -Force $OutDir | Out-Null

$gw = "http://127.0.0.1:8000/api/v1"
$devId = "CHECK_PANNE_" + (Get-Date -Format "yyyyMMddHHmmss")
$report = New-Object System.Collections.Generic.List[string]

function Get-ApiCount($url) {
    $raw = (Invoke-WebRequest -UseBasicParsing $url -TimeoutSec 5).Content
    $trimmed = $raw.Trim()
    if ($trimmed -eq "[]" -or [string]::IsNullOrWhiteSpace($trimmed)) { return 0 }
    $parsed = $trimmed | ConvertFrom-Json
    return @($parsed).Count
}

function LogStep($msg) {
    $line = "[{0}] {1}" -f (Get-Date -Format "HH:mm:ss"), $msg
    Write-Host $line
    $script:report.Add($line)
}

LogStep "=== ETAPE 1 : Etat nominal initial ==="
$healthAlerts = Invoke-RestMethod "$gw/alerts/health" -TimeoutSec 5
LogStep "Alert Service (via Gateway) : status=$($healthAlerts.status)"

$body = @{ device_id = $devId; name = "Capteur Test Panne"; zone = "Zone Panne" } | ConvertTo-Json
$null = Invoke-RestMethod -Method Post -Uri "$gw/devices/api/v1/devices" -ContentType "application/json" -Body $body
LogStep "Equipement de test cree : $devId"

LogStep "=== ETAPE 2 : Injection de panne (arret de agri_alert_service) ==="
Push-Location $Root
try {
    docker compose stop alert-service | Out-Null
} finally {
    Pop-Location
}
LogStep "Conteneur agri_alert_service arrete."

LogStep "=== ETAPE 3 : Verification du comportement en mode degrade ==="
$gatewayStatus = 0
$gatewayDetail = ""
try {
    $null = Invoke-WebRequest -UseBasicParsing "$gw/alerts" -TimeoutSec 15
} catch {
    $resp = $_.Exception.Response
    if ($resp) {
        $gatewayStatus = [int]$resp.StatusCode
        $reader = New-Object System.IO.StreamReader($resp.GetResponseStream())
        $gatewayDetail = $reader.ReadToEnd()
    }
}
LogStep "Appel GET /api/v1/alerts pendant la panne -> HTTP $gatewayStatus | $gatewayDetail"

# Publier 3 mesures critiques pendant que alert-service est arrete
for ($i = 1; $i -le 3; $i++) {
    & $PythonExe $PublishScript --device-id $devId --temperature 46 --air-humidity 97 --soil-moisture 8 | Out-Null
    Start-Sleep -Milliseconds 300
}
LogStep "3 mesures critiques publiees sur MQTT pendant la panne."

# Attendre Ingestion & Analysis
$ingCount = 0
$anaCount = 0
for ($t = 0; $t -lt 20; $t++) {
    $ingCount = Get-ApiCount "$gw/ingestion/api/v1/measurements?device_id=$devId"
    $anaCount = Get-ApiCount "$gw/analysis/api/v1/analyses?device_id=$devId"
    if ($ingCount -ge 3 -and $anaCount -ge 3) { break }
    Start-Sleep -Seconds 1
}
$monState = Invoke-RestMethod "$gw/monitoring/api/v1/monitoring/devices/$devId"
LogStep "Continuite pendant la panne : Ingestion=$ingCount/3 | Analysis=$anaCount/3 | Monitoring=$($monState.availability)"

LogStep "=== ETAPE 4 : Reprise du service et rattrapage MQTT ==="
$tRestart = Get-Date
Push-Location $Root
try {
    docker compose start alert-service | Out-Null
} finally {
    Pop-Location
}

$recoveredHealth = $false
for ($t = 0; $t -lt 20; $t++) {
    try {
        $h = Invoke-RestMethod "$gw/alerts/health" -TimeoutSec 2
        if ($h.status -eq "ok") { $recoveredHealth = $true; break }
    } catch {}
    Start-Sleep -Milliseconds 500
}
$restartSeconds = [math]::Round(((Get-Date) - $tRestart).TotalSeconds, 2)
LogStep "Alert Service redemarre et sain en $restartSeconds s (healthy=$recoveredHealth)."

# Attendre la livraison des messages retenus par Mosquitto (3 mesures * 3 anomalies = 9 alertes)
$alertCount = 0
for ($t = 0; $t -lt 20; $t++) {
    $alertCount = Get-ApiCount "$gw/alerts?device_id=$devId"
    if ($alertCount -ge 9) { break }
    Start-Sleep -Seconds 1
}
LogStep "Alertes recuperees automatiquement apres reprise : $alertCount / 9"

# Test d'idempotence : rejouer un evenement anomaly.detected.v1 avec le meme event_id
$dupTest = @"
import json, uuid, datetime, time, paho.mqtt.client as m
now = datetime.datetime.now(datetime.timezone.utc).isoformat()
evt = {
    "event_id": "panne-dup-check-$devId",
    "event_type": "anomaly.detected.v1",
    "schema_version": "1.0",
    "occurred_at": now,
    "producer": "analysis-service",
    "correlation_id": None,
    "payload": {
        "analysis_id": str(uuid.uuid4()),
        "measurement_id": "dup-meas-$devId",
        "device_id": "$devId",
        "severity": "CRITICAL",
        "anomalies": [{"type": "HIGH_TEMPERATURE", "field": "temperature", "value": 47.0, "severity": "CRITICAL", "message": "Test idempotence"}],
        "detected_at": now
    }
}
c = m.Client(m.CallbackAPIVersion.VERSION2)
c.connect("127.0.0.1", 1883)
c.loop_start()
for _ in range(2):
    c.publish("agri/v1/anomalies/detected", json.dumps(evt), qos=1).wait_for_publish()
    time.sleep(0.3)
c.loop_stop()
c.disconnect()
"@
$dupTest | & $PythonExe -
Start-Sleep -Seconds 2
$afterDupCount = Get-ApiCount "$gw/alerts?device_id=$devId"
LogStep "Apres 2 livraisons du meme event_id : total alertes = $afterDupCount (attendu 10 = 9 + 1 sans doublon)"

# Nettoyage de l'equipement de test
try {
    $null = Invoke-RestMethod -Method Delete -Uri "$gw/devices/api/v1/devices/$devId"
} catch {}

# Sauvegarder le rapport Markdown
$md = @(
    "# Rapport expérimental — Scénario de panne et tolérance aux fautes",
    "",
    "Date : ``$((Get-Date).ToUniversalTime().ToString('o'))``",
    "",
    "## Synthèse des résultats",
    "",
    "| Phase du scénario | Résultat observé | Statut |",
    "|---|---|---|",
    "| Coupure d'un microservice (``agri_alert_service``) | API Gateway renvoie ``HTTP $gatewayStatus`` sans bloquer | $(if ($gatewayStatus -eq 502) {'✅ OK'} else {'❌'}) |",
    "| Continuité des autres services pendant la panne | Ingestion=$ingCount/3, Analysis=$anaCount/3, Monitoring=$($monState.availability) | $(if ($ingCount -eq 3 -and $anaCount -eq 3) {'✅ OK'} else {'❌'}) |",
    "| Temps de reprise de ``alert-service`` | $restartSeconds s | $(if ($recoveredHealth) {'✅ OK'} else {'❌'}) |",
    "| Récupération des alertes manquées (session MQTT persistante) | $alertCount / 9 alertes créées après redémarrage | $(if ($alertCount -ge 9) {'✅ OK'} else {'❌'}) |",
    "| Test d'idempotence (double livraison même ``event_id``) | $afterDupCount / 10 alertes (zéro doublon) | $(if ($afterDupCount -eq 10) {'✅ OK'} else {'❌'}) |",
    "",
    "## Journal détaillé d'exécution",
    "",
    '```text'
) + $report + @('```')

$mdPath = Join-Path $OutDir "panne_report.md"
$md | Set-Content -Encoding utf8 $mdPath
Write-Host "`nRapport de panne sauvegarde dans : $mdPath" -ForegroundColor Green
