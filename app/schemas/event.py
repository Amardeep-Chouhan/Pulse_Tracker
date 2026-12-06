from datetime import UTC, datetime, timedelta
import re
from ipaddress import ip_address
from pydantic import field_validator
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
    active_ms: int | None = Field(default=None, ge=0, le=86_400_000, strict=True)

    @field_validator("occurred_at")
    @classmethod
    def plausible_time(cls, value: datetime) -> datetime:
        now = datetime.now(UTC)
        if not now - timedelta(days=7) <= value <= now + timedelta(minutes=5):
            raise ValueError("Event outside the accepted time window")
        return value

    @field_validator("referrer_host")
    @classmethod
    def valid_host(cls, value: str | None) -> str | None:
        if value is None:
            return None
        host = value.lower().removesuffix(".")
        try:
            return str(ip_address(host))
        except ValueError:
            pass
        if host.startswith("[") and host.endswith("]") and ":" in host:
            return str(ip_address(host[1:-1]))
        if not all(re.fullmatch(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?", part)
                   for part in host.split(".")):
            raise ValueError("Expected a hostname")
        return host
