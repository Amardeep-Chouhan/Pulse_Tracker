from starlette.middleware.cors import CORSMiddleware


class CollectorCORS:
    def __init__(self, app):
        self.app = app
        self.collector = CORSMiddleware(
            app,
            allow_origins=["*"],
            allow_methods=["POST"],
            allow_headers=["Content-Type"],
            allow_credentials=False,
        )

    async def __call__(self, scope, receive, send):
        if scope["type"] == "http" and scope["path"] == "/api/v1/collect":
            await self.collector(scope, receive, send)
        else:
            await self.app(scope, receive, send)