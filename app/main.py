from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pathlib import Path
from app.api.collector_body_limit import CollectorBodyLimit
from app.api.router import api_router
from app.core.config import settings
from app.api.routes.exports import router as exports_router
from fastapi.staticfiles import StaticFiles
from app.api.collector_cors import CollectorCORS
from app.api.collector_rate_limit import CollectorRateLimit

app = FastAPI(
    title=settings.app_name,
    description="Open-source website analytics platform",
    version=settings.app_version,
)

app.include_router(exports_router)
app.include_router(api_router)
static_dir = Path(__file__).resolve().parent / "static"
app.mount("/static", StaticFiles(directory=static_dir), name="static")
app.add_middleware(CollectorBodyLimit)
app.add_middleware(CollectorRateLimit, redis_url=str(settings.redis_url), limit=3000)
app.add_middleware(CollectorCORS)

@app.exception_handler(RequestValidationError)
async def validation_error(request: Request, exc: RequestValidationError):
    # FastAPI normally includes raw invalid input, which may contain passwords.
    errors = [
        {"loc": e["loc"], "type": e["type"],
         "msg": "Invalid credentials format" if request.url.path.startswith("/api/v1/auth/") else e["msg"]}
        for e in exc.errors()
    ]
    return JSONResponse({"detail": errors}, status_code=422)


# Hash routing needs only the static build. Register API and tracker routes first.
dist = static_dir.parents[1] / "frontend" / "dist"
if settings.environment == "production" and (dist / "index.html").is_file():
    app.mount("/", StaticFiles(directory=dist, html=True), name="dashboard")
