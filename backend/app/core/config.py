from functools import lru_cache
from pathlib import Path
from typing import Annotated, List, Optional

from pydantic import field_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict

ROOT_ENV_FILE = Path(__file__).resolve().parents[3] / ".env"
DEFAULT_CORS_ORIGINS: List[str] = [
    "http://localhost:5173",
    "http://localhost:5174",
    "http://127.0.0.1:5173",
    "http://127.0.0.1:5174",
]


def normalize_database_url(raw_url: str) -> str:
    """
    Ensure PostgreSQL connection strings explicitly use Psycopg 3 (postgresql+psycopg://)
    rather than SQLAlchemy's default psycopg2 dialect, while preserving SQLite and other URLs.
    """
    url = (raw_url or "").strip()
    if url.startswith("postgres://"):
        return "postgresql+psycopg://" + url[len("postgres://") :]
    if url.startswith("postgresql://"):
        return "postgresql+psycopg://" + url[len("postgresql://") :]
    if url.startswith("postgresql+psycopg2://"):
        return "postgresql+psycopg://" + url[len("postgresql+psycopg2://") :]
    return url


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    model_config = SettingsConfigDict(
        env_file=(".env", "../.env", str(ROOT_ENV_FILE)),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    APP_NAME: str = "The King Elite Arena - Sports Facility Management System"
    APP_ENV: str = "development"
    DEBUG: bool = True
    API_V1_PREFIX: str = "/api/v1"

    SECRET_KEY: str = "dev-only-change-in-production-64-char-secret-key"
    AADHAAR_ENCRYPTION_KEY: Optional[str] = None
    USER_BOOTSTRAP_SECRET: Optional[str] = None
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 480

    AUTH_RATE_LIMIT_MAX_ATTEMPTS: int = 10
    AUTH_RATE_LIMIT_WINDOW_SECONDS: int = 60

    DATABASE_URL: str = "postgresql+psycopg://postgres:postgres@localhost:5432/sports_facility"

    CORS_ORIGINS: Annotated[List[str], NoDecode] = DEFAULT_CORS_ORIGINS.copy()

    SEED_ADMIN_EMAIL: str = "admin@kingelitearena.com"
    SEED_ADMIN_PASSWORD: str = "Admin@12345"
    SEED_ADMIN_NAME: str = "Facility Admin"
    SEED_STAFF_EMAIL: str = "staff@kingelitearena.com"
    SEED_STAFF_PASSWORD: str = "Staff@12345"
    SEED_STAFF_NAME: str = "Front Desk Staff"

    BIOMETRIC_PROVIDER: str = "mock"
    BIOMETRIC_BRIDGE_URL: str = "http://localhost:8090"
    BIOMETRIC_BRIDGE_API_KEY: str = "dev-bridge-secret-key"

    NOTIFICATION_PROVIDER: str = "mock"
    SMS_API_KEY: str = "dev-mock-sms-key"
    WHATSAPP_API_KEY: str = "dev-mock-whatsapp-key"
    NOTIFICATION_SENDER_ID: str = "KINGARENA"

    @field_validator("DATABASE_URL", mode="before")
    @classmethod
    def normalize_postgres_driver(cls, value: object) -> str:
        if isinstance(value, str):
            return normalize_database_url(value)
        return str(value)

    @field_validator("CORS_ORIGINS", mode="before")
    @classmethod
    def parse_cors_origins(cls, value: object) -> List[str]:
        if isinstance(value, str):
            origins = [origin.strip() for origin in value.split(",") if origin.strip()]
            return origins or DEFAULT_CORS_ORIGINS.copy()
        if isinstance(value, list):
            origins = [str(origin).strip() for origin in value if str(origin).strip()]
            return origins or DEFAULT_CORS_ORIGINS.copy()
        return DEFAULT_CORS_ORIGINS.copy()


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
