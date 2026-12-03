"""API settings that are not about the database.

Same idea as app/config.py: values come from the ".env" file, but every one of these
has a sensible default, so you only add a line to .env when you want to change it.

    CORS_ORIGINS=http://localhost:4200,http://127.0.0.1:4200
"""
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

PROJECT_ROOT = Path(__file__).resolve().parents[2]   # the athwelalk-backend folder


class AppSettings(BaseSettings):
    APP_NAME: str = "AthwelaLK API"
    APP_VERSION: str = "0.1.0"
    API_PREFIX: str = "/api/v1"
    # Addresses the Angular app is allowed to call the API from (comma separated).
    CORS_ORIGINS: str = "http://localhost:4200,http://127.0.0.1:4200"

    model_config = SettingsConfigDict(
        env_file=PROJECT_ROOT / ".env",
        env_file_encoding="utf-8",
        extra="ignore",          # the database variables in .env belong to app/config.py
    )

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.CORS_ORIGINS.split(",") if origin.strip()]


app_settings = AppSettings()
