from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy.engine import URL

PROJECT_ROOT = Path(__file__).resolve().parents[1]


class Settings(BaseSettings):
    # --- Database settings (names match .env.example) ---
    # No defaults on purpose: every value comes from the ".env" file.
    DB_CONNECTION: str      # e.g. postgresql
    POSTGRES_DB: str
    POSTGRES_USERNAME: str
    POSTGRES_PASSWORD: str
    DB_HOST: str
    DB_PORT: int

    model_config = SettingsConfigDict(
        env_file=PROJECT_ROOT / ".env",
        env_file_encoding="utf-8",
        extra="ignore",          # ignore unrelated variables in .env
    )

    @property
    def SQLALCHEMY_DATABASE_URL(self) -> URL:
        # .env may say "postgresql", "postgres" or "postgresql+psycopg2". Only psycopg 3 is
        # installed (requirements.txt), so every PostgreSQL value maps to "postgresql+psycopg".
        name = self.DB_CONNECTION.strip().lower()
        driver = "postgresql+psycopg" if name.startswith(("postgres",)) else self.DB_CONNECTION.strip()
        # URL.create() safely escapes special characters in the password.
        return URL.create(
            drivername=driver,
            username=self.POSTGRES_USERNAME,
            password=self.POSTGRES_PASSWORD,
            host=self.DB_HOST,
            port=self.DB_PORT,
            database=self.POSTGRES_DB,
        )


settings = Settings()