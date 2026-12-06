# Demarre la simulation virtuelle des 4 zones simultanement (en arriere-plan).
# Prerequis : .\scripts\start_platform.ps1 deja lance.
$ErrorActionPreference = "Stop"

$Root = Split-Path -Parent $PSScriptRoot
$Python = Join-Path $Root ".venv\Scripts\python.exe"
$pidFile = Join-Path $Root "data\simulation_pids.json"

if (Test-Path $pidFile) {
    & (Join-Path $PSScriptRoot "stop_simulation.ps1") | Out-Null
}

$launcher = @"
import json, subprocess, sys
from pathlib import Path

root = Path(r"$Root")
log_dir = root / "data" / "logs"
log_dir.mkdir(parents=True, exist_ok=True)

sensors = [
    ("Z1-TOMATES-01",   "Capteur Serre Tomates", "Zone 1 \u00b7 Serre Tomates", "normal", "4"),
    ("Z2-FRAISES-01",   "Capteur Serre Fraises", "Zone 2 \u00b7 Serre Fraises", "mixed",  "4"),
    ("Z3-PEPINIERE-01", "Capteur P\u00e9pini\u00e8re", "Zone 3 \u00b7 P\u00e9pini\u00e8re", "normal", "5"),
    ("Z4-CHAMPS-01",    "Capteur Plein Champ",   "Zone 4 \u00b7 Plein Champ",   "mixed",  "5"),
]

flags = getattr(subprocess, "CREATE_NO_WINDOW", 0) | getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)
pids = []

for dev_id, name, zone, scenario, interval in sensors:
    out_f = open(log_dir / f"sim_{dev_id}.out.log", "w", encoding="utf-8")
    err_f = open(log_dir / f"sim_{dev_id}.err.log", "w", encoding="utf-8")
    proc = subprocess.Popen(
        [
            sys.executable, "-m", "simulator.device_simulator",
            "--device-id", dev_id,
            "--name", name,
            "--zone", zone,
            "--scenario", scenario,
            "--interval", interval,
        ],
        cwd=str(root),
        stdout=out_f,
        stderr=err_f,
        creationflags=flags,
    )
    pids.append({"device_id": dev_id, "zone": zone, "pid": proc.pid})
    print(f"[SIMULATION DEMARREE] {dev_id} | {zone} | scenario={scenario} | PID={proc.pid}")

(root / "data" / "simulation_pids.json").write_text(json.dumps(pids, indent=2), encoding="utf-8")
"@

$launcher | & $Python -
Write-Host "`nLes 4 capteurs publient maintenant en direct sur MQTT." -ForegroundColor Cyan
Write-Host "Ouvrez http://127.0.0.1:8080 (Ctrl+F5) pour voir EN LIGNE = 4."
Write-Host "Pour arreter la simulation : .\scripts\stop_simulation.ps1"
