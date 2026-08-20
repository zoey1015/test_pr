from fastapi.testclient import TestClient

from app.main import app


client = TestClient(app, raise_server_exceptions=False)


def test_health_ok():
    resp = client.get("/health")
    assert resp.status_code == 200
    assert resp.json().get("status") == "ok"


def test_divide_ok():
    resp = client.get("/divide", params={"a": 4, "b": 2})
    assert resp.status_code == 200
    assert resp.json() == {"result": 2.0}


def test_divide_by_zero_returns_500_and_message():
    resp = client.get("/divide", params={"a": 1, "b": 0})
    assert resp.status_code == 500
    body = resp.text.lower()
    assert "division" in body and "zero" in body
