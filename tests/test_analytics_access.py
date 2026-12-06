import asyncio
from datetime import UTC, datetime, timedelta
from uuid import uuid4

from httpx import ASGITransport, AsyncClient
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine

from app.core.config import settings
from app.db.session import get_db
from app.main import app
from app.models.event import Event


async def register_and_login(client: AsyncClient) -> dict[str, str]:
    credentials = {
        "email": f"owner-{uuid4().hex}@example.com",
        "password": "PulseTrack-test-password",
    }

    registered = await client.post("/api/v1/auth/register", json=credentials)
    assert registered.status_code == 201, registered.text

    login = await client.post("/api/v1/auth/login", json=credentials)
    assert login.status_code == 200, login.text

    return {"Authorization": f"Bearer {login.json()['access_token']}"}


def test_analytics_counts_and_owner_access():
    asyncio.run(check_analytics_counts_and_owner_access())


async def check_analytics_counts_and_owner_access():
    test_url = make_url(settings.database_url)
    database_name = test_url.database or ""

    if not (
        database_name.startswith("pulsetrack_test_")
        or database_name == "pulsetrack_migration_test"
    ):
        raise RuntimeError("Select a PulseTrack test database before running this test.")

    engine = create_async_engine(test_url)

    try:
        async with engine.connect() as connection:
            transaction = await connection.begin()

            async def test_db():
                async with AsyncSession(
                    bind=connection,
                    join_transaction_mode="create_savepoint",
                    expire_on_commit=False,
                ) as session:
                    yield session

            app.dependency_overrides[get_db] = test_db

            try:
                async with AsyncClient(
                    transport=ASGITransport(app=app),
                    base_url="http://test",
                ) as client:
                    owner = await register_and_login(client)
                    other_user = await register_and_login(client)

                    site = await client.post(
                        "/api/v1/websites",
                        headers=owner,
                        json={"url": "https://docs.example.com"},
                    )
                    assert site.status_code == 201, site.text

                    site_id = site.json()["id"]
                    analytics = f"/api/v1/websites/{site_id}/analytics"
                    top_pages_url = f"{analytics}/top-pages"

                    empty_report = await client.get(top_pages_url, headers=owner)
                    assert empty_report.status_code == 200, empty_report.text
                    assert empty_report.json() == []

                    # One visitor made two separate visits yesterday.
                    started = datetime.now(UTC) - timedelta(days=1)
                    visitor_id = uuid4()
                    first_session = uuid4()
                    second_session = uuid4()

                    # Each row contains the session, seconds since the first visit,
                    # event name, page path, and active time in milliseconds.
                    events = [
                        (first_session, 0, "page_view", "/resume", 1_000),
                        (second_session, 3600, "page_view", "/", 15_000),
                        (second_session, 3620, "page_view", "/resume", 15_000),
                        (second_session, 3625, "click_download_cv", "/resume", None),
                    ]

                    for session_id, seconds, event_name, page_path, active_ms in events:
                        await connection.execute(
                            Event.__table__.insert().values(
                                website_id=site_id,
                                event_id=uuid4(),
                                event_name=event_name,
                                page_path=page_path,
                                occurred_at=started + timedelta(seconds=seconds),
                                visitor_id=visitor_id,
                                session_id=session_id,
                                active_ms=active_ms,
                            )
                        )

                    report = await client.get(top_pages_url, headers=owner)
                    assert report.status_code == 200, report.text
                    assert report.json() == [
                        {"page_path": "/resume", "views": 2},
                        {"page_path": "/", "views": 1},
                    ]

                    bounce = await client.get(
                        f"{analytics}/bounce-rate",
                        headers=owner,
                        params={
                            "start": (started - timedelta(minutes=1)).isoformat(),
                            "end": (started + timedelta(hours=2)).isoformat(),
                        },
                    )
                    assert bounce.status_code == 200, bounce.text
                    assert bounce.json() == {
                        "completed_sessions": 2,
                        "open_sessions": 0,
                        "bounced_sessions": 1,
                        "bounce_rate_percent": 50,
                    }

                    denied = await client.get(top_pages_url, headers=other_user)
                    assert denied.status_code == 404, denied.text
                    assert denied.json()["detail"] == "Website not found"

            finally:
                app.dependency_overrides.pop(get_db, None)
                await transaction.rollback()

    finally:
        await engine.dispose()