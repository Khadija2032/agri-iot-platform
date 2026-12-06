def test_health(client):
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"

def test_empty_alert_list(client):
    response = client.get("/api/v1/alerts")
    assert response.status_code == 200
    assert response.json() == []

def test_missing_alert_returns_404(client):
    response = client.get("/api/v1/alerts/unknown")
    assert response.status_code == 404
