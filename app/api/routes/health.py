from pathlib import Path
from fastapi.responses import FileResponse
from app.core.config import settings
from fastapi import APIRouter, Depends
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db


router = APIRouter(tags=["Health"])

@router.get("/")
def health_checks():
    index = Path(__file__).resolve().parents[3] / "frontend" / "dist" / "index.html"
    if settings.environment == "production" and index.is_file():
        return FileResponse(index)
    return {"status": "ok"}

@router.get("/health")
def health_check():
    return {"status": "ok"}


@router.get("/health/database")
async def database_health_check(
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(text("SELECT 1"))

    return {
        "status": "ok",
        "database_result": result.scalar_one(),
    }