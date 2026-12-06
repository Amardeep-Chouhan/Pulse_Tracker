from typing import Literal
from pydantic_settings import BaseSettings, SettingsConfigDict
from pydantic import Field, SecretStr


class Settings(BaseSettings):
    app_name: str = "PulseTrack API"
    app_version: str = "0.1.0"
    environment: Literal["development", "test", "production"]
    jwt_secret: SecretStr = Field(min_length=32)

    database_url: str
    redis_url: str

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        env_prefix="PULSETRACK_",
        extra="ignore",
    )


settings = Settings()