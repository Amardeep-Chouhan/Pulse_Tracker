from fastapi import FastAPI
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

app.add_middleware(CollectorCORS)
app.include_router(exports_router)
app.include_router(api_router)
static_dir = Path(__file__).resolve().parent / "static"
app.mount("/static", StaticFiles(directory=static_dir), name="static")
app.add_middleware(CollectorBodyLimit)
app.add_middleware(CollectorCORS)
app.add_middleware(CollectorBodyLimit)
app.add_middleware(CollectorRateLimit, redis_url=str(settings.redis_url))
app.add_middleware(CollectorCORS)