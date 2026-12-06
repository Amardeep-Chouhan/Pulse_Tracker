import asyncio
from uuid import uuid4

from httpx import ASGITransport, AsyncClient
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine
from app.core.config import settings
from app.db.session import get_db
from app.main import app


def test_replayed_cookie_revokes_session():
    asyncio.run(check_replay())


async def check_replay():
    url = make_url(settings.database_url)
    if not ((url.database or "").startswith("pulsetrack_test_")
            or url.database == "pulsetrack_migration_test"):
        raise RuntimeError("A dedicated test database is required")
    engine = create_async_engine(url)
    try:
        async with engine.connect() as conn:
            transaction = await conn.begin()

            async def test_db():
                async with AsyncSession(bind=conn, expire_on_commit=False,
                                        join_transaction_mode="create_savepoint") as db:
                    yield db

            app.dependency_overrides[get_db] = test_db
            try:
                async with AsyncClient(transport=ASGITransport(app=app),
                                       base_url="https://test/api/v1/auth/") as client:
                    creds = {"email": f"{uuid4().hex}@example.com", "password": uuid4().hex}
                    assert (await client.post("register", json=creds)).status_code == 201
                    assert (await client.post("login", json=creds)).status_code == 200
                    first = client.cookies["pulsetrack_refresh"]
                    rotated = await client.post("refresh")
                    assert rotated.status_code == 200
                    assert client.cookies["pulsetrack_refresh"] != first
                    headers = {"Authorization": "Bearer " + rotated.json()["access_token"]}
                    assert (await client.get("me", headers=headers)).status_code == 200
                    client.cookies.clear()
                    client.cookies.set("pulsetrack_refresh", first)
                    assert (await client.post("refresh")).status_code == 401
                    assert (await client.get("me", headers=headers)).status_code == 401
            finally:
                app.dependency_overrides.pop(get_db, None)
                await transaction.rollback()
    finally:
        await engine.dispose()
