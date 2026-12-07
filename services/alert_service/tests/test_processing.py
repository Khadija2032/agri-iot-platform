import json
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker
from services.alert_service.app.database import Base
from services.alert_service.app.models import Alert, OutboxEvent, ProcessedEvent
from services.alert_service.app.processing import process_anomaly_event

def make_db(tmp_path):
    engine = create_engine(f"sqlite:///{(tmp_path / 'processing.db').as_posix()}")
    Base.metadata.create_all(engine)
    return sessionmaker(bind=engine)()

def sample_event():
    return {
        "event_id": "evt-001",
        "event_type": "anomaly.detected.v1",
        "occurred_at": "2026-12-03T10:00:00+00:00",
        "payload": {
            "analysis_id": "ana-001",
            "measurement_id": "mes-001",
            "device_id": "SIM_ZONE_01",
            "severity": "CRITICAL",
            "anomalies": [{
                "type": "HIGH_TEMPERATURE",
                "field": "temperature",
                "value": 42,
                "severity": "CRITICAL",
                "message": "Température trop élevée",
            }],
        },
    }

def test_process_creates_alert_and_outbox(tmp_path):
    db = make_db(tmp_path)
    created = process_anomaly_event(db, sample_event())
    assert len(created) == 1
    assert db.scalar(select(Alert)).alert_type == "HIGH_TEMPERATURE"
    assert db.scalar(select(OutboxEvent)) is not None
    db.close()

def test_duplicate_event_is_idempotent(tmp_path):
    db = make_db(tmp_path)
    event = sample_event()
    process_anomaly_event(db, event)
    process_anomaly_event(db, event)
    assert len(db.scalars(select(Alert)).all()) == 1
    assert len(db.scalars(select(ProcessedEvent)).all()) == 1
    db.close()

def test_invalid_event_is_rejected(tmp_path):
    db = make_db(tmp_path)
    event = sample_event()
    event["payload"]["severity"] = "UNKNOWN"
    try:
        process_anomaly_event(db, event)
        assert False, "ValueError attendue"
    except ValueError:
        pass
    db.close()

def test_mqtt_worker_acks_only_after_commit(tmp_path, monkeypatch):
    from types import SimpleNamespace
    from sqlalchemy.exc import OperationalError
    from services.alert_service.app import mqtt_client

    engine = create_engine(f"sqlite:///{(tmp_path / 'worker.db').as_posix()}")
    Base.metadata.create_all(engine)
    monkeypatch.setattr(mqtt_client, "SessionLocal", sessionmaker(bind=engine))

    worker = mqtt_client.AlertMqttWorker()
    acked = []
    fake_client = SimpleNamespace(ack=lambda mid, qos: acked.append((mid, qos)))

    # 1. Succes -> message acquitte
    msg_ok = SimpleNamespace(
        mid=10, qos=1, topic="agri/v1/anomalies/detected",
        payload=json.dumps(sample_event()).encode("utf-8"),
    )
    worker._on_message(fake_client, None, msg_ok)
    assert acked == [(10, 1)]

    # 2. Erreur DB -> message NON acquitte (redelivrance QoS 1)
    def fail_db(*args, **kwargs):
        raise OperationalError("SELECT 1", {}, Exception("db locked"))

    monkeypatch.setattr(mqtt_client, "process_anomaly_event", fail_db)
    msg_err = SimpleNamespace(
        mid=11, qos=1, topic="agri/v1/anomalies/detected",
        payload=json.dumps(sample_event()).encode("utf-8"),
    )
    worker._on_message(fake_client, None, msg_err)
    assert acked == [(10, 1)]

    # 3. Payload invalide -> message acquitte pour eviter poison-message loop
    msg_bad = SimpleNamespace(
        mid=12, qos=1, topic="agri/v1/anomalies/detected",
        payload=b"{invalid json",
    )
    worker._on_message(fake_client, None, msg_bad)
    assert acked == [(10, 1), (12, 1)]
