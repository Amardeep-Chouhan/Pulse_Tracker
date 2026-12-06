from uuid import uuid4

from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.api.collector_cors import CollectorCORS
from app.api.collector_rate_limit import CollectorRateLimit
from app.core.config import settings


def test_collector_rate_limit_and_browser_preflight():
    app = FastAPI()
    accepted = []

    @app.post("/api/v1/collect")
    async def collect():
        accepted.append(True)
        return {"status": "accepted"}

    app.add_middleware(
        CollectorRateLimit,
        redis_url=str(settings.redis_url),
        limit=2,
        window_seconds=30,
        key=f"pulsetrack:test:rate:{uuid4()}",
    )
    app.add_middleware(CollectorCORS)

    url = "/api/v1/collect"
    origin = {"Origin": "https://first.example"}

    with TestClient(app) as client:
        preflight = client.options(
            url,
            headers={
                **origin,
                "Access-Control-Request-Method": "POST",
                "Access-Control-Request-Headers": "Content-Type",
            },
        )
        assert preflight.status_code == 200

        assert client.post(url, headers=origin).status_code == 200
        assert client.post(url, headers=origin).status_code == 200

        blocked = client.post(url, headers={"Origin": "https://second.example"})
        assert blocked.status_code == 429
        assert 1 <= int(blocked.headers["Retry-After"]) <= 30
        assert blocked.headers["access-control-allow-origin"] == "*"
        assert len(accepted) == 2