from datetime import datetime, timezone

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from services.ingestion_service.app import main
from services.ingestion_service.app.database import Base, get_db
from services.ingestion_service.app.models import Measurement


@pytest.fixture()
def client(monkeypatch):
    test_engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    testing_session = sessionmaker(bind=test_engine, autoflush=False, autocommit=False)
    Base.metadata.create_all(bind=test_engine)
    monkeypatch.setattr(main, "engine", test_engine)
    monkeypatch.setenv("INGESTION_MQTT_ENABLED", "false")

    def override_get_db():
        db = testing_session()
        try:
            yield db
        finally:
            db.close()

    main.app.dependency_overrides[get_db] = override_get_db
    with TestClient(main.app) as test_client:
        yield test_client, testing_session
    main.app.dependency_overrides.clear()
    test_engine.dispose()


def test_measurement_list_filters_by_device_and_validates_limit(client):
    test_client, testing_session = client
    assert test_client.get("/api/v1/measurements").json() == []

    with testing_session() as db:
        db.add(Measurement(
            measurement_id="measurement-1",
            device_id="SENSOR-1",
            temperature=25,
            measured_at=datetime.now(timezone.utc),
        ))
        db.commit()

    response = test_client.get("/api/v1/measurements?device_id=SENSOR-1&limit=1")
    assert response.status_code == 200
    assert response.json()[0]["measurement_id"] == "measurement-1"
    assert test_client.get("/api/v1/measurements?limit=0").status_code == 422
