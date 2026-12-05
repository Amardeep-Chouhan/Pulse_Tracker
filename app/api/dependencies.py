from typing import Annotated
from uuid import UUID

from sqlalchemy import func, select

from app.models.refresh_token import RefreshToken
import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.db.session import get_db
from app.models.user import User

bearer_scheme = HTTPBearer()


async def get_current_user(
    credentials: Annotated[HTTPAuthorizationCredentials, Depends(bearer_scheme)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> User:
    unauthorized = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Invalid or expired access token",
        headers={"WWW-Authenticate": "Bearer"},
    )

    try:
        payload = jwt.decode(
            credentials.credentials,
            settings.jwt_secret.get_secret_value(),
            algorithms=["HS256"],
            options={"require": ["sub", "sid", "iat", "exp"]},
        )
        user_id = int(payload["sub"])
        session_id = UUID(str(payload["sid"]))
    except (jwt.InvalidTokenError, TypeError, ValueError):
        raise unauthorized from None

    active_session = (
        select(RefreshToken.id)
        .where(
            RefreshToken.user_id == User.id,
            RefreshToken.session_id == session_id,
            RefreshToken.revoked_at.is_(None),
            RefreshToken.used_at.is_(None),
            RefreshToken.expires_at > func.now(),
        )
        .exists()
    )

    user = await db.scalar(
        select(User).where(User.id == user_id, active_session)
    )
    if user is None:
        raise unauthorized

    return user