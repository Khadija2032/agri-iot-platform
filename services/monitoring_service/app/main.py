from contextlib import asynccontextmanager
from datetime import datetime, timezone, timedelta
import json
import logging
from fastapi import FastAPI, HTTPException, Query
from .config import settings
from .database import initialize, connect
from .mqtt_client import MonitoringMqttConsumer

logging.basicConfig(level=logging.INFO)
consumer = None

def _availability(last_seen_at: str, reported_status: str | None = None) -> str:
    if reported_status and reported_status.lower() == "offline":
        return "offline"
    try:
        seen = datetime.fromisoformat(last_seen_at.replace("Z", "+00:00"))
        if seen.tzinfo is None:
            seen = seen.replace(tzinfo=timezone.utc)
        age = (datetime.now(timezone.utc) - seen).total_seconds()
        return "online" if age <= settings.offline_after_seconds else "offline"
    except (ValueError, TypeError):
        return "unknown"

@asynccontextmanager
async def lifespan(app: FastAPI):
    global consumer
    initialize(settings.db_path)
    consumer = MonitoringMqttConsumer(settings.db_path)
    consumer.start()
    yield
    consumer.stop()

app = FastAPI(
    title="Agri IoT — Monitoring Service",
    version="1.0.0",
    description="Surveillance indépendante et historique des équipements.",
    lifespan=lifespan,
)

@app.get("/health")
def health():
    try:
        with connect(settings.db_path) as conn:
            conn.execute("SELECT 1").fetchone()
        mqtt_status = (
            "disabled"
            if not settings.mqtt_enabled
            else ("connected" if consumer and consumer.client and consumer.client.is_connected() else "disconnected")
        )
        result = {
            "status": "ok" if mqtt_status in ("disabled", "connected") else "degraded",
            "service": "monitoring-service",
            "database": "connected",
            "mqtt": mqtt_status,
        }
        if result["status"] == "degraded":
            raise HTTPException(status_code=503, detail=result)
        return result
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(
            status_code=503,
            detail={"status": "degraded", "service": "monitoring-service", "database": "disconnected"},
        ) from exc

@app.get("/api/v1/monitoring/summary")
def summary():
    with connect(settings.db_path) as conn:
        rows = conn.execute(
            "SELECT device_id, reported_status, last_seen_at FROM device_status"
        ).fetchall()
    counts = {"online": 0, "offline": 0, "unknown": 0}
    for row in rows:
        counts[_availability(row["last_seen_at"], row["reported_status"])] += 1
    return {"total_devices": len(rows), **counts}

@app.get("/api/v1/monitoring/devices")
def list_devices():
    with connect(settings.db_path) as conn:
        rows = conn.execute("""
            SELECT device_id, reported_status, last_seen_at, last_event_type
            FROM device_status ORDER BY device_id
        """).fetchall()
    return [{
        "device_id": r["device_id"],
        "reported_status": r["reported_status"],
        "availability": _availability(r["last_seen_at"], r["reported_status"]),
        "last_seen_at": r["last_seen_at"],
        "last_event_type": r["last_event_type"],
    } for r in rows]

@app.get("/api/v1/monitoring/devices/{device_id}")
def get_device(device_id: str):
    with connect(settings.db_path) as conn:
        row = conn.execute("""
            SELECT device_id, reported_status, last_seen_at, last_event_type
            FROM device_status WHERE device_id = ?
        """, (device_id,)).fetchone()
    if row is None:
        raise HTTPException(status_code=404, detail="Équipement non trouvé")
    return {
        "device_id": row["device_id"],
        "reported_status": row["reported_status"],
        "availability": _availability(row["last_seen_at"], row["reported_status"]),
        "last_seen_at": row["last_seen_at"],
        "last_event_type": row["last_event_type"],
    }

@app.get("/api/v1/monitoring/devices/{device_id}/history")
def device_history(device_id: str, limit: int = Query(50, ge=1, le=500)):
    with connect(settings.db_path) as conn:
        rows = conn.execute("""
            SELECT id, event_id, device_id, event_type, reported_status, observed_at, payload
            FROM monitoring_history WHERE device_id = ?
            ORDER BY observed_at DESC, id DESC LIMIT ?
        """, (device_id, limit)).fetchall()
    return [{
        "id": r["id"], "event_id": r["event_id"], "device_id": r["device_id"],
        "event_type": r["event_type"], "reported_status": r["reported_status"],
        "observed_at": r["observed_at"], "payload": json.loads(r["payload"])
    } for r in rows]
