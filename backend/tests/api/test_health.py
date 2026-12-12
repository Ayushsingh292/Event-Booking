"""The health endpoint lets deployments and uptime checks confirm the API is serving."""


def test_health_returns_ok(client):
    response = client.get("/api/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}
