from datetime import UTC, datetime, timedelta
from hashlib import sha256
from secrets import token_urlsafe
from typing import Annotated
from uuid import UUID, uuid4

import jwt
from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from pwdlib import PasswordHash
from sqlalchemy import select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession
from starlette.concurrency import run_in_threadpool

from app.api.budgets import auth_budget
from app.api.dependencies import get_current_user
from app.core.config import settings
from app.db.session import get_db
from app.models.refresh_token import RefreshToken
from app.models.user import User
from app.schemas.user import TokenResponse, UserCreate, UserLogin, UserRead


AUTH_PATH = "/api/v1/auth"
REFRESH_COOKIE = "pulsetrack_refresh"
ACCESS_TOKEN_LIFETIME = timedelta(minutes=15)
SESSION_LIFETIME = timedelta(days=7)

router = APIRouter(prefix=AUTH_PATH, tags=["Auth"])

password_hasher = PasswordHash.recommended()
dummy_password_hash = password_hasher.hash("placeholder-for-missing-user")

Database = Annotated[AsyncSession, Depends(get_db)]
CurrentUser = Annotated[User, Depends(get_current_user)]


def hash_refresh_token(raw_token: str) -> str:
    return sha256(raw_token.encode("utf-8")).hexdigest()


async def lock_user_sessions(db: AsyncSession, user_id: int) -> None:
    # Login, refresh and logout take the same lock before changing sessions.
    await db.execute(
        select(User.id).where(User.id == user_id).with_for_update()
    )


async def get_locked_refresh_token(
    request: Request,
    db: AsyncSession,
) -> RefreshToken | None:
    raw_token = request.cookies.get(REFRESH_COOKIE)
    if not raw_token:
        return None

    digest = hash_refresh_token(raw_token)
    user_id = await db.scalar(
        select(RefreshToken.user_id).where(RefreshToken.token_hash == digest)
    )
    if user_id is None:
        return None

    await lock_user_sessions(db, user_id)

    # Read the token state after acquiring the lock. Another request may
    # have used or revoked it while this request was waiting.
    return await db.scalar(
        select(RefreshToken).where(RefreshToken.token_hash == digest)
    )


async def issue_tokens(
    db: AsyncSession,
    response: Response,
    user_id: int,
    session_id: UUID,
    expires_at: datetime,
) -> TokenResponse:
    now = datetime.now(UTC)
    raw_token = token_urlsafe(32)

    db.add(
        RefreshToken(
            user_id=user_id,
            session_id=session_id,
            token_hash=hash_refresh_token(raw_token),
            expires_at=expires_at,
        )
    )

    access_token = jwt.encode(
        {
            "sub": str(user_id),
            "sid": str(session_id),
            "iat": now,
            "exp": min(now + ACCESS_TOKEN_LIFETIME, expires_at),
        },
        settings.jwt_secret.get_secret_value(),
        algorithm="HS256",
    )

    # During refresh this also commits the old token's used_at timestamp.
    await db.commit()

    response.set_cookie(
        key=REFRESH_COOKIE,
        value=raw_token,
        max_age=max(0, int((expires_at - now).total_seconds())),
        httponly=True,
        secure=settings.environment != "development",
        samesite="strict",
        path=AUTH_PATH,
    )
    response.headers["Cache-Control"] = "no-store"
    return TokenResponse(access_token=access_token)


async def revoke_sessions(
    db: AsyncSession,
    user_id: int,
    *,
    session_id: UUID | None,
) -> None:
    statement = update(RefreshToken).where(
        RefreshToken.user_id == user_id,
        RefreshToken.revoked_at.is_(None),
    )
    if session_id is not None:
        statement = statement.where(RefreshToken.session_id == session_id)

    await db.execute(statement.values(revoked_at=datetime.now(UTC)))


def logout_response() -> Response:
    response = Response(status_code=status.HTTP_204_NO_CONTENT)
    response.delete_cookie(
        key=REFRESH_COOKIE,
        path=AUTH_PATH,
        httponly=True,
        secure=settings.environment != "development",
        samesite="strict",
    )
    response.headers["Cache-Control"] = "no-store"
    return response


@router.post("/register", response_model=UserRead, status_code=201)
async def register(payload: UserCreate, db: Database, request: Request) -> UserRead:
    await auth_budget(request, "register", payload.email)
    password_hash = await run_in_threadpool(
        password_hasher.hash,
        payload.password.get_secret_value(),
    )

    statement = (
        insert(User)
        .values(email=payload.email, password_hash=password_hash)
        .on_conflict_do_nothing(index_elements=[User.email])
        .returning(User)
    )
    result = await db.execute(statement)
    user = result.scalar_one_or_none()

    if user is None:
        await db.rollback()
        raise HTTPException(409, "Email is already registered")

    await db.commit()
    return UserRead.model_validate(user)


@router.post("/login", response_model=TokenResponse)
async def login(
    payload: UserLogin,
    request: Request,
    response: Response,
    db: Database,
) -> TokenResponse:
    await auth_budget(request, "login", payload.email)
    user = await db.scalar(select(User).where(User.email == payload.email))
    stored_hash = user.password_hash if user is not None else dummy_password_hash

    password_matches = await run_in_threadpool(
        password_hasher.verify,
        payload.password.get_secret_value(),
        stored_hash,
    )
    if user is None or not password_matches:
        raise HTTPException(401, "Invalid email or password")

    await lock_user_sessions(db, user.id)
    return await issue_tokens(
        db=db,
        response=response,
        user_id=user.id,
        session_id=uuid4(),
        expires_at=datetime.now(UTC) + SESSION_LIFETIME,
    )


@router.get("/me", response_model=UserRead)
async def me(current_user: CurrentUser) -> UserRead:
    return UserRead.model_validate(current_user)


@router.post("/refresh", response_model=TokenResponse)
async def refresh(
    request: Request,
    response: Response,
    db: Database,
) -> TokenResponse:
    token = await get_locked_refresh_token(request, db)
    now = datetime.now(UTC)

    if token is None or token.revoked_at is not None or token.expires_at <= now:
        raise HTTPException(401, "Session expired or invalid. Log in again.")

    if token.used_at is not None:
        # An already-exchanged token appeared again. End this login session.
        await revoke_sessions(db, token.user_id, session_id=token.session_id)
        await db.commit()
        raise HTTPException(401, "Log in again.")

    token.used_at = now
    return await issue_tokens(
        db=db,
        response=response,
        user_id=token.user_id,
        session_id=token.session_id,
        expires_at=token.expires_at,
    )


@router.post("/logout", status_code=204)
async def logout(request: Request, db: Database) -> Response:
    token = await get_locked_refresh_token(request, db)
    if token is not None:
        await revoke_sessions(db, token.user_id, session_id=token.session_id)
        await db.commit()

    return logout_response()


@router.post("/logout_from_all_devices", status_code=204, include_in_schema=False)
@router.post("/logout_all_devices", status_code=204)
async def logout_all_devices(current_user: CurrentUser, db: Database) -> Response:
    await lock_user_sessions(db, current_user.id)
    await revoke_sessions(db, current_user.id, session_id=None)
    await db.commit()
    return logout_response()