from datetime import datetime, timezone

from fastapi.testclient import TestClient
from services.monitoring_service.app import main
from services.monitoring_service.app.processing import process_event

def test_monitoring_api(tmp_path, monkeypatch):
    db = str(tmp_path / "api.db")
    monkeypatch.setattr(main.settings, "db_path", db)
    monkeypatch.setattr(main.settings, "mqtt_enabled", False)
    with TestClient(main.app) as client:
        assert client.get("/health").status_code == 200
        now = datetime.now(timezone.utc).isoformat()
        process_event(db, {
            "event_id": "api-event-1",
            "event_type": "device.status.changed",
            "occurred_at": now,
            "payload": {"device_id": "API-SENSOR", "status": "online"}
        })
        process_event(db, {
            "event_id": "api-event-2",
            "event_type": "device.status.changed",
            "occurred_at": now,
            "payload": {"device_id": "OFFLINE-SENSOR", "status": "offline"}
        })
        devices = client.get("/api/v1/monitoring/devices")
        assert devices.status_code == 200
        devices_by_id = {device["device_id"]: device for device in devices.json()}
        assert devices_by_id["API-SENSOR"]["availability"] == "online"
        assert devices_by_id["OFFLINE-SENSOR"]["availability"] == "offline"
        summary = client.get("/api/v1/monitoring/summary")
        assert summary.json()["offline"] == 1
        history = client.get("/api/v1/monitoring/devices/API-SENSOR/history")
        assert history.status_code == 200
        assert len(history.json()) == 1
