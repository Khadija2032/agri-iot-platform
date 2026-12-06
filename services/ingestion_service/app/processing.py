import json
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

from jsonschema import Draft202012Validator, FormatChecker
from sqlalchemy.orm import Session

from .models import Measurement, OutboxEvent
from .schemas import MeasurementInput

PROJECT_ROOT = Path(__file__).resolve().parents[3]
RAW_SCHEMA_PATH = PROJECT_ROOT / "contracts" / "schemas" / "measurement.schema.json"
EVENT_SCHEMA_PATH = PROJECT_ROOT / "contracts" / "events" / "measurement.created.v1.schema.json"

with RAW_SCHEMA_PATH.open("r", encoding="utf-8") as file:
    RAW_SCHEMA = json.load(file)
with EVENT_SCHEMA_PATH.open("r", encoding="utf-8") as file:
    EVENT_SCHEMA = json.load(file)

RAW_VALIDATOR = Draft202012Validator(RAW_SCHEMA, format_checker=FormatChecker())
EVENT_VALIDATOR = Draft202012Validator(EVENT_SCHEMA, format_checker=FormatChecker())


def as_utc(value: datetime) -> datetime:
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


def save_measurement(payload: dict, db: Session) -> Measurement:
    """Validate, persist the measurement and its outbox event atomically."""
    RAW_VALIDATOR.validate(payload)
    parsed = MeasurementInput.model_validate(payload)
    now = datetime.now(timezone.utc)
    measured_at = as_utc(parsed.measured_at) if parsed.measured_at else now
    measurement_id = str(uuid4())
    event_id = str(uuid4())

    measurement = Measurement(
        measurement_id=measurement_id,
        device_id=parsed.device_id,
        temperature=parsed.temperature,
        air_humidity=parsed.air_humidity,
        soil_moisture=parsed.soil_moisture,
        measured_at=measured_at,
        received_at=now,
    )

    event = {
        "event_id": event_id,
        "event_type": "measurement.created",
        "schema_version": "1.0",
        "occurred_at": now.isoformat(),
        "producer": "ingestion-service",
        "correlation_id": None,
        "payload": {
            "measurement_id": measurement_id,
            "device_id": parsed.device_id,
            "measured_at": measured_at.isoformat(),
            "received_at": now.isoformat(),
            "temperature": parsed.temperature,
            "air_humidity": parsed.air_humidity,
            "soil_moisture": parsed.soil_moisture,
        },
    }
    EVENT_VALIDATOR.validate(event)

    db.add(measurement)
    db.add(OutboxEvent(
        event_id=event_id,
        topic="agri/v1/measurements/created",
        event_json=json.dumps(event, ensure_ascii=False),
    ))
    try:
        db.commit()
        db.refresh(measurement)
    except Exception:
        db.rollback()
        raise
    return measurement
