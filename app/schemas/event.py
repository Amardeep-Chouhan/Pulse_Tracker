from uuid import UUID

from pydantic import AwareDatetime, BaseModel, Field


class EventCreate(BaseModel):
    website_public_id: UUID
    event_id: UUID
    event_name: str = Field(
    default="page_view",
    max_length=64,
    pattern=r"^(page_view|(click|custom)_[a-z][a-z0-9_]*)$",)
    page_path: str = Field(max_length=1024, pattern=r"^/[^?#\x00-\x20\x7f]*$")
    occurred_at: AwareDatetime
    visitor_id: UUID | None = None
    session_id: UUID | None = None
    referrer_host: str | None = Field(default=None, max_length=253)
    active_ms: int | None = Field(default=None, ge=0, le=9_007_199_254_740_991)