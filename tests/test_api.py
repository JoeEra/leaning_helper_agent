from fastapi.testclient import TestClient

from devmentor.main import app


def test_health_endpoint() -> None:
    client = TestClient(app)

    response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_root_endpoint() -> None:
    client = TestClient(app)

    response = client.get("/")

    assert response.status_code == 200
    data = response.json()
    assert data["name"] == "Devmentor"
    assert data["status"] == "ready"
    assert "version" in data


def test_workflow_routes_are_registered() -> None:
    client = TestClient(app)

    response = client.get("/openapi.json")

    assert response.status_code == 200
    paths = response.json()["paths"]
    for path in [
        "/repos/load",
        "/repos/index",
        "/plans",
        "/sessions/start",
        "/sessions/feedback",
        "/interview/next-question",
        "/interview/answer",
        "/profile/{user_id}",
    ]:
        assert path in paths


def test_ui_endpoint_returns_chat_window() -> None:
    client = TestClient(app)

    response = client.get("/ui")

    assert response.status_code == 200
    assert "Devmentor" in response.text
    assert "interview/next-question" in response.text
