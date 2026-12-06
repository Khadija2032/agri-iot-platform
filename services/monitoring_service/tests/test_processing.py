import json
from services.monitoring_service.app.database import initialize, connect
from services.monitoring_service.app.processing import process_event, normalize_event

def test_normalize_status_event():
    event = normalize_event(
        {"event_id": "evt-1", "event_type": "device.status.changed",
         "occurred_at": "2026-12-03T10:00:00+00:00",
         "payload": {"device_id": "SENSOR-01", "status": "online"}},
        "agri/devices/SENSOR-01/status"
    )
    assert event["device_id"] == "SENSOR-01"
    assert event["reported_status"] == "online"

def test_process_event_persists_current_state_and_history(tmp_path):
    db = str(tmp_path / "monitoring.db")
    initialize(db)
    result = process_event(db, {
        "event_id": "evt-2", "event_type": "measurement.created",
        "payload": {"device_id": "SENSOR-02", "temperature": 24.5}
    })
    assert result["accepted"] is True
    with connect(db) as conn:
        current = conn.execute("SELECT * FROM device_status").fetchone()
        history = conn.execute("SELECT * FROM monitoring_history").fetchall()
    assert current["device_id"] == "SENSOR-02"
    assert len(history) == 1

def test_duplicate_event_is_idempotent(tmp_path):
    db = str(tmp_path / "monitoring.db")
    initialize(db)
    event = {"event_id": "evt-3", "payload": {"device_id": "SENSOR-03"}}
    assert process_event(db, event)["duplicate"] is False
    assert process_event(db, event)["duplicate"] is True
    with connect(db) as conn:
        assert conn.execute("SELECT COUNT(*) FROM monitoring_history").fetchone()[0] == 1

def test_missing_device_id_is_rejected():
    import pytest
    with pytest.raises(ValueError):
        normalize_event({"payload": {"temperature": 20}}, "agri/measurements/created")
