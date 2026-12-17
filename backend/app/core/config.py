import os
from pathlib import Path
from typing import List

from dotenv import load_dotenv
from pydantic import BaseModel

BASE_DIR = Path(__file__).resolve().parent.parent.parent

# Load .env from backend/ or project root before reading env vars
if (BASE_DIR / ".env").is_file():
    load_dotenv(BASE_DIR / ".env", override=False)
elif (BASE_DIR.parent / ".env").is_file():
    load_dotenv(BASE_DIR.parent / ".env", override=False)


def _normalize_db_url(raw_url: str) -> str:
    if raw_url.startswith("postgres://"):
        return raw_url.replace("postgres://", "postgresql+psycopg2://", 1)
    if raw_url.startswith("postgresql://"):
        return raw_url.replace("postgresql://", "postgresql+psycopg2://", 1)
    return raw_url


class Settings(BaseModel):
    app_name: str = os.getenv("APP_NAME", "CodeTrack")
    database_url: str = _normalize_db_url(
        os.getenv("DATABASE_URL", f"sqlite:///{(BASE_DIR / 'codetrack.db').as_posix()}")
    )
    cors_origins: List[str] = [
        origin.strip()
        for origin in os.getenv(
            "CORS_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173"
        ).split(",")
        if origin.strip()
    ]
    exports_dir: Path = Path(os.getenv("EXPORTS_DIR", str(BASE_DIR.parent / "exports"))).resolve()
    api_timeout_seconds: float = float(os.getenv("API_TIMEOUT_SECONDS", "15.0"))
    cache_ttl_seconds: int = int(os.getenv("CACHE_TTL_SECONDS", "300"))
    problem_models_ttl_seconds: int = int(os.getenv("PROBLEM_MODELS_TTL_SECONDS", "21600"))


settings = Settings()
settings.exports_dir.mkdir(parents=True, exist_ok=True)
