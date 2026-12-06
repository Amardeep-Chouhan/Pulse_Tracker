import hashlib
import hmac
from datetime import UTC, datetime, timedelta
from typing import Annotated
from uuid import UUID, uuid4

from celery import Celery
from celery.exceptions import BackendGetMetaError
from fastapi import APIRouter, Depends, HTTPException, Response, status
from kombu.exceptions import OperationalError
from pydantic import AwareDatetime, BaseModel, Field, model_validator
from redis.exceptions import RedisError
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from starlette.concurrency import run_in_threadpool

from app.api.dependencies import get_current_user
from app.core.config import settings
from app.db.session import get_db
from app.models.user import User
from app.models.website import Website


router = APIRouter(
    prefix="/api/v1/websites/{website_id}/exports",
    tags=["Exports"],
)

# The API runs on Windows, so use the Redis URL from FastAPI's settings.
# The Docker worker already uses its own internal Redis URL.
redis_url = str(settings.redis_url)
producer = Celery("pulsetrack_export_api", broker=redis_url, backend=redis_url)

# The worker keeps completed results for 15 minutes.
export_lifetime = timedelta(minutes=10)


class ExportRequest(BaseModel):
    start: AwareDatetime
    end: AwareDatetime
    limit: int = Field(default=10, ge=1, le=100)

    @model_validator(mode="after")
    def check_date_range(self):
        if self.start >= self.end:
            raise ValueError("Start must be earlier than end.")
        return self


class ExportCreated(BaseModel):
    export_id: str
    expires_at: datetime


class ExportStatus(BaseModel):
    status: str


async def require_owned_website(
    website_id: int,
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> int:
    site_id = await db.scalar(
        select(Website.id).where(
            Website.id == website_id,
            Website.owner_id == user.id,
        )
    )
    if site_id is None:
        raise HTTPException(404, "Website not found")
    return user.id


OwnerId = Annotated[int, Depends(require_owned_website)]


def sign_export(owner_id: int, website_id: int, job_id: UUID, expiry: int) -> str:
    message = f"top-pages-export:{owner_id}:{website_id}:{job_id}:{expiry}"
    return hmac.new(
        settings.jwt_secret.get_secret_value().encode(),
        message.encode(),
        hashlib.sha256,
    ).hexdigest()


def read_export_id(export_id: str, owner_id: int, website_id: int) -> UUID:
    try:
        raw_job_id, raw_expiry, signature = export_id.split(".")
        job_id = UUID(raw_job_id)
        expiry = int(raw_expiry)
    except ValueError:
        raise HTTPException(404, "Export not found") from None

    expected = sign_export(owner_id, website_id, job_id, expiry)
    if not hmac.compare_digest(signature.encode(), expected.encode()):
        raise HTTPException(404, "Export not found")

    if datetime.now(UTC).timestamp() >= expiry:
        raise HTTPException(410, "Export expired. Request a new one.")

    return job_id


@router.post("/top-pages", response_model=ExportCreated, status_code=202)
async def request_top_pages_export(
    website_id: int,
    payload: ExportRequest,
    owner_id: OwnerId,
) -> ExportCreated:
    job_id = uuid4()
    expiry = int((datetime.now(UTC) + export_lifetime).timestamp())
    signature = sign_export(owner_id, website_id, job_id, expiry)

    try:
        await run_in_threadpool(
            producer.send_task,
            "pulsetrack.export_top_pages",
            args=[
                website_id,
                payload.start.isoformat(),
                payload.end.isoformat(),
                payload.limit,
            ],
            task_id=str(job_id),
            queue="exports",
            expires=int(export_lifetime.total_seconds()),
            retry=False,
        )
    except (OperationalError, RedisError) as exc:
        raise HTTPException(503, "Export queue unavailable. Try again.") from exc

    return ExportCreated(
        export_id=f"{job_id}.{expiry}.{signature}",
        expires_at=datetime.fromtimestamp(expiry, UTC),
    )


def get_export_result(job_id: UUID) -> tuple[str, str | None]:
    result = producer.AsyncResult(str(job_id))
    try:
        state = result.state
        if state == "SUCCESS":
            return "ready", result.result
        if state in {"FAILURE", "REVOKED"}:
            return "failed", None
        return "processing", None
    except (BackendGetMetaError, OperationalError, RedisError) as exc:
        raise HTTPException(503, "Export storage unavailable. Try again.") from exc


@router.get("/{export_id}", response_model=ExportStatus)
async def check_export(
    website_id: int,
    export_id: str,
    owner_id: OwnerId,
) -> ExportStatus:
    job_id = read_export_id(export_id, owner_id, website_id)
    state, _ = await run_in_threadpool(get_export_result, job_id)
    return ExportStatus(status=state)


@router.get("/{export_id}/download", response_class=Response)
async def download_export(
    website_id: int,
    export_id: str,
    owner_id: OwnerId,
) -> Response:
    job_id = read_export_id(export_id, owner_id, website_id)
    state, content = await run_in_threadpool(get_export_result, job_id)

    if state == "failed":
        raise HTTPException(409, "Export failed. Request a new one.")
    if state != "ready" or content is None:
        raise HTTPException(409, "Export is still processing.")

    return Response(
        content=content,
        media_type="text/csv",
        headers={
            "Content-Disposition": f'attachment; filename="top-pages-{website_id}.csv"',
            "Cache-Control": "private, no-store",
        },
    )