import json
from pathlib import Path
from types import SimpleNamespace

import pytest
from jsonschema import Draft202012Validator, FormatChecker
from referencing import Registry, Resource
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from services.alert_service.app import mqtt_client as alert_mqtt
from services.alert_service.app.models import Alert, Base as AlertBase, OutboxEvent as AlertOutbox
from services.analysis_service.app import mqtt_client as analysis_mqtt
from services.analysis_service.app.models import (
    AnalysisResult,
    Base as AnalysisBase,
    OutboxEvent as AnalysisOutbox,
)
from services.ingestion_service.app import mqtt_client as ingestion_mqtt
from services.ingestion_service.app.models import (
    Base as IngestionBase,
    Measurement,
    OutboxEvent as IngestionOutbox,
)
from services.monitoring_service.app.mqtt_client import MonitoringMqttConsumer
from services.monitoring_service.app.database import connect, initialize
from services.monitoring_service.app.main import _availability
from simulator.mqtt_events import make_status_event, measurement_topic, status_topic


ROOT = Path(__file__).resolve().parents[2]
CONTRACTS = ROOT / "contracts"


class AckRecorder:
    def __init__(self):
        self.acknowledgements = []

    def ack(self, message_id, qos):
        self.acknowledgements.append((message_id, qos))


def _session_factory(base, request):
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    base.metadata.create_all(bind=engine)
    request.addfinalizer(engine.dispose)
    return engine, sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


def _schema_registry():
    registry = Registry()
    for path in CONTRACTS.rglob("*.json"):
        schema = json.loads(path.read_text(encoding="utf-8"))
        schema_id = schema.get("$id")
        if schema_id:
            registry = registry.with_resource(schema_id, Resource.from_contents(schema))
    return registry


def _validate_contract(schema_path: Path, event: dict, registry: Registry):
    schema = json.loads(schema_path.read_text(encoding="utf-8"))
    Draft202012Validator(
        schema,
        registry=registry,
        format_checker=FormatChecker(),
    ).validate(event)


@pytest.mark.parametrize(
    ("measurement_values", "expected_anomaly", "expected_alert_count"),
    [
        ({"temperature": 25, "air_humidity": 60, "soil_moisture": 45}, False, 0),
        ({"temperature": 46, "air_humidity": 97, "soil_moisture": 8}, True, 3),
    ],
)
def test_mqtt_callbacks_process_isolated_event_pipeline(
    tmp_path,
    monkeypatch,
    request,
    measurement_values,
    expected_anomaly,
    expected_alert_count,
):
    _, ingestion_sessions = _session_factory(IngestionBase, request)
    _, analysis_sessions = _session_factory(AnalysisBase, request)
    _, alert_sessions = _session_factory(AlertBase, request)
    monkeypatch.setattr(ingestion_mqtt, "SessionLocal", ingestion_sessions)
    monkeypatch.setattr(analysis_mqtt, "SessionLocal", analysis_sessions)
    monkeypatch.setattr(alert_mqtt, "SessionLocal", alert_sessions)

    device_id = "PIPELINE-SENSOR"
    measurement = {
        "device_id": device_id,
        **measurement_values,
    }
    measurement_message = SimpleNamespace(
        topic=measurement_topic(device_id),
        payload=json.dumps(measurement).encode("utf-8"),
        qos=1,
        mid=1,
    )

    ingestion_ack = AckRecorder()
    ingestion_mqtt.MqttIngestion().on_message(ingestion_ack, None, measurement_message)
    assert ingestion_ack.acknowledgements == [(1, 1)]
    with ingestion_sessions() as db:
        assert len(db.scalars(select(Measurement)).all()) == 1
        created_event = json.loads(db.scalar(select(IngestionOutbox)).event_json)
    assert created_event["event_type"] == "measurement.created"

    analysis_ack = AckRecorder()
    analysis_message = SimpleNamespace(
        topic="agri/v1/measurements/created",
        payload=json.dumps(created_event).encode("utf-8"),
        qos=1,
        mid=2,
    )
    analysis_mqtt.AnalysisMqttWorker()._on_message(
        analysis_ack,
        None,
        analysis_message,
    )
    assert analysis_ack.acknowledgements == [(2, 1)]
    with analysis_sessions() as db:
        analysis = db.scalar(select(AnalysisResult))
        assert analysis is not None
        assert analysis.has_anomaly is expected_anomaly
        analysis_events = db.scalars(select(AnalysisOutbox)).all()
    analyzed_event = next(
        json.loads(row.event_json)
        for row in analysis_events
        if row.topic == "agri/v1/measurements/analyzed"
    )
    _validate_contract(
        CONTRACTS / "events" / "measurement.analyzed.v1.schema.json",
        analyzed_event,
        _schema_registry(),
    )
    assert analyzed_event["event_type"] == "measurement.analyzed"
    assert analyzed_event["payload"]["is_anomaly"] is expected_anomaly

    anomaly_rows = [
        row for row in analysis_events
        if row.topic == "agri/v1/anomalies/detected"
    ]
    assert len(anomaly_rows) == int(expected_anomaly)
    if anomaly_rows:
        alert_ack = AckRecorder()
        alert_message = SimpleNamespace(
            topic="agri/v1/anomalies/detected",
            payload=anomaly_rows[0].event_json.encode("utf-8"),
            qos=1,
            mid=3,
        )
        alert_mqtt.AlertMqttWorker()._on_message(alert_ack, None, alert_message)

    with alert_sessions() as db:
        alerts = db.scalars(select(Alert)).all()
        alert_events = db.scalars(select(AlertOutbox)).all()
    assert len(alerts) == expected_alert_count
    assert len(alert_events) == expected_alert_count
    for row in alert_events:
        event = json.loads(row.payload)
        assert event["event_id"] == row.event_id
        _validate_contract(
            CONTRACTS / "events" / "alert.created.v1.schema.json",
            event,
            _schema_registry(),
        )

    monitoring_path = str(tmp_path / "monitoring.db")
    initialize(monitoring_path)
    monitoring = MonitoringMqttConsumer(monitoring_path)
    monitoring._on_message(
        None,
        None,
        SimpleNamespace(
            topic="agri/v1/measurements/created",
            payload=json.dumps(created_event).encode("utf-8"),
        ),
    )
    online_event = make_status_event(device_id, "ONLINE")
    _validate_contract(
        CONTRACTS / "events" / "device.status.changed.v1.schema.json",
        online_event,
        _schema_registry(),
    )
    monitoring._on_message(
        None,
        None,
        SimpleNamespace(
            topic=status_topic(device_id),
            payload=json.dumps(online_event).encode("utf-8"),
        ),
    )
    offline_event = make_status_event(device_id, "OFFLINE")
    monitoring._on_message(
        None,
        None,
        SimpleNamespace(
            topic=status_topic(device_id),
            payload=json.dumps(offline_event).encode("utf-8"),
        ),
    )
    with connect(monitoring_path) as connection:
        state = connection.execute(
            "SELECT reported_status, last_seen_at FROM device_status WHERE device_id = ?",
            (device_id,),
        ).fetchone()
    assert state["reported_status"] == "offline"
    assert _availability(state["last_seen_at"], state["reported_status"]) == "offline"

