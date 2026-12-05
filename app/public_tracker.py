from starlette.responses import PlainTextResponse

from app.main import app


async def public_tracker(scope, receive, send):
    if scope["type"] == "lifespan":
        await app(scope, receive, send)
        return

    if scope["type"] == "websocket":
        await send({"type": "websocket.close", "code": 1008})
        return

    allowed = {
        ("/static/tracker.js", "GET"),
        ("/static/tracker.js", "HEAD"),
        ("/api/v1/collect", "OPTIONS"),
        ("/api/v1/collect", "POST"),
    }

    if (scope["path"], scope["method"]) in allowed:
        await app(scope, receive, send)
        return

    await PlainTextResponse("Not found", status_code=404)(scope, receive, send)