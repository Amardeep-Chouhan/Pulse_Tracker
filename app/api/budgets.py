"""Additional short-lived quotas. Only trust client IPs supplied by the ASGI server."""
import hashlib
import hmac

from fastapi import HTTPException, Request
from redis import Redis
from redis.exceptions import RedisError
from starlette.concurrency import run_in_threadpool

from app.api.collector_rate_limit import COUNT_REQUEST
from app.core.config import settings

store = Redis.from_url(settings.redis_url, socket_timeout=1, socket_connect_timeout=1)


def peer(request: Request) -> str:
    return request.client.host if request.client else "unknown"


async def consume(group: str, identity: str, limit: int, seconds: int) -> None:
    digest = hmac.new(
        settings.jwt_secret.get_secret_value().encode(),
        identity.encode(), hashlib.sha256,
    ).hexdigest()
    key = f"pulsetrack:quota:{group}:{digest}"
    try:
        count, ttl = await run_in_threadpool(store.eval, COUNT_REQUEST, 1, key, seconds)
    except RedisError:
        raise HTTPException(503, "Service temporarily unavailable",
                            headers={"Retry-After": "2"}) from None
    if count > limit:
        raise HTTPException(429, "Too many requests",
                            headers={"Retry-After": str(max(1, ttl))})


async def auth_budget(request: Request, action: str, email: str) -> None:
    await consume(action + ":ip", peer(request), 60, 60)
    await consume(action + ":account", email.casefold(), 10, 60)
