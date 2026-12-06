import json
from datetime import datetime, timezone
from uuid import uuid4
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from .models import Alert, ProcessedEvent, OutboxEvent

ALLOWED_TYPES = {"HIGH_TEMPERATURE", "LOW_SOIL_MOISTURE", "HIGH_AIR_HUMIDITY"}
ALLOWED_SEVERITIES = {"WARNING", "CRITICAL"}

def _utcnow():
    return datetime.now(timezone.utc)

def _validate_payload(payload: dict) -> list[dict]:
    required = {"measurement_id", "device_id", "severity", "anomalies"}
    missing = required - payload.keys()
    if missing:
        raise ValueError(f"Champs manquants: {', '.join(sorted(missing))}")
    if not isinstance(payload["anomalies"], list):
        raise ValueError("anomalies doit être une liste")
    if payload["severity"] not in ALLOWED_SEVERITIES:
        raise ValueError("severity invalide")
    result = []
    for item in payload["anomalies"]:
        if not isinstance(item, dict):
            raise ValueError("Chaque anomalie doit être un objet")
        alert_type = item.get("type")
        severity = item.get("severity", payload["severity"])
        message = item.get("message")
        if alert_type not in ALLOWED_TYPES:
            raise ValueError(f"Type d'anomalie non supporté: {alert_type}")
        if severity not in ALLOWED_SEVERITIES or not message:
            raise ValueError("severity ou message d'anomalie invalide")
        result.append({**item, "severity": severity, "message": str(message)})
    return result

def process_anomaly_event(db: Session, event: dict) -> list[Alert]:
    """Idempotent processing: one event is handled once; one alert per measurement/type."""
    event_id = event.get("event_id")
    payload = event.get("payload")
    if not event_id or not isinstance(payload, dict):
        raise ValueError("Enveloppe événement invalide: event_id et payload requis")
    anomalies = _validate_payload(payload)

    if db.scalar(select(ProcessedEvent).where(ProcessedEvent.event_id == event_id)):
        return []

    created = []
    for anomaly in anomalies:
        measurement_id = str(payload["measurement_id"])
        alert_type = anomaly["type"]
        existing = db.scalar(select(Alert).where(
            Alert.source_measurement_id == measurement_id,
            Alert.alert_type == alert_type,
        ))
        if existing:
            continue

        alert = Alert(
            alert_id=str(uuid4()),
            source_measurement_id=measurement_id,
            analysis_id=payload.get("analysis_id"),
            device_id=str(payload["device_id"]),
            alert_type=alert_type,
            severity=anomaly["severity"],
            message=anomaly["message"],
            status="NEW",
            created_at=_utcnow(),
        )
        db.add(alert)
        db.flush()
        outgoing = {
            "alert_id": alert.alert_id,
            "source_measurement_id": alert.source_measurement_id,
            "device_id": alert.device_id,
            "alert_type": alert.alert_type,
            "severity": alert.severity,
            "message": alert.message,
            "status": alert.status,
            "created_at": alert.created_at.isoformat(),
        }
        outgoing_event = {
            "event_id": str(uuid4()),
            "event_type": "alert.created.v1",
            "schema_version": "1.0",
            "occurred_at": _utcnow().isoformat(),
            "producer": "alert-service",
            "correlation_id": None,
            "payload": outgoing,
        }
        db.add(OutboxEvent(
            event_id=outgoing_event["event_id"],
            topic="agri/v1/alerts/created",
            payload=json.dumps(outgoing_event, ensure_ascii=False),
        ))
        created.append(alert)

    db.add(ProcessedEvent(event_id=event_id))
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        return []
    return created
