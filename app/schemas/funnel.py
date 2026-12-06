from typing import Annotated

from pydantic import AwareDatetime, BaseModel, Field, model_validator


class FunnelStep(BaseModel):
    event_name: str = Field(
        max_length=64,
        pattern=r"^(page_view|(click|custom)_[a-z][a-z0-9_]*)$",
    )
    page_path: str | None = Field(default=None, pattern=r"^/", max_length=1024)


class FunnelRequest(BaseModel):
    start: AwareDatetime
    end: AwareDatetime
    steps: Annotated[list[FunnelStep], Field(min_length=2, max_length=3)]

    @model_validator(mode="after")
    def check_dates(self):
        if self.start >= self.end:
            raise ValueError("start must be earlier than end")
        return self