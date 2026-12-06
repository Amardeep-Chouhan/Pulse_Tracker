import asyncio
from datetime import UTC, datetime
from uuid import uuid4

from httpx import ASGITransport, AsyncClient
from sqlalchemy import func, select
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine

from app.core.config import settings
from app.db.session import get_db
from app.main import app
from app.models.event import Event
from app.models.user import User
from app.models.website import Website


def test_repeated_event_is_stored_once():
    asyncio.run(check_duplicate_event())


async def check_duplicate_event():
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

            # The API can call commit(). The outer transaction still lets
            # the test roll back everything it created.
            async with AsyncSession(
                bind=connection,
                join_transaction_mode="create_savepoint",
                expire_on_commit=False,
            ) as db:
                async def test_db():
                    yield db

                app.dependency_overrides[get_db] = test_db
                try:
                    owner = User(
                        email=f"{uuid4().hex}@example.com",
                        password_hash="unused-in-collector-test",
                    )
                    db.add(owner)
                    await db.flush()

                    site = Website(
                        owner_id=owner.id,
                        domain="docs.example.com",
                        verified_at=datetime.now(UTC),
                    )
                    db.add(site)
                    await db.flush()

                    event_id = uuid4()
                    payload = {
                        "website_public_id": str(site.public_id),
                        "event_id": str(event_id),
                        "event_name": "page_view",
                        "page_path": "/getting-started",
                        "occurred_at": datetime.now(UTC).isoformat(),
                    }

                    async with AsyncClient(
                        transport=ASGITransport(app=app),
                        base_url="http://test",
                        headers={"Origin": "https://docs.example.com"},
                    ) as client:
                        first = await client.post("/api/v1/collect", json=payload)
                        retry = await client.post("/api/v1/collect", json=payload)

                    assert first.status_code == 200, first.text
                    assert first.json() == {"status": "accepted"}
                    assert retry.status_code == 200, retry.text
                    assert retry.json() == {"status": "duplicate"}

                    saved_rows = await db.scalar(
                        select(func.count())
                        .select_from(Event)
                        .where(Event.website_id == site.id, Event.event_id == event_id)
                    )
                    assert saved_rows == 1
                finally:
                    app.dependency_overrides.pop(get_db, None)
                    await transaction.rollback()
    finally:
        await engine.dispose()