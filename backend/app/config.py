from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


PROJECT_ROOT = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    APP_NAME: str = "LifeOS AI"
    APP_VERSION: str = "0.1.0"
    APP_ENV: str = "development"
    DEBUG: bool = False

    DB_HOST: str = "localhost"
    DB_PORT: int = 5434
    DB_NAME: str = "lifeos_db"
    DB_USER: str = "lifeos_user"
    DB_PASSWORD: str
    DATABASE_URL: str | None = None

    jwt_secret_key: str
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 60

    CORS_ORIGINS: str = "http://localhost:5173,http://127.0.0.1:5173"
    RATE_LIMIT_ENABLED: bool = True
    RATE_LIMIT_REQUESTS_PER_MINUTE: int = Field(default=120, ge=1)
    AUTH_RATE_LIMIT_REQUESTS_PER_MINUTE: int = Field(default=20, ge=1)
    METRICS_ENABLED: bool = True

    SMTP_HOST: str | None = None
    SMTP_PORT: int = Field(default=587, ge=1, le=65535)
    SMTP_USERNAME: str | None = None
    SMTP_PASSWORD: str | None = None
    SMTP_FROM_EMAIL: str | None = None
    SMTP_USE_TLS: bool = True
    REMINDER_POLL_SECONDS: int = Field(default=60, gt=0)

    GROQ_API_KEY: str | None = None
    GROQ_MODEL: str = "llama-3.3-70b-versatile"
    EMBEDDING_MODEL: str = "BAAI/bge-small-en-v1.5"
    DOCUMENT_MAX_UPLOAD_BYTES: int = Field(default=10_485_760, gt=0)
    DOCUMENT_MAX_PAGES: int = Field(default=250, gt=0)
    DOCUMENT_CHUNK_SIZE: int = Field(default=900, ge=200, le=4000)
    DOCUMENT_CHUNK_OVERLAP: int = Field(default=150, ge=0, le=1000)
    DOCUMENT_MAX_CHUNKS: int = Field(default=500, gt=0)
    KNOWLEDGE_TOP_K: int = Field(default=5, ge=1, le=20)

    model_config = SettingsConfigDict(
        env_file=PROJECT_ROOT / ".env",
        env_file_encoding="utf-8",
        extra="ignore"
    )

    @property
    def debug_enabled(self) -> bool:
        return self.DEBUG and self.APP_ENV.casefold() == "development"

    @property
    def cors_origins_list(self) -> list[str]:
        origins = [origin.strip() for origin in self.CORS_ORIGINS.split(",") if origin.strip()]
        if self.APP_ENV.casefold() == "production" and "*" in origins:
            return [origin for origin in origins if origin != "*"]
        return origins


settings = Settings()
