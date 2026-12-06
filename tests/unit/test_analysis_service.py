import json
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from services.analysis_service.app.database import Base
from services.analysis_service.app.models import AnalysisResult, OutboxEvent, ProcessedEvent
from services.analysis_service.app.processing import process_measurement_event, InvalidEvent
from services.analysis_service.app.rules import analyze_measurement


def test_normal_measurement_has_no_anomaly():
    result = analyze_measurement({
        "temperature": 25,
        "air_humidity": 60,
        "soil_moisture": 45,
    })
    assert result["has_anomaly"] is False
    assert result["severity"] is None
    assert result["anomalies"] == []


def test_critical_temperature_and_soil_moisture():
    result = analyze_measurement({
        "temperature": 46,
        "air_humidity": 60,
        "soil_moisture": 8,
    })
    assert result["has_anomaly"] is True
    assert result["severity"] == "CRITICAL"
    assert len(result["anomalies"]) == 2


def test_warning_thresholds():
    result = analyze_measurement({
        "temperature": 41,
        "air_humidity": 96,
        "soil_moisture": 15,
    })
    assert result["has_anomaly"] is True
    assert result["severity"] == "WARNING"
    assert len(result["anomalies"]) == 3


def make_session():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    return sessionmaker(bind=engine, expire_on_commit=False)()


def sample_event(event_id="event-001", measurement_id="measurement-001"):
    return {
        "event_id": event_id,
        "event_type": "measurement.created",
        "schema_version": "1.0",
        "occurred_at": "2026-12-03T12:00:00+00:00",
        "producer": "ingestion-service",
        "correlation_id": "corr-001",
        "payload": {
            "measurement_id": measurement_id,
            "device_id": "SIM_ZONE_01",
            "temperature": 46,
            "air_humidity": 60,
            "soil_moisture": 8,
            "measured_at": "2026-12-03T11:59:00+00:00",
        },
    }


def test_process_event_persists_analysis_and_outbox():
    db = make_session()
    outcome = process_measurement_event(db, sample_event())
    assert outcome["status"] == "processed"
    assert outcome["has_anomaly"] is True
    assert db.scalar(select(AnalysisResult)) is not None
    assert len(db.scalars(select(OutboxEvent)).all()) == 2
    assert db.scalar(select(ProcessedEvent)) is not None
    db.close()


def test_duplicate_event_is_not_processed_twice():
    db = make_session()
    event = sample_event()
    first = process_measurement_event(db, event)
    second = process_measurement_event(db, event)
    assert first["status"] == "processed"
    assert second["status"] == "duplicate"
    assert len(db.scalars(select(AnalysisResult)).all()) == 1
    assert len(db.scalars(select(OutboxEvent)).all()) == 2
    db.close()


def test_invalid_event_is_rejected():
    db = make_session()
    try:
        process_measurement_event(db, {"event_id": "bad"})
        assert False, "InvalidEvent was expected"
    except InvalidEvent:
        pass
    db.close()
