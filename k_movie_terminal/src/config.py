"""Application configuration and environment helpers."""

from __future__ import annotations

import os
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

try:
    from dotenv import load_dotenv
except ImportError:  # pragma: no cover - requirements include python-dotenv
    def load_dotenv(*_args: object, **_kwargs: object) -> bool:
        return False


ROOT_DIR = Path(__file__).resolve().parents[1]
ENV_PATH = ROOT_DIR / ".env"
load_dotenv(ENV_PATH)

KST = ZoneInfo("Asia/Seoul")


def _int_from_env(name: str, default: int) -> int:
    value = os.getenv(name)
    if value is None or value.strip() == "":
        return default
    try:
        return int(value)
    except ValueError as exc:
        raise ValueError(f"{name} must be an integer, got {value!r}.") from exc


def _resolve_database_path(value: str | None) -> Path:
    raw = value or "data/k_movie_terminal.sqlite"
    path = Path(raw).expanduser()
    if not path.is_absolute():
        path = ROOT_DIR / path
    return path


KOBIS_API_KEY = os.getenv("KOBIS_API_KEY", "").strip()
DATABASE_PATH = str(_resolve_database_path(os.getenv("DATABASE_PATH")))
KOBIS_DAILY_LIMIT = _int_from_env("KOBIS_DAILY_LIMIT", 3000)
KOBIS_SAFE_STOP_LIMIT = _int_from_env("KOBIS_SAFE_STOP_LIMIT", 2900)


def now_kst() -> datetime:
    """Return the current timezone-aware datetime in Korea Standard Time."""
    return datetime.now(tz=KST)


def now_kst_iso() -> str:
    """Return the current KST time as an ISO-8601 string."""
    return now_kst().isoformat(timespec="seconds")


def get_kobis_api_key(required: bool = False) -> str:
    """Return the configured KOBIS API key, optionally raising if missing."""
    key = os.getenv("KOBIS_API_KEY", KOBIS_API_KEY).strip()
    if required and not key:
        raise RuntimeError(
            "KOBIS_API_KEY is missing. Add it to .env before running fetch scripts."
        )
    return key


def require_kobis_api_key() -> str:
    """Return the KOBIS API key or raise a clear error for API scripts."""
    return get_kobis_api_key(required=True)
