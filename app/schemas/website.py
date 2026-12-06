from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, HttpUrl


class WebsiteCreate(BaseModel):
    url: HttpUrl


class WebsiteRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    domain: str
    public_id: UUID
    created_at: datetime
    verified_at: datetime | None