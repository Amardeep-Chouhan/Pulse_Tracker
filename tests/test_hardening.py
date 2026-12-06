import asyncio
from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient
from pydantic import ValidationError
from app.api.budgets import consume
from app.main import app
from app.schemas.event import EventCreate
from scripts.rotate_local_jwt import rotate


@pytest.mark.parametrize("bad", [
    {"active_ms": 86400001}, {"active_ms": True},
    {"referrer_host": "example.org/path"},
    {"occurred_at": datetime.now(UTC) + timedelta(hours=1)},
    {"occurred_at": datetime.now(UTC) - timedelta(days=8)},
])
def test_invalid_measurements(bad):
    payload = dict(website_public_id=uuid4(), event_id=uuid4(),
                   page_path="/", occurred_at=datetime.now(UTC))
    with pytest.raises(ValidationError):
        EventCreate(**(payload | bad))


def test_password_redaction():
    with TestClient(app) as client:
        response = client.post("/api/v1/auth/register",
                               json={"email":"user@example.org","password":"xYz12"})
        assert response.status_code == 422
        assert "xYz12" not in response.text
        assert "input" not in response.json()["detail"][0]


def test_isolated_quota():
    group = uuid4().hex
    asyncio.run(consume(group, "a", 1, 10))
    with pytest.raises(HTTPException) as exc:
        asyncio.run(consume(group, "a", 1, 10))
    assert exc.value.status_code == 429
    asyncio.run(consume(group, "b", 1, 10))


def test_local_rotation(tmp_path):
    env = tmp_path / ".env"
    env.write_bytes(b"A=1\r\nPULSETRACK_JWT_SECRET=old\r\nB=2")
    rotate(env)
    data = env.read_bytes()
    assert data.startswith(b"A=1\r\nPULSETRACK_JWT_SECRET=")
    assert data.endswith(b"\r\nB=2") and b"=old" not in data
    assert len(data) > 90
