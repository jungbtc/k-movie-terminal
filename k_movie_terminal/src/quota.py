"""Daily KOBIS quota accounting based on actual API calls."""

from __future__ import annotations

from . import config, database


KOBIS_DAILY_LIMIT = config.KOBIS_DAILY_LIMIT
KOBIS_SAFE_STOP_LIMIT = config.KOBIS_SAFE_STOP_LIMIT
SAFE_STOP_MESSAGE = "KOBIS safe stop limit reached. Refusing to call API to avoid exceeding daily quota."


def get_today_usage_count() -> int:
    """Return today's actual external API call count."""
    return database.count_api_calls_today()


def can_make_api_call() -> bool:
    """Return True while below the configured safe stop limit."""
    return get_today_usage_count() < KOBIS_SAFE_STOP_LIMIT


def assert_can_make_api_call() -> None:
    """Raise if the local safe stop limit has been reached."""
    if not can_make_api_call():
        raise RuntimeError(SAFE_STOP_MESSAGE)


def remaining_safe_calls() -> int:
    """Return the number of calls remaining before the safe stop limit."""
    return max(KOBIS_SAFE_STOP_LIMIT - get_today_usage_count(), 0)


def print_quota_status() -> None:
    """Print current quota status for command-line scripts."""
    used = get_today_usage_count()
    print(f"Actual API calls today: {used}")
    print(f"Daily limit: {KOBIS_DAILY_LIMIT}")
    print(f"Safe stop limit: {KOBIS_SAFE_STOP_LIMIT}")
    print(f"Remaining safe calls: {remaining_safe_calls()}")
