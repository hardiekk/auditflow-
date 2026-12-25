from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

_ENV_FILE = str(Path(__file__).resolve().parents[2] / ".env")


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=_ENV_FILE,
        env_file_encoding="utf-8",
        extra="ignore",
    )

    APP_NAME: str = "AuditFlow AI"
    APP_ENV: Literal["development", "test", "production"] = "development"
    API_V1_PREFIX: str = "/api/v1"
    SECRET_KEY: str = "dev-only-insecure-secret-key-replace-in-production-32chars"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60
    REFRESH_TOKEN_EXPIRE_DAYS: int = 7

    CORS_ORIGINS: str = "http://localhost:3000"

    DATABASE_URL: str = "sqlite:///./auditflow_local.db"
    REDIS_URL: str = ""

    STORAGE_BACKEND: Literal["local"] = "local"
    STORAGE_LOCAL_PATH: str = "./storage_data"
    MAX_UPLOAD_SIZE_MB: int = 25
    MAX_PDF_PAGES: int = 100

    AI_PROVIDER: Literal["none", "gemini", "ollama", "openrouter"] = "none"
    GEMINI_API_KEY: str = ""
    GEMINI_MODEL: str = "gemini-2.5-flash"
    OPENROUTER_API_KEY: str = ""
    OPENROUTER_BASE_URL: str = "https://openrouter.ai/api/v1"
    OPENROUTER_MODEL: str = "openai/gpt-4o-mini"
    OPENROUTER_APP_NAME: str = "AuditFlow AI"
    OLLAMA_BASE_URL: str = "http://localhost:11434"
    OLLAMA_MODEL: str = "llama3.2"
    GOOGLE_MAPS_API_KEY: str = ""
    OSRM_BASE_URL: str = "https://router.project-osrm.org"
    OSRM_ENABLED: bool = True
    AI_TIMEOUT_SECONDS: int = 30
    AI_MAX_RETRIES: int = 2

    WORKER_CONCURRENCY: int = 2
    JOB_TIMEOUT_SECONDS: int = 120
    RATE_LIMIT_PER_MINUTE: int = 600

    @field_validator("CORS_ORIGINS")
    @classmethod
    def normalize_cors(cls, v: str) -> str:
        return v.strip()

    @property
    def cors_origins_list(self) -> list[str]:
        return [origin.strip() for origin in self.CORS_ORIGINS.split(",") if origin.strip()]

    @property
    def storage_path(self) -> Path:
        path = Path(self.STORAGE_LOCAL_PATH).resolve()
        path.mkdir(parents=True, exist_ok=True)
        return path


@lru_cache
def get_settings() -> Settings:
    return Settings()


def validate_production_readiness(settings: Settings | None = None) -> dict:
    """Audit environment readiness for production without exposing any secret values."""
    cfg = settings or get_settings()
    warnings: list[str] = []
    blockers: list[str] = []

    if "replace-in-production" in cfg.SECRET_KEY or len(cfg.SECRET_KEY) < 32:
        msg = "SECRET_KEY is using a development default or is shorter than 32 characters."
        if cfg.APP_ENV == "production":
            blockers.append(msg)
        else:
            warnings.append(msg)

    is_postgres = cfg.DATABASE_URL.startswith("postgresql")
    if not is_postgres:
        msg = "DATABASE_URL is SQLite; PostgreSQL is required for multi-worker production deployment."
        if cfg.APP_ENV == "production":
            blockers.append(msg)
        else:
            warnings.append(msg)

    if not cfg.REDIS_URL:
        msg = "REDIS_URL is not configured; rate limiting and worker queue fall back to single-process memory."
        if cfg.APP_ENV == "production":
            blockers.append(msg)
        else:
            warnings.append(msg)

    if "*" in cfg.cors_origins_list:
        blockers.append("CORS_ORIGINS must not contain wildcard '*' in production.")

    if cfg.AI_PROVIDER == "openrouter" and not cfg.OPENROUTER_API_KEY:
        warnings.append("AI_PROVIDER=openrouter is selected but OPENROUTER_API_KEY is missing.")
    elif cfg.AI_PROVIDER == "gemini" and not cfg.GEMINI_API_KEY:
        warnings.append("AI_PROVIDER=gemini is selected but GEMINI_API_KEY is missing.")

    if not cfg.GOOGLE_MAPS_API_KEY:
        warnings.append("GOOGLE_MAPS_API_KEY is not set; routing operates in OSRM/Haversine fallback mode.")

    storage_writable = False
    try:
        sp = cfg.storage_path
        probe = sp / ".write_probe"
        probe.write_text("ok", encoding="utf-8")
        probe.unlink(missing_ok=True)
        storage_writable = True
    except Exception:
        blockers.append("STORAGE_LOCAL_PATH is not writable.")

    return {
        "environment": cfg.APP_ENV,
        "ready": len(blockers) == 0,
        "database_dialect": "postgresql" if is_postgres else "sqlite",
        "redis_configured": bool(cfg.REDIS_URL),
        "storage_writable": storage_writable,
        "blockers": blockers,
        "warnings": warnings,
    }
