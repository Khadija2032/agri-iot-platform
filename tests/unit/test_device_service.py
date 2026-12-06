import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from services.device_service.app.database import Base, get_db
from services.device_service.app import main

app = main.app


@pytest.fixture()
def client(monkeypatch):
    test_engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    TestingSessionLocal = sessionmaker(
        bind=test_engine,
        autoflush=False,
        autocommit=False,
    )
    Base.metadata.create_all(bind=test_engine)
    monkeypatch.setattr(main, "engine", test_engine)

    def override_get_db():
        db = TestingSessionLocal()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()
    Base.metadata.drop_all(bind=test_engine)
    test_engine.dispose()


def test_health(client):
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["service"] == "device-service"


def test_create_and_get_device(client):
    payload = {
        "device_id": "SIM_ZONE_01",
        "name": "Serre A",
        "zone": "Zone A",
    }
    created = client.post("/api/v1/devices", json=payload)
    assert created.status_code == 201
    assert created.json()["device_id"] == "SIM_ZONE_01"
    assert created.json()["is_active"] is True

    fetched = client.get("/api/v1/devices/SIM_ZONE_01")
    assert fetched.status_code == 200
    assert fetched.json()["name"] == "Serre A"


def test_duplicate_device_returns_conflict(client):
    payload = {
        "device_id": "SIM_ZONE_01",
        "name": "Serre A",
        "zone": "Zone A",
    }
    assert client.post("/api/v1/devices", json=payload).status_code == 201
    duplicate = client.post("/api/v1/devices", json=payload)
    assert duplicate.status_code == 409


def test_update_device(client):
    client.post(
        "/api/v1/devices",
        json={"device_id": "SIM_ZONE_02", "name": "Serre B", "zone": "Zone B"},
    )
    response = client.patch(
        "/api/v1/devices/SIM_ZONE_02",
        json={"name": "Serre B - Nord", "is_active": False},
    )
    assert response.status_code == 200
    assert response.json()["name"] == "Serre B - Nord"
    assert response.json()["is_active"] is False


def test_deactivate_is_soft_delete(client):
    client.post(
        "/api/v1/devices",
        json={"device_id": "SIM_ZONE_01", "name": "Serre A", "zone": "Zone A"},
    )
    response = client.delete("/api/v1/devices/SIM_ZONE_01")
    assert response.status_code == 200
    assert response.json()["is_active"] is False

    active_devices = client.get("/api/v1/devices")
    assert active_devices.json() == []

    all_devices = client.get("/api/v1/devices?include_inactive=true")
    assert len(all_devices.json()) == 1


def test_missing_device_returns_404(client):
    response = client.get("/api/v1/devices/UNKNOWN_DEVICE")
    assert response.status_code == 404


def test_invalid_device_payload_is_rejected(client):
    response = client.post(
        "/api/v1/devices",
        json={"device_id": "x", "name": "", "zone": "Zone A"},
    )
    assert response.status_code == 422
