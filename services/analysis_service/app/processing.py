import json
from datetime import datetime, timezone
from uuid import uuid4

from sqlalchemy import select
from sqlalchemy.orm import Session

from .models import AnalysisResult, OutboxEvent, ProcessedEvent
from .rules import analyze_measurement
from .config import (
    SERVICE_NAME,
    MEASUREMENT_ANALYZED_TOPIC,
    ANOMALY_DETECTED_TOPIC,
)


class InvalidEvent(ValueError):
    pass


def _validate_envelope(event: dict) -> dict:
    required = ("event_id", "event_type", "schema_version", "occurred_at", "producer", "payload")
    if not isinstance(event, dict):
        raise InvalidEvent("L'événement doit être un objet JSON.")
    missing = [key for key in required if key not in event]
    if missing:
        raise InvalidEvent(f"Champs d'enveloppe manquants : {', '.join(missing)}")
    if event["event_type"] != "measurement.created":
        raise InvalidEvent(f"Type d'événement non pris en charge : {event['event_type']}")
    if not isinstance(event["payload"], dict):
        raise InvalidEvent("Le champ payload doit être un objet JSON.")
    payload = event["payload"]
    if not payload.get("measurement_id") or not payload.get("device_id"):
        raise InvalidEvent("measurement_id et device_id sont obligatoires dans payload.")
    return payload


def _event_envelope(event_type: str, payload: dict, correlation_id: str | None = None) -> dict:
    return {
        "event_id": str(uuid4()),
        "event_type": event_type,
        "schema_version": "1.0",
        "occurred_at": datetime.now(timezone.utc).isoformat(),
        "producer": SERVICE_NAME,
        "correlation_id": correlation_id,
        "payload": payload,
    }


def process_measurement_event(db: Session, event: dict) -> dict:
    payload = _validate_envelope(event)
    event_id = str(event["event_id"])

    already_processed = db.scalar(
        select(ProcessedEvent).where(ProcessedEvent.event_id == event_id)
    )
    if already_processed:
        return {"status": "duplicate", "event_id": event_id}

    result = analyze_measurement(payload)
    analysis_id = str(uuid4())
    measured_at = payload.get("measured_at")

    analysis = AnalysisResult(
        analysis_id=analysis_id,
        measurement_id=str(payload["measurement_id"]),
        device_id=str(payload["device_id"]),
        temperature=payload.get("temperature"),
        air_humidity=payload.get("air_humidity"),
        soil_moisture=payload.get("soil_moisture"),
        measured_at=str(measured_at) if measured_at is not None else None,
        analyzed_at=datetime.now(timezone.utc),
        has_anomaly=result["has_anomaly"],
        severity=result["severity"],
        anomalies_json=json.dumps(result["anomalies"], ensure_ascii=False),
    )

    analyzed_payload = {
        "measurement_id": str(payload["measurement_id"]),
        "device_id": str(payload["device_id"]),
        "analyzed_at": analysis.analyzed_at.isoformat(),
        "is_anomaly": result["has_anomaly"],
        "reasons": [item["message"] for item in result["anomalies"]],
        "severity": result["severity"] or "INFO",
    }

    db.add(analysis)
    db.add(ProcessedEvent(event_id=event_id))

    analyzed_event = _event_envelope(
        "measurement.analyzed",
        analyzed_payload,
        event.get("correlation_id") or event_id,
    )
    db.add(OutboxEvent(
        event_id=analyzed_event["event_id"],
        topic=MEASUREMENT_ANALYZED_TOPIC,
        event_json=json.dumps(analyzed_event, ensure_ascii=False),
    ))

    if result["has_anomaly"]:
        anomaly_event = _event_envelope(
            "anomaly.detected.v1",
            {
                "analysis_id": analysis_id,
                "measurement_id": str(payload["measurement_id"]),
                "device_id": str(payload["device_id"]),
                "severity": result["severity"],
                "anomalies": result["anomalies"],
                "detected_at": datetime.now(timezone.utc).isoformat(),
            },
            event.get("correlation_id") or event_id,
        )
        db.add(OutboxEvent(
            event_id=anomaly_event["event_id"],
            topic=ANOMALY_DETECTED_TOPIC,
            event_json=json.dumps(anomaly_event, ensure_ascii=False),
        ))

    db.commit()
    return {
        "status": "processed",
        "event_id": event_id,
        "analysis_id": analysis_id,
        "has_anomaly": result["has_anomaly"],
        "severity": result["severity"],
        "anomalies": result["anomalies"],
    }
