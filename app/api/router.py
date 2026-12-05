from fastapi import APIRouter
from app.api.routes.auth import router as auth_router
from app.api.routes.websites import router as websites_router
from app.api.routes.health import router as health_router
from app.api.routes.events import router as events_router


api_router = APIRouter()

api_router.include_router(health_router)
api_router.include_router(auth_router)
api_router.include_router(websites_router)

api_router.include_router(events_router)
