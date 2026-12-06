# Nettoie les anciens appareils de test (CHECK_*, PHASE*, TEST_MON_*) dans les 5 bases SQLite.
# Utiliser -All pour tout vider et repartir de zero avant une demonstration.
param(
    [switch]$All
)

$Root = Split-Path -Parent $PSScriptRoot
$Python = Join-Path $Root ".venv\Scripts\python.exe"

$script = @"
import sqlite3
from pathlib import Path

root = Path(r"$Root")
delete_all = $($All.IsPresent)

patterns = ("CHECK_%", "PHASE%", "TEST_MON_%", "SIM_ZONE_02")

def clean_db(rel_path, queries):
    db_path = root / rel_path
    if not db_path.exists():
        return
    conn = sqlite3.connect(db_path, timeout=10)
    try:
        for table in queries:
            if delete_all:
                conn.execute(f"DELETE FROM {table}")
            else:
                where = " OR ".join("device_id LIKE ?" for _ in patterns)
                conn.execute(f"DELETE FROM {table} WHERE {where}", patterns)
        conn.commit()
    finally:
        conn.close()

clean_db("data/device_service/devices.db", ["devices"])
clean_db("data/ingestion_service/measurements.db", ["measurements"])
clean_db("data/analysis_service/analysis.db", ["analysis_results"])
clean_db("data/alert_service/alerts.db", ["alerts"])
clean_db("data/monitoring_service/monitoring.db", ["device_status", "monitoring_history"])
print("Nettoyage termine.")
"@

$script | & $Python -
