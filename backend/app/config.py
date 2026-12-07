from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


# Locate the ReceiptWise project root.
PROJECT_ROOT = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    """
    Central application configuration.

    Values are loaded from environment variables
    and the project root .env file.
    """

    APP_NAME: str = "ReceiptWise"
    APP_ENV: str = "development"
    APP_DEBUG: bool = True

    DATABASE_URL: str

    SECRET_KEY: str

    GEMINI_API_KEY: str = ""

    MAX_UPLOAD_SIZE: int = 10 * 1024 * 1024

    UPLOAD_DIRECTORY: Path = PROJECT_ROOT / "storage" / "receipts"

    ALLOWED_UPLOAD_CONTENT_TYPES: list[str] = [
        "image/jpeg",
        "image/png",
        "application/pdf",
    ]

    model_config = SettingsConfigDict(
        env_file=PROJECT_ROOT / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )


# Shared application settings instance.
settings = Settings()