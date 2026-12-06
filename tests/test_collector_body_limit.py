from fastapi.testclient import TestClient

from app.main import app


def test_oversized_collector_event_returns_413_with_cors():
    with TestClient(app) as client:
        response = client.post(
            "/api/v1/collect",
            headers={"Origin": "https://portfolio-amar25.vercel.app"},
            json={"page_path": "/" + "a" * (16 * 1024)},
        )

    assert response.status_code == 413
    assert response.json()["detail"] == "Event payload is too large"
    assert response.headers["access-control-allow-origin"] == "*"