"""
app/core/config.py
Reads config from os.environ only — never reads .env directly.
The .env is loaded into os.environ by database.py and setup.py before this runs.
This avoids pydantic-settings crashing on Windows-encoded .env files.
"""
import os
from functools import lru_cache
from pathlib import Path


def _load_env_safe() -> None:
    """Load .env into os.environ with Windows encoding fallback."""
    if os.environ.get("SECRET_KEY"):
        return  # already loaded
    # Look for .env in project root (2 levels up from this file)
    for env_path in [Path(".env"), Path(__file__).parent.parent.parent / ".env"]:
        if env_path.exists():
            try:
                text = env_path.read_text(encoding="utf-8")
            except UnicodeDecodeError:
                text = env_path.read_text(encoding="cp1252")
            for line in text.splitlines():
                line = line.strip()
                if line and not line.startswith("#") and "=" in line:
                    key, _, val = line.partition("=")
                    os.environ.setdefault(key.strip(), val.strip())
            break


_load_env_safe()


class Settings:
    """Read all config from os.environ (already loaded from .env above)."""

    DATABASE_URL: str
    SECRET_KEY: str
    ALGORITHM: str
    ACCESS_TOKEN_EXPIRE_MINUTES: int
    ENCRYPTION_KEY: str
    APP_ENV: str
    LOG_LEVEL: str

    def __init__(self):
        self.DATABASE_URL = os.environ.get(
            "DATABASE_URL", "sqlite:///./benefit_illustration.db"
        )
        self.SECRET_KEY = os.environ.get(
            "SECRET_KEY", "insecure-default-change-in-production"
        )
        self.ALGORITHM = os.environ.get("ALGORITHM", "HS256")
        self.ACCESS_TOKEN_EXPIRE_MINUTES = int(
            os.environ.get("ACCESS_TOKEN_EXPIRE_MINUTES", "60")
        )
        self.ENCRYPTION_KEY = os.environ.get("ENCRYPTION_KEY", "")
        self.APP_ENV = os.environ.get("APP_ENV", "development")
        self.LOG_LEVEL = os.environ.get("LOG_LEVEL", "INFO")


@lru_cache()
def get_settings() -> Settings:
    return Settings()