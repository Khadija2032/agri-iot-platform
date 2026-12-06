import os
import httpx
os.environ.setdefault("DEVICE_SERVICE_URL", "http://device.test")
os.environ.setdefault("INGESTION_SERVICE_URL", "http://ingestion.test")
os.environ.setdefault("ANALYSIS_SERVICE_URL", "http://analysis.test")
os.environ.setdefault("ALERT_SERVICE_URL", "http://alert.test")
os.environ.setdefault("MONITORING_SERVICE_URL", "http://monitoring.test")

from fastapi.testclient import TestClient
from app.main import app
from app import proxy

def test_health():
    response = TestClient(app).get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"
    assert response.json()["service"] == "api-gateway"

def test_gateway_index_lists_services():
    response = TestClient(app).get("/api/v1")
    assert response.status_code == 200
    routes = response.json()["routes"]
    assert "/api/v1/devices/{path}" in routes
    assert routes["/api/v1/alerts"] == "http://alert.test /api/v1/alerts"
    assert "/api/v1/monitoring/{path}" in routes

def test_unknown_gateway_route_is_404():
    response = TestClient(app).get("/api/v1/not-a-service/items")
    assert response.status_code == 404

def test_alert_routes_forward_to_alert_api(monkeypatch):
    real_async_client = httpx.AsyncClient
    forwarded_requests = []

    def upstream_handler(request):
        forwarded_requests.append(request)
        return httpx.Response(200, json=[])

    transport = httpx.MockTransport(upstream_handler)
    monkeypatch.setattr(
        proxy.httpx,
        "AsyncClient",
        lambda **kwargs: real_async_client(transport=transport, **kwargs),
    )
    client = TestClient(app)

    direct_response = client.get("/api/v1/alerts?status=OPEN")
    alert_response = client.get("/api/v1/alerts/alert-123")
    legacy_response = client.get("/api/v1/alerts/api/v1/alerts")

    assert direct_response.status_code == 200
    assert direct_response.json() == []
    assert alert_response.status_code == 200
    assert alert_response.json() == []
    assert legacy_response.status_code == 200
    assert legacy_response.json() == []
    assert [str(request.url) for request in forwarded_requests] == [
        "http://alert.test/api/v1/alerts?status=OPEN",
        "http://alert.test/api/v1/alerts/alert-123",
        "http://alert.test/api/v1/alerts",
    ]

def test_alert_upstream_connection_failure_is_not_an_empty_success(monkeypatch):
    real_async_client = httpx.AsyncClient

    def upstream_handler(request):
        raise httpx.ConnectError("connection refused", request=request)

    transport = httpx.MockTransport(upstream_handler)
    monkeypatch.setattr(
        proxy.httpx,
        "AsyncClient",
        lambda **kwargs: real_async_client(transport=transport, **kwargs),
    )

    response = TestClient(app).get("/api/v1/alerts")

    assert response.status_code == 502
    assert response.json() == {"detail": "Upstream service is unavailable"}
