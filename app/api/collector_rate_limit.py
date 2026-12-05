from redis import Redis
from redis.exceptions import RedisError
from starlette.concurrency import run_in_threadpool
from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Receive, Scope, Send


COUNT_REQUEST = """
local count = redis.call('INCR', KEYS[1])
if count == 1 then
    redis.call('EXPIRE', KEYS[1], ARGV[1])
end
return {count, redis.call('TTL', KEYS[1])}
"""


class CollectorRateLimit:
    def __init__(
        self,
        app: ASGIApp,
        redis_url: str,
        limit: int = 300,
        window_seconds: int = 10,
        key: str = "pulsetrack:collector:rate:v1",
    ):
        self.app = app
        self.limit = limit
        self.window_seconds = window_seconds
        self.key = key
        self.redis = Redis.from_url(
            redis_url,
            socket_connect_timeout=1,
            socket_timeout=1,
        )

    async def __call__(self, scope: Scope, receive: Receive, send: Send):
        if scope["type"] == "lifespan":
            try:
                await self.app(scope, receive, send)
            finally:
                await run_in_threadpool(self.redis.close)
            return

        if (
            scope["type"] != "http"
            or scope["path"] != "/api/v1/collect"
            or scope["method"] != "POST"
        ):
            await self.app(scope, receive, send)
            return

        try:
            count, ttl = await run_in_threadpool(
                self.redis.eval,
                COUNT_REQUEST,
                1,
                self.key,
                self.window_seconds,
            )
        except RedisError:
            response = JSONResponse(
                {"detail": "Event collection temporarily unavailable"},
                status_code=503,
                headers={"Retry-After": "1"},
            )
            await response(scope, receive, send)
            return

        if count > self.limit:
            response = JSONResponse(
                {"detail": "Too many collector requests"},
                status_code=429,
                headers={"Retry-After": str(max(1, ttl))},
            )
            await response(scope, receive, send)
            return

        await self.app(scope, receive, send)