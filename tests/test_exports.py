from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.pool import StaticPool

from app.api.routes import exports


OWNER = 101
OTHER_USER = 202
WEBSITE_ID = 4
BASE = f"/api/v1/websites/{WEBSITE_ID}/exports"
CSV = "page_path,views\r\n/,5\r\n/resume,3\r\n"

REPORT = {
    "start": "2026-11-26T00:00:00Z",
    "end": "2026-12-05T00:00:00Z",
    "limit": 10,
}


@pytest.fixture
def export_api(monkeypatch):
    app = FastAPI()
    app.include_router(exports.router)

    # Run the route's actual ownership query against temporary website data.
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    with engine.begin() as connection:
        connection.exec_driver_sql(
            "CREATE TABLE websites (id INTEGER PRIMARY KEY, owner_id INTEGER NOT NULL)"
        )
        connection.exec_driver_sql(
            "INSERT INTO websites (id, owner_id) VALUES (?, ?)",
            (WEBSITE_ID, OWNER),
        )

    class TestDatabase:
        async def scalar(self, statement):
            with engine.connect() as connection:
                return connection.scalar(statement)

    app.dependency_overrides[exports.get_db] = TestDatabase

    def sign_in(user_id):
        app.dependency_overrides[exports.get_current_user] = (
            lambda: SimpleNamespace(id=user_id)
        )

    sign_in(OWNER)

    # Keep these access-control tests independent of worker timing.
    send_task = Mock()
    read_result = Mock(return_value=("ready", CSV))
    monkeypatch.setattr(exports.producer, "send_task", send_task)
    monkeypatch.setattr(exports, "get_export_result", read_result)

    try:
        with TestClient(app) as client:
            yield SimpleNamespace(
                client=client,
                sign_in=sign_in,
                sign_out=lambda: app.dependency_overrides.pop(
                    exports.get_current_user
                ),
                send_task=send_task,
                read_result=read_result,
            )
    finally:
        engine.dispose()


def request_export(api):
    response = api.client.post(f"{BASE}/top-pages", json=REPORT)
    assert response.status_code == 202, response.text
    return response.json()["export_id"]


def test_owner_can_download_csv(export_api):
    export_id = request_export(export_api)
    response = export_api.client.get(f"{BASE}/{export_id}/download")

    assert response.status_code == 200, response.text
    assert response.content == CSV.encode()
    assert response.headers["content-type"].startswith("text/csv")
    assert 'filename="top-pages-4.csv"' in response.headers["content-disposition"]

    export_api.send_task.assert_called_once()
    queued_job = export_api.send_task.call_args.kwargs["task_id"]
    read_job = export_api.read_result.call_args.args[0]
    assert str(read_job) == queued_job


def test_other_account_cannot_download_csv(export_api):
    export_id = request_export(export_api)
    export_api.sign_in(OTHER_USER)

    response = export_api.client.get(f"{BASE}/{export_id}/download")

    assert response.status_code == 404, response.text
    assert response.json()["detail"] == "Website not found"
    export_api.read_result.assert_not_called()


def test_signed_out_request_cannot_download_csv(export_api):
    export_id = request_export(export_api)
    export_api.sign_out()  # Restore the real auth dependency. Send no bearer token.

    response = export_api.client.get(f"{BASE}/{export_id}/download")

    assert response.status_code == 401, response.text
    export_api.read_result.assert_not_called()


def test_modified_export_signature_returns_404(export_api):
    export_id = request_export(export_api)
    # Change exactly one character, even when the signature already ends in "0".
    replacement = "1" if export_id.endswith("0") else "0"
    modified_id = export_id[:-1] + replacement

    response = export_api.client.get(f"{BASE}/{modified_id}/download")

    assert response.status_code == 404, response.text
    assert response.json()["detail"] == "Export not found"
    export_api.read_result.assert_not_called()


def test_expired_export_returns_410_for_owner(export_api, monkeypatch):
    from datetime import timedelta

    # Let the API issue a correctly signed ID whose expiry has already passed.
    monkeypatch.setattr(exports, "export_lifetime", timedelta(seconds=-1))
    export_id = request_export(export_api)

    response = export_api.client.get(f"{BASE}/{export_id}/download")

    assert response.status_code == 410, response.text
    assert response.json()["detail"] == "Export expired. Request a new one."
    export_api.read_result.assert_not_called()