import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

@pytest.fixture()
def client(tmp_path, monkeypatch):
    from services.alert_service.app import main
    from services.alert_service.app.database import Base, get_db

    test_engine = create_engine(
        f"sqlite:///{(tmp_path / 'api_test.db').as_posix()}",
        connect_args={"check_same_thread": False},
    )
    TestingSessionLocal = sessionmaker(bind=test_engine, autoflush=False, autocommit=False)
    Base.metadata.create_all(bind=test_engine)

    def override_get_db():
        db = TestingSessionLocal()
        try:
            yield db
        finally:
            db.close()

    main.app.dependency_overrides[get_db] = override_get_db
    monkeypatch.setattr(main, "engine", test_engine)
    monkeypatch.setattr(main, "MQTT_ENABLED", False)
    monkeypatch.setattr(main.worker, "start", lambda: None)
    monkeypatch.setattr(main.worker, "stop", lambda: None)

    with TestClient(main.app) as test_client:
        yield test_client

    main.app.dependency_overrides.clear()
    test_engine.dispose()
