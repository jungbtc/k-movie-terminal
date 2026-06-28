from __future__ import annotations

import pandas as pd

from src.metrics import add_metrics


def test_audience_and_show_efficiency_calculations() -> None:
    df = pd.DataFrame(
        [
            {
                "target_dt": "20260627",
                "open_dt": "2026-06-20",
                "movie_nm": "Movie A",
                "audi_cnt": 90,
                "scrn_cnt": 10,
                "show_cnt": 30,
                "sales_amt": 900_000,
            },
            {
                "target_dt": "20260627",
                "open_dt": "20260621",
                "movie_nm": "Movie B",
                "audi_cnt": 10,
                "scrn_cnt": 10,
                "show_cnt": 10,
                "sales_amt": 100_000,
            },
        ]
    )

    out = add_metrics(df)

    assert out.loc[0, "audience_per_screen"] == 9
    assert out.loc[0, "audience_per_show"] == 3
    assert out.loc[0, "avg_ticket_price"] == 10_000
    assert round(out.loc[0, "efficiency_gap"], 6) == 0.4
    assert int(out.loc[0, "days_since_release"]) == 7


def test_division_by_zero_returns_zero() -> None:
    df = pd.DataFrame(
        [
            {
                "target_dt": "20260627",
                "open_dt": None,
                "movie_nm": "Movie A",
                "audi_cnt": 100,
                "scrn_cnt": 0,
                "show_cnt": 0,
                "sales_amt": 0,
            }
        ]
    )

    out = add_metrics(df)

    assert out.loc[0, "audience_per_screen"] == 0
    assert out.loc[0, "audience_per_show"] == 0
    assert out.loc[0, "sales_per_screen"] == 0
