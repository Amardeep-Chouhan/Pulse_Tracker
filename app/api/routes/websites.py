from typing import Annotated
from secrets import token_urlsafe

from fastapi import APIRouter, Depends, HTTPException, status,Query
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession
from app.schemas.funnel import FunnelRequest
from app.api.dependencies import get_current_user
from app.db.session import get_db
from app.models.user import User
from app.models.website import Website
from app.schemas.website import WebsiteCreate, WebsiteRead
from app.core.file_verification import check_verification_file
from app.models.event import Event

from datetime import datetime
from datetime import date, timedelta
from sqlalchemy import Date
from pydantic import AwareDatetime
from sqlalchemy import text

import dns.asyncresolver
from dns.exception import DNSException
from dns.resolver import NoAnswer, NXDOMAIN
from sqlalchemy import func, select, update

router = APIRouter(prefix="/api/v1/websites", tags=["Websites"])




@router.post("", response_model=WebsiteRead, status_code=status.HTTP_201_CREATED)
async def create_website(
    payload: WebsiteCreate,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> WebsiteRead:
    domain = (payload.url.host or "").rstrip(".").lower()
    if not domain or len(domain) > 253:
        raise HTTPException(status_code=422, detail="Invalid website domain")

    statement = (
        insert(Website)
        .values(owner_id=current_user.id, domain=domain)
        .on_conflict_do_nothing(constraint="uq_websites_owner_domain")
        .returning(Website)
    )
    result = await db.execute(statement)
    website = result.scalar_one_or_none()

    if website is None:
        await db.rollback()
        raise HTTPException(status_code=409, detail="Website already registered")

    await db.commit()
    return WebsiteRead.model_validate(website)





@router.get("", response_model=list[WebsiteRead])
async def list_websites(
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> list[WebsiteRead]:
    websites = await db.scalars(
        select(Website).where(Website.owner_id == current_user.id).order_by(Website.id)
    )
    return [WebsiteRead.model_validate(website) for website in websites]






@router.post("/{website_id}/verification-challenge")
async def create_verification_challenge(
    website_id: int,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> dict[str, str]:
    website = await db.scalar(
        select(Website)
        .where(Website.id == website_id, Website.owner_id == current_user.id)
        .with_for_update()
    )
    if website is None:
        raise HTTPException(status_code=404, detail="Website not found")

    if website.verification_token is None:
        website.verification_token = token_urlsafe(32)

    expected_value = f"pulsetrack-verification={website.verification_token}"

    instructions = {
        "record_type": "TXT",
        "record_name": f"_pulsetrack.{website.domain}",
        "record_value": expected_value,
        "file_name": "pulsetrack-verify.txt",
        "file_url": f"https://{website.domain}/pulsetrack-verify.txt",
        "file_content": expected_value,
    }
    await db.commit()
    return instructions



async def mark_website_verified(
    db: AsyncSession,
    website_id: int,
    owner_id: int,
    token: str,
) -> datetime:
    statement = (
        update(Website)
        .where(
            Website.id == website_id,
            Website.owner_id == owner_id,
            Website.verification_token == token,
        )
        .values(verified_at=func.coalesce(Website.verified_at, func.now()))
        .returning(Website.verified_at)
    )

    verified_at = await db.scalar(statement)
    if verified_at is None:
        raise HTTPException(
            status_code=409,
            detail="Verification changed. Try again.",
        )

    await db.commit()
    return verified_at





@router.post("/{website_id}/verify")
async def verify_website(
    website_id: int,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> dict[str, datetime]:
    website = await db.scalar(
        select(Website).where(
            Website.id == website_id,
            Website.owner_id == current_user.id,
        )
    )
    if website is None:
        raise HTTPException(status_code=404, detail="Website not found")

    if website.verified_at is not None:
        return {"verified_at": website.verified_at}

    token = website.verification_token
    if token is None:
        raise HTTPException(
            status_code=409, detail="Generate a verification challenge first"
        )

    record_name = f"_pulsetrack.{website.domain}."
    expected_value = f"pulsetrack-verification={token}".encode("ascii")

    try:
        records = await dns.asyncresolver.resolve(record_name, "TXT", lifetime=4)
    except (NXDOMAIN, NoAnswer):
        raise HTTPException(status_code=409, detail="TXT record not found") from None
    except DNSException:
        raise HTTPException(status_code=503, detail="DNS lookup failed. Try again.") from None

    if not any(b"".join(record.strings) == expected_value for record in records):
        raise HTTPException(status_code=409, detail="TXT value does not match")

    verified_at = await mark_website_verified(db, website_id, current_user.id, token)
    return {"verified_at": verified_at}







@router.post("/{website_id}/verify-file")
async def verify_website_file(
    website_id: int,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> dict[str, datetime]:
    website = await db.scalar(
        select(Website).where(
            Website.id == website_id,
            Website.owner_id == current_user.id,
        )
    )
    if website is None:
        raise HTTPException(404, "Website not found")

    if website.verified_at is not None:
        return {"verified_at": website.verified_at}

    token = website.verification_token
    if token is None:
        raise HTTPException(409, "Generate a verification challenge first")

    await check_verification_file(website.domain, token)
    verified_at = await mark_website_verified(db, website_id, current_user.id, token)
    return {"verified_at": verified_at}





@router.get("/{website_id}/analytics/events")
async def get_event_counts(
    website_id: int,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
    page_path: str | None = None,
    start: AwareDatetime | None = None,
    end: AwareDatetime | None = None,
) -> dict[str, int]:
    owned_site_id = await db.scalar(
        select(Website.id).where(
            Website.id == website_id,
            Website.owner_id == current_user.id,
        )
    )
    if owned_site_id is None:
        raise HTTPException(status_code=404, detail="Website not found")

    statement = (
        select(Event.event_name, func.count())
        .where(Event.website_id == owned_site_id)
        .group_by(Event.event_name)
        .order_by(Event.event_name)
    )
    if page_path is not None:
        statement = statement.where(Event.page_path == page_path)

    rows = await db.execute(statement)
    if start is not None and end is not None and start >= end:
        raise HTTPException(status_code=422, detail="start must be earlier than end")

    if start is not None:
        statement = statement.where(Event.occurred_at >= start)

    if end is not None:
        statement = statement.where(Event.occurred_at < end)
    return {name: total for name, total in rows}


@router.get("/{website_id}/analytics/top-pages")
async def get_top_pages(
    website_id: int,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
    limit: Annotated[int, Query(ge=1, le=100)] = 10,
    start: AwareDatetime | None = None,
    end: AwareDatetime | None = None,
):
    owned_site_id = await db.scalar(
        select(Website.id).where(
            Website.id == website_id,
            Website.owner_id == current_user.id,
        )
    )
    if owned_site_id is None:
        raise HTTPException(404, "Website not found")

    if start is not None and end is not None and start >= end:
        raise HTTPException(422, "start must be earlier than end")

    views = func.count().label("views")
    statement = select(Event.page_path, views).where(
        Event.website_id == owned_site_id,
        Event.event_name == "page_view",
    )

    if start is not None:
        statement = statement.where(Event.occurred_at >= start)
    if end is not None:
        statement = statement.where(Event.occurred_at < end)

    statement = (
        statement.group_by(Event.page_path)
        .order_by(views.desc(), Event.page_path.asc())
        .limit(limit)
    )

    rows = (await db.execute(statement)).mappings().all()
    return [dict(row) for row in rows]



@router.get("/{website_id}/analytics/overview")
async def get_audience_overview(
    website_id: int,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
    start: AwareDatetime | None = None,
    end: AwareDatetime | None = None,
) -> dict[str, int]:
    owned_site_id = await db.scalar(
        select(Website.id).where(
            Website.id == website_id,
            Website.owner_id == current_user.id,
        )
    )
    if owned_site_id is None:
        raise HTTPException(404, "Website not found")

    if start is not None and end is not None and start >= end:
        raise HTTPException(422, "start must be earlier than end")

    statement = select(
        func.count().filter(Event.event_name == "page_view").label("page_views"),
        func.count(Event.visitor_id.distinct()).label("unique_visitors"),
        func.count(Event.session_id.distinct()).label("sessions"),
    ).where(Event.website_id == owned_site_id)

    if start is not None:
        statement = statement.where(Event.occurred_at >= start)
    if end is not None:
        statement = statement.where(Event.occurred_at < end)

    result = await db.execute(statement)
    return dict(result.mappings().one())



@router.get("/{website_id}/analytics/visitors")
async def get_visitor_breakdown(
    website_id: int,
    start: AwareDatetime,
    end: AwareDatetime,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> dict[str, int]:
    owned_site_id = await db.scalar(
        select(Website.id).where(
            Website.id == website_id,
            Website.owner_id == current_user.id,
        )
    )
    if owned_site_id is None:
        raise HTTPException(404, "Website not found")

    if start >= end:
        raise HTTPException(422, "start must be earlier than end")

    # One row per visitor who had activity in [start, end).
    # Earlier events remain available when calculating first_seen.
    active_visitors = (
        select(
            Event.visitor_id,
            func.min(Event.occurred_at).label("first_seen"),
        )
        .where(
            Event.website_id == owned_site_id,
            Event.visitor_id.is_not(None),
            Event.occurred_at < end,
        )
        .group_by(Event.visitor_id)
        .having(func.max(Event.occurred_at) >= start)
        .subquery()
    )

    first_seen = active_visitors.c.first_seen
    statement = select(
        func.count().label("unique_visitors"),
        func.count().filter(first_seen >= start).label("new_visitors"),
        func.count().filter(first_seen < start).label("returning_visitors"),
    ).select_from(active_visitors)

    result = await db.execute(statement)
    return dict(result.mappings().one())



@router.get("/{website_id}/analytics/daily")
async def get_daily_traffic(
    website_id: int,
    start_date: date,
    end_date: date,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> list[dict[str, int | str]]:
    owned_site_id = await db.scalar(
        select(Website.id).where(
            Website.id == website_id,
            Website.owner_id == current_user.id,
        )
    )
    if owned_site_id is None:
        raise HTTPException(404, "Website not found")

    # Both inputs are UTC calendar dates. Include both dates in the report.
    number_of_days = (end_date - start_date).days + 1
    if not 1 <= number_of_days <= 366 or end_date == date.max:
        raise HTTPException(422, "Choose a date range of 1 to 366 days")

    from datetime import UTC, datetime, time

    start = datetime.combine(start_date, time.min, tzinfo=UTC)
    end = datetime.combine(end_date + timedelta(days=1), time.min, tzinfo=UTC)

    day = func.timezone("UTC", Event.occurred_at).cast(Date).label("day")
    statement = (
        select(
            day,
            func.count().filter(Event.event_name == "page_view").label("page_views"),
            func.count(Event.visitor_id.distinct()).label("unique_visitors"),
            func.count(Event.session_id.distinct()).label("sessions"),
        )
        .where(
            Event.website_id == owned_site_id,
            Event.occurred_at >= start,
            Event.occurred_at < end,
        )
        .group_by(day)
    )

    rows = (await db.execute(statement)).mappings().all()
    counts_by_day = {row["day"]: row for row in rows}

    report = []
    for offset in range(number_of_days):
        current_day = start_date + timedelta(days=offset)
        counts = counts_by_day.get(current_day, {})
        report.append({
            "date": current_day.isoformat(),
            "page_views": counts.get("page_views", 0),
            "unique_visitors": counts.get("unique_visitors", 0),
            "sessions": counts.get("sessions", 0),
        })

    return report

@router.get("/{website_id}/analytics/session-report")
async def get_session_report(
    website_id: int,
    start: AwareDatetime,
    end: AwareDatetime,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    owned_site_id = await db.scalar(
        select(Website.id).where(
            Website.id == website_id,
            Website.owner_id == current_user.id,
        )
    )
    if owned_site_id is None:
        raise HTTPException(404, "Website not found")

    if start >= end:
        raise HTTPException(422, "start must be earlier than end")

    statement = text("""
        WITH ranked_events AS (
            SELECT
                session_id,
                occurred_at,
                page_path,
                referrer_host,
                ROW_NUMBER() OVER (
                    PARTITION BY session_id
                    ORDER BY occurred_at, id
                ) AS first_rank,
                ROW_NUMBER() OVER (
                    PARTITION BY session_id
                    ORDER BY occurred_at DESC, id DESC
                ) AS last_rank
            FROM events
            WHERE website_id = :website_id
              AND session_id IS NOT NULL
              AND occurred_at < :end
        ),
        sessions AS (
            SELECT
                session_id,
                MIN(occurred_at) AS started_at,
                MAX(referrer_host) FILTER (WHERE first_rank = 1) AS source,
                MAX(page_path) FILTER (WHERE first_rank = 1) AS entry_page,
                MAX(page_path) FILTER (WHERE last_rank = 1) AS exit_page
            FROM ranked_events
            GROUP BY session_id
        )
        SELECT item.report, item.label, COUNT(*) AS sessions
        FROM sessions
        CROSS JOIN LATERAL (
            VALUES
                ('sources', COALESCE(NULLIF(source, ''), 'Direct / unknown')),
                ('entry_pages', entry_page),
                ('exit_pages', exit_page)
        ) AS item(report, label)
        WHERE started_at >= :start
        GROUP BY item.report, item.label
        ORDER BY item.report, sessions DESC, item.label
    """)

    rows = await db.execute(
        statement,
        {"website_id": owned_site_id, "start": start, "end": end},
    )

    report = {"sources": [], "entry_pages": [], "exit_pages": []}
    for row in rows.mappings():
        report[row["report"]].append({
            "label": row["label"],
            "sessions": row["sessions"],
        })

    return report



@router.get("/{website_id}/analytics/engagement")
async def get_page_engagement(
    website_id: int,
    start: AwareDatetime,
    end: AwareDatetime,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    owned_site_id = await db.scalar(
        select(Website.id).where(
            Website.id == website_id,
            Website.owner_id == current_user.id,
        )
    )
    if owned_site_id is None:
        raise HTTPException(404, "Website not found")
    if start >= end:
        raise HTTPException(422, "start must be earlier than end")

    statement = (
        select(
            Event.page_path,
            func.count().label("page_views"),
            func.count(Event.active_ms).label("measured_views"),
            func.avg(Event.active_ms).label("average_ms"),
        )
        .where(
            Event.website_id == owned_site_id,
            Event.event_name == "page_view",
            Event.occurred_at >= start,
            Event.occurred_at < end,
        )
        .group_by(Event.page_path)
        .order_by(Event.page_path)
    )

    rows = (await db.execute(statement)).mappings()
    return [
        {
            "page_path": row["page_path"],
            "page_views": row["page_views"],
            "measured_views": row["measured_views"],
            "average_active_seconds": (
                round(float(row["average_ms"]) / 1000, 2)
                if row["average_ms"] is not None
                else None
            ),
        }
        for row in rows
    ]


@router.post("/{website_id}/analytics/funnel")
async def get_funnel(
    website_id: int,
    payload: FunnelRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    owned_site_id = await db.scalar(
        select(Website.id).where(
            Website.id == website_id,
            Website.owner_id == current_user.id,
        )
    )
    if owned_site_id is None:
        raise HTTPException(404, "Website not found")

    params = {
        "website_id": owned_site_id,
        "start": payload.start,
        "end": payload.end,
    }

    # Each step keeps the earliest qualifying event for each session.
    # The next step must occur after that event in the same session.
    queries = []
    counts = []

    for index, step in enumerate(payload.steps, start=1):
        name = f"step_{index}"
        params[f"event_{index}"] = step.event_name

        filters = [
            "e.website_id = :website_id",
            "e.session_id IS NOT NULL",
            "e.occurred_at >= :start",
            "e.occurred_at < :end",
            f"e.event_name = :event_{index}",
        ]
        if step.page_path is not None:
            params[f"path_{index}"] = step.page_path
            filters.append(f"e.page_path = :path_{index}")

        previous_join = ""
        if index > 1:
            previous_join = (
                f"JOIN step_{index - 1} p ON p.session_id = e.session_id"
            )
            filters.append("(e.occurred_at, e.id) > (p.occurred_at, p.id)")

        queries.append(f"""
            {name} AS (
                SELECT DISTINCT ON (e.session_id)
                    e.session_id, e.occurred_at, e.id
                FROM events e
                {previous_join}
                WHERE {" AND ".join(filters)}
                ORDER BY e.session_id, e.occurred_at, e.id
            )
        """)
        counts.append(f"(SELECT COUNT(*) FROM {name}) AS {name}")

    # SQL structure comes from the bounded step indexes.
    # All client-supplied values are bound parameters.
    sql = "WITH " + ", ".join(queries) + " SELECT " + ", ".join(counts)
    row = (await db.execute(text(sql), params)).mappings().one()

    stages = []
    previous_count = None

    for index, step in enumerate(payload.steps, start=1):
        count = row[f"step_{index}"]
        stages.append({
            "event_name": step.event_name,
            "page_path": step.page_path,
            "sessions": count,
            "dropped_from_previous": (
                None if previous_count is None else previous_count - count
            ),
        })
        previous_count = count

    eligible = stages[0]["sessions"]
    converted = stages[-1]["sessions"]

    return {
        "steps": stages,
        "eligible_sessions": eligible,
        "converted_sessions": converted,
        "conversion_percent": round(100 * converted / eligible, 2) if eligible else None,
    }


@router.get("/{website_id}/analytics/bounce-rate")
async def get_bounce_rate(
    website_id: int,
    start: AwareDatetime,
    end: AwareDatetime,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    owned_site_id = await db.scalar(
        select(Website.id).where(
            Website.id == website_id,
            Website.owner_id == current_user.id,
        )
    )
    if owned_site_id is None:
        raise HTTPException(404, "Website not found")

    if start >= end:
        raise HTTPException(422, "start must be earlier than end")

    statement = text("""
        WITH candidates AS (
            SELECT DISTINCT session_id
            FROM events
            WHERE website_id = :website_id
              AND session_id IS NOT NULL
              AND occurred_at >= :start
              AND occurred_at < :end
              AND occurred_at <= CURRENT_TIMESTAMP
        ),
        session_totals AS (
            SELECT
                e.session_id,
                MIN(e.occurred_at) AS started_at,
                MAX(e.occurred_at) AS last_event_at,
                COUNT(*) FILTER (
                    WHERE e.event_name = 'page_view'
                ) AS page_views,
                COUNT(*) FILTER (
                    WHERE e.event_name <> 'page_view'
                ) AS actions
            FROM events e
            JOIN candidates c ON c.session_id = e.session_id
            WHERE e.website_id = :website_id
              AND e.occurred_at <= CURRENT_TIMESTAMP
            GROUP BY e.session_id
        ),
        eligible_sessions AS (
            SELECT
                page_views,
                actions,
                last_event_at <= CURRENT_TIMESTAMP - INTERVAL '30 minutes'
                    AS completed
            FROM session_totals
            WHERE started_at >= :start
              AND started_at < :end
              AND page_views > 0
        )
        SELECT
            COUNT(*) FILTER (WHERE completed) AS completed_sessions,
            COUNT(*) FILTER (WHERE NOT completed) AS open_sessions,
            COUNT(*) FILTER (
                WHERE completed AND page_views = 1 AND actions = 0
            ) AS bounced_sessions
        FROM eligible_sessions
    """)

    result = await db.execute(
        statement,
        {"website_id": owned_site_id, "start": start, "end": end},
    )
    counts = result.mappings().one()
    completed = counts["completed_sessions"]
    bounced = counts["bounced_sessions"]

    return {
        "completed_sessions": completed,
        "open_sessions": counts["open_sessions"],
        "bounced_sessions": bounced,
        "bounce_rate_percent": (
            round(100 * bounced / completed, 2) if completed else None
        ),
    }



@router.get("/{website_id}/analytics/comparison")
async def compare_periods(
    website_id: int,
    start: AwareDatetime,
    end: AwareDatetime,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    if start >= end:
        raise HTTPException(422, "start must be earlier than end")

    try:
        previous_start = start - (end - start)
    except OverflowError:
        raise HTTPException(422, "Previous period is outside the supported dates")

    async def read_period(period_start: datetime, period_end: datetime):
        args = {
            "website_id": website_id,
            "start": period_start,
            "end": period_end,
            "current_user": current_user,
            "db": db,
        }
        overview = await get_audience_overview(**args)
        bounce = await get_bounce_rate(**args)
        return {
            "start": period_start,
            "end": period_end,
            **overview,
            **bounce,
        }

    current = await read_period(start, end)
    previous = await read_period(previous_start, start)

    changes = {}
    for metric in ("page_views", "unique_visitors", "sessions"):
        difference = current[metric] - previous[metric]
        baseline = previous[metric]
        changes[metric] = {
            "difference": difference,
            "percent_change": (
                round(100 * difference / baseline, 2) if baseline else None
            ),
        }

    current_rate = current["bounce_rate_percent"]
    previous_rate = previous["bounce_rate_percent"]
    changes["bounce_rate"] = {
        "percentage_point_change": (
            round(current_rate - previous_rate, 2)
            if current_rate is not None and previous_rate is not None
            else None
        )
    }

    return {
        "current": current,
        "previous": previous,
        "changes": changes,
    }

