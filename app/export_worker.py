import asyncio
import csv
import io
import os
from datetime import datetime

import asyncpg
from celery import Celery

redis_url = os.environ.get("PULSETRACK_REDIS_URL", "redis://localhost:6379/0")

celery_app = Celery("pulsetrack_exports", broker=redis_url, backend=redis_url)
celery_app.conf.update(
    task_default_queue="exports",
    task_serializer="json",
    result_serializer="json",
    accept_content=["json"],
    result_expires=900,
)


async def build_top_pages_csv(
    website_id: int,
    start: datetime,
    end: datetime,
    limit: int,
) -> str:
    connection = await asyncpg.connect(
        host=os.environ["PGHOST"],
        port=int(os.environ["PGPORT"]),
        database=os.environ["PGDATABASE"],
        user=os.environ["PGUSER"],
        password=os.environ["PGPASSWORD"],
        timeout=10,
    )

    try:
        rows = await connection.fetch(
            """
            SELECT page_path, COUNT(*) AS views
            FROM events
            WHERE website_id = $1
              AND event_name = 'page_view'
              AND occurred_at >= $2
              AND occurred_at < $3
            GROUP BY page_path
            ORDER BY views DESC, page_path ASC
            LIMIT $4
            """,
            website_id,
            start,
            end,
            limit,
            timeout=30,
        )
    finally:
        await connection.close()

    output = io.StringIO(newline="")
    writer = csv.writer(output)
    writer.writerow(["page_path", "views"])
    for row in rows:
        writer.writerow([row["page_path"], row["views"]])
    return output.getvalue()


@celery_app.task(name="pulsetrack.export_top_pages")
def export_top_pages(
    website_id: int,
    start_iso: str,
    end_iso: str,
    limit: int = 10,
) -> str:
    start = datetime.fromisoformat(start_iso)
    end = datetime.fromisoformat(end_iso)

    if start.tzinfo is None or end.tzinfo is None:
        raise ValueError("Include a timezone in both dates.")
    if start >= end or not 1 <= limit <= 100:
        raise ValueError("Use a valid date range and a limit from 1 to 100.")

    return asyncio.run(build_top_pages_csv(website_id, start, end, limit))