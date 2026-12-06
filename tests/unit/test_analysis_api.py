from datetime import datetime, timezone

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from services.analysis_service.app import main
from services.analysis_service.app.database import Base, get_db
from services.analysis_service.app.models import AnalysisResult


@pytest.fixture()
def client(monkeypatch):
    test_engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    testing_session = sessionmaker(
        bind=test_engine,
        autoflush=False,
        autocommit=False,
        expire_on_commit=False,
    )
    Base.metadata.create_all(bind=test_engine)
    monkeypatch.setattr(main, "engine", test_engine)
    monkeypatch.setattr(main.mqtt_worker, "start", lambda: None)
    monkeypatch.setattr(main.mqtt_worker, "stop", lambda: None)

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


def test_analysis_list_and_missing_measurement(client):
    test_client, testing_session = client
    assert test_client.get("/api/v1/analyses").json() == []

    with testing_session() as db:
        db.add(AnalysisResult(
            analysis_id="analysis-1",
            measurement_id="measurement-1",
            device_id="SENSOR-1",
            analyzed_at=datetime.now(timezone.utc),
            has_anomaly=False,
            severity=None,
            anomalies_json="[]",
        ))
        db.commit()

    response = test_client.get("/api/v1/analyses?device_id=SENSOR-1")
    assert response.status_code == 200
    assert response.json()[0]["analysis_id"] == "analysis-1"
    assert test_client.get("/api/v1/analyses/unknown").status_code == 404
