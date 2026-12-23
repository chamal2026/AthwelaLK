"""API settings that are not about the database."""
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

PROJECT_ROOT = Path(__file__).resolve().parents[2]   # athwelalk-backend folder


class AppSettings(BaseSettings):
    APP_NAME: str = "AthwelaLK API"
    APP_VERSION: str = "1.0.0"
    API_PREFIX: str = "/api/v1"
    # Allowed browser origins (comma separated)
    CORS_ORIGINS: str = "http://localhost:4200,http://127.0.0.1:4200"

    # Sign-in
    SECRET_KEY: str = "dev-only-secret-change-me-before-real-use-0123456789"
    ACCESS_TOKEN_MINUTES: int = 60 * 8
    # First admin, created on start-up if missing
    ADMIN_EMAIL: str = "admin@athwelalk.lk"
    ADMIN_PASSWORD: str = "ChangeMe123!"

    # AI (Ollama + Llama 3.2)
    OLLAMA_URL: str = "http://127.0.0.1:11434"
    OLLAMA_MODEL: str = "llama3.2"
    OLLAMA_TIMEOUT: int = 90

    # Translation: auto | libretranslate | ollama | none
    TRANSLATION_PROVIDER: str = "auto"
    LIBRETRANSLATE_URL: str = ""          # e.g. http://127.0.0.1:5000 (free, self-hosted)
    LIBRETRANSLATE_API_KEY: str = ""

    # Documents
    STORAGE_DIR: str = "storage"          # downloaded and uploaded files live here
    MAX_UPLOAD_MB: int = 15
    FETCH_TIMEOUT: int = 15

    SEED_SAMPLE_KNOWLEDGE: bool = False   # True = add the sample services on startup

    model_config = SettingsConfigDict(
        env_file=PROJECT_ROOT / ".env",
        env_file_encoding="utf-8",
        extra="ignore",          # the database variables in .env belong to app/config.py
    )

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.CORS_ORIGINS.split(",") if origin.strip()]

    @property
    def storage_path(self) -> Path:
        path = Path(self.STORAGE_DIR)
        return path if path.is_absolute() else PROJECT_ROOT / path


app_settings = AppSettings()
