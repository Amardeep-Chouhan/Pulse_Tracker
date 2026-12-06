from typing import Annotated
from urllib.parse import urlsplit

from app.api.budgets import consume, peer
from fastapi import Request, APIRouter, Depends, Header, HTTPException
from sqlalchemy import select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db
from app.models.event import Event
from app.models.website import Website
from app.schemas.event import EventCreate

router = APIRouter(prefix="/api/v1", tags=["Events"])


@router.post("/collect")
async def collect_event(
    payload: EventCreate,
    request: Request,
    db: Annotated[AsyncSession, Depends(get_db)],
    origin: Annotated[str | None, Header()] = None,
    
) -> dict[str, str]:
    await consume("collect:ip", peer(request), 120, 10)
    website = await db.scalar(
        select(Website).where(Website.public_id == payload.website_public_id)
    )
    if website is None:
        raise HTTPException(status_code=404, detail="Website not found")
    if website.verified_at is None:
        raise HTTPException(status_code=403, detail="Website is not verified")

    try:
        source = urlsplit(origin or "")
        _ = source.port
        if source.username is not None or source.path or source.query or source.fragment:
            raise ValueError
        source_host = (source.hostname or "").rstrip(".")
    except ValueError:
        raise HTTPException(status_code=403, detail="Invalid origin") from None

    if source.scheme not in {"http", "https"} or source_host != website.domain:
        raise HTTPException(status_code=403, detail="Origin does not match website")
    
    if payload.active_ms is not None and payload.event_name != "page_view":
        raise HTTPException(422, "Active time is only valid for page views")
    await consume("collect:site", str(website.id), 1500, 10)
    statement = (
        insert(Event).values(
            website_id=website.id,
            event_id=payload.event_id,
            event_name=payload.event_name,
            page_path=payload.page_path,
            occurred_at=payload.occurred_at,
            visitor_id=payload.visitor_id,
            session_id=payload.session_id,
            referrer_host=payload.referrer_host,
            active_ms=payload.active_ms,
        )
        .on_conflict_do_nothing(constraint="uq_events_website_event_id")
        .returning(Event.id)
    )
    
    inserted_id = await db.scalar(statement)

    if inserted_id is None and payload.active_ms is not None:
        # Only advance the measurement for this exact original page view.
        await db.execute(
            update(Event)
            .where(
                Event.website_id == website.id,
                Event.event_id == payload.event_id,
                Event.event_name == "page_view",
                Event.page_path == payload.page_path,
                Event.occurred_at == payload.occurred_at,
                Event.visitor_id.is_not_distinct_from(payload.visitor_id),
                Event.session_id.is_not_distinct_from(payload.session_id),
                (Event.active_ms.is_(None)) | (Event.active_ms < payload.active_ms),
            )
            .values(active_ms=payload.active_ms)
        )

    await db.commit()
    return {"status": "accepted" if inserted_id is not None else "duplicate"}