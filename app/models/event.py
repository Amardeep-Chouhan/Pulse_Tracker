from datetime import datetime
from uuid import UUID

from sqlalchemy import BigInteger, DateTime, ForeignKey, Index, String, UniqueConstraint, Uuid, func
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class Event(Base):
    __tablename__ = "events"
    __table_args__ = (
        UniqueConstraint("website_id", "event_id", name="uq_events_website_event_id"),
        Index("ix_events_website_occurred_at", "website_id", "occurred_at"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    website_id: Mapped[int] = mapped_column(ForeignKey("websites.id"))
    event_id: Mapped[UUID] = mapped_column(Uuid)
    event_name: Mapped[str] = mapped_column(String(64))
    page_path: Mapped[str] = mapped_column(String(1024))
    visitor_id: Mapped[UUID | None] = mapped_column(Uuid)
    session_id: Mapped[UUID | None] = mapped_column(Uuid)
    referrer_host: Mapped[str | None] = mapped_column(String(253))
    occurred_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    received_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
    )
    active_ms: Mapped[int | None] = mapped_column(BigInteger, nullable=True)