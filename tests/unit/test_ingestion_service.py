import json
from datetime import datetime, timezone

import pytest
from jsonschema.exceptions import ValidationError as JSONSchemaValidationError
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from services.ingestion_service.app.database import Base
from services.ingestion_service.app.models import Measurement, OutboxEvent
from services.ingestion_service.app.processing import save_measurement


@pytest.fixture()
def db_session():
    test_engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    testing_session = sessionmaker(bind=test_engine, autoflush=False, autocommit=False)
    Base.metadata.create_all(bind=test_engine)
    session = testing_session()
    try:
        yield session
    finally:
        session.close()
        Base.metadata.drop_all(bind=test_engine)
        test_engine.dispose()


def valid_payload():
    return {
        "device_id": "SIM_ZONE_01",
        "temperature": 25.5,
        "air_humidity": 60.0,
        "soil_moisture": 45.0,
        "measured_at": datetime.now(timezone.utc).isoformat(),
    }


def test_save_measurement_and_outbox_atomically(db_session):
    measurement = save_measurement(valid_payload(), db_session)
    assert measurement.device_id == "SIM_ZONE_01"
    assert len(db_session.scalars(select(Measurement)).all()) == 1
    events = db_session.scalars(select(OutboxEvent)).all()
    assert len(events) == 1
    event = json.loads(events[0].event_json)
    assert event["event_type"] == "measurement.created"
    assert event["payload"]["measurement_id"] == measurement.measurement_id
    assert events[0].topic == "agri/v1/measurements/created"


def test_invalid_temperature_is_rejected_without_persistence(db_session):
    payload = {"device_id": "SIM_ZONE_01", "temperature": 120}
    with pytest.raises(JSONSchemaValidationError):
        save_measurement(payload, db_session)
    assert db_session.scalars(select(Measurement)).all() == []
    assert db_session.scalars(select(OutboxEvent)).all() == []


def test_at_least_one_sensor_value_is_required(db_session):
    with pytest.raises(JSONSchemaValidationError):
        save_measurement({"device_id": "SIM_ZONE_01"}, db_session)


def test_unknown_field_is_rejected(db_session):
    payload = {"device_id": "SIM_ZONE_01", "temperature": 20, "unexpected": 1}
    with pytest.raises(JSONSchemaValidationError):
        save_measurement(payload, db_session)


def test_missing_measured_at_is_filled_with_receive_time(db_session):
    measurement = save_measurement(
        {"device_id": "SIM_ZONE_02", "soil_moisture": 37.5},
        db_session,
    )
    assert measurement.measured_at is not None
    assert measurement.received_at is not None
