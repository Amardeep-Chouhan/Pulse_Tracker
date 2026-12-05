from fastapi import APIRouter, Depends
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db


router = APIRouter(tags=["Health"])

@router.get("/")
def health_checks():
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