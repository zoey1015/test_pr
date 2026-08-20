from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app, raise_server_exceptions=False)


def test_health_ok():
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {
        "status": "ok",
        "service": "autofix-demo",
    }


def test_divide_ok():
    response = client.get("/divide", params={"a": 10, "b": 2})
    assert response.status_code == 200
    assert response.json() == {"result": 5.0}


def test_divide_by_zero_returns_500_and_message():
    response = client.get("/divide", params={"a": 1, "b": 0})
    assert response.status_code == 400
    body = response.json()
    assert body["error"] == "ZeroDivisionError"
    assert "division by zero" in body["message"]
