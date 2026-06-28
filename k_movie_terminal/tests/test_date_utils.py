from __future__ import annotations

import pytest

from src.date_utils import daterange_yyyymmdd, kst_yesterday_yyyymmdd, validate_yyyymmdd, yyyymmdd_to_date


def test_valid_yyyymmdd() -> None:
    assert validate_yyyymmdd("20260627") is True
    assert yyyymmdd_to_date("20260627").isoformat() == "2026-06-27"


def test_invalid_date() -> None:
    assert validate_yyyymmdd("20260230") is False
    assert validate_yyyymmdd("2026-06-27") is False
    with pytest.raises(ValueError, match="valid calendar date"):
        yyyymmdd_to_date("20260230")


def test_date_range_generation() -> None:
    assert daterange_yyyymmdd("20260625", "20260627") == ["20260625", "20260626", "20260627"]


def test_yesterday_in_kst_is_yyyymmdd_string() -> None:
    value = kst_yesterday_yyyymmdd()
    assert len(value) == 8
    assert value.isdigit()
