"""Date helpers for Korea Standard Time and yyyymmdd values."""

from __future__ import annotations

from datetime import date, datetime, timedelta

from .config import KST, now_kst


DATE_FORMAT = "%Y%m%d"


def kst_today() -> date:
    """Return today's date in Korea Standard Time."""
    return now_kst().date()


def kst_yesterday_yyyymmdd() -> str:
    """Return yesterday in Korea Standard Time formatted as yyyymmdd."""
    return (kst_today() - timedelta(days=1)).strftime(DATE_FORMAT)


def validate_yyyymmdd(value: str) -> bool:
    """Return True when value is a real date in yyyymmdd format."""
    if not isinstance(value, str) or len(value) != 8 or not value.isdigit():
        return False
    try:
        datetime.strptime(value, DATE_FORMAT)
    except ValueError:
        return False
    return True


def yyyymmdd_to_date(value: str) -> date:
    """Convert a yyyymmdd string to a date, raising helpful validation errors."""
    if not isinstance(value, str):
        raise ValueError("Date must be a string in yyyymmdd format.")
    if len(value) != 8 or not value.isdigit():
        raise ValueError(f"Date {value!r} must use yyyymmdd format.")
    try:
        return datetime.strptime(value, DATE_FORMAT).date()
    except ValueError as exc:
        raise ValueError(f"Date {value!r} is not a valid calendar date.") from exc


def daterange_yyyymmdd(start: str, end: str) -> list[str]:
    """Return an inclusive list of yyyymmdd dates from start through end."""
    start_date = yyyymmdd_to_date(start)
    end_date = yyyymmdd_to_date(end)
    if start_date > end_date:
        raise ValueError(f"Start date {start!r} must be on or before end date {end!r}.")
    days = (end_date - start_date).days
    return [(start_date + timedelta(days=offset)).strftime(DATE_FORMAT) for offset in range(days + 1)]


def days_between_yyyymmdd(start: str, end: str) -> int:
    """Return the number of days from start to end."""
    start_date = yyyymmdd_to_date(start)
    end_date = yyyymmdd_to_date(end)
    return (end_date - start_date).days
