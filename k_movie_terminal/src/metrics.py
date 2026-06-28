"""Business-oriented metrics for box office efficiency analysis."""

from __future__ import annotations

import pandas as pd


NUMERIC_COLUMNS = [
    "audi_cnt",
    "show_cnt",
    "scrn_cnt",
    "sales_amt",
    "audi_change",
    "sales_change",
]

METRIC_COLUMNS = [
    "audience_per_screen",
    "audience_per_show",
    "sales_per_screen",
    "sales_per_show",
    "avg_ticket_price",
    "days_since_release",
    "screen_share_proxy",
    "show_share_proxy",
    "audience_share_proxy",
    "sales_share_proxy_calc",
    "efficiency_gap",
    "show_efficiency_gap",
]


def _safe_divide(numerator: pd.Series, denominator: pd.Series) -> pd.Series:
    result = numerator.divide(denominator.where(denominator != 0))
    return result.fillna(0)


def _ensure_numeric(df: pd.DataFrame, column: str) -> pd.Series:
    if column not in df.columns:
        df[column] = 0
    return pd.to_numeric(df[column], errors="coerce").fillna(0)


def _parse_open_dates(values: pd.Series) -> pd.Series:
    text = values.fillna("").astype(str).str.strip()
    parsed_dash = pd.to_datetime(text, format="%Y-%m-%d", errors="coerce")
    parsed_compact = pd.to_datetime(text, format="%Y%m%d", errors="coerce")
    return parsed_dash.fillna(parsed_compact)


def add_metrics(df: pd.DataFrame) -> pd.DataFrame:
    """Add efficiency, share, and release-age metrics to a DataFrame."""
    out = df.copy()
    for column in METRIC_COLUMNS:
        if out.empty and column not in out.columns:
            out[column] = pd.Series(dtype="float64")
    if out.empty:
        return out

    for column in NUMERIC_COLUMNS:
        out[column] = _ensure_numeric(out, column)

    out["audience_per_screen"] = _safe_divide(out["audi_cnt"], out["scrn_cnt"])
    out["audience_per_show"] = _safe_divide(out["audi_cnt"], out["show_cnt"])
    out["sales_per_screen"] = _safe_divide(out["sales_amt"], out["scrn_cnt"])
    out["sales_per_show"] = _safe_divide(out["sales_amt"], out["show_cnt"])
    out["avg_ticket_price"] = _safe_divide(out["sales_amt"], out["audi_cnt"])

    if "target_dt" in out.columns:
        target_dates = pd.to_datetime(out["target_dt"].astype(str), format="%Y%m%d", errors="coerce")
    else:
        target_dates = pd.Series(pd.NaT, index=out.index)
    if "open_dt" in out.columns:
        open_dates = _parse_open_dates(out["open_dt"])
    else:
        open_dates = pd.Series(pd.NaT, index=out.index)
    out["days_since_release"] = (target_dates - open_dates).dt.days
    out.loc[out["days_since_release"].isna(), "days_since_release"] = None

    group_columns = ["target_dt"]
    for optional in ["multi_movie_yn", "rep_nation_cd", "wide_area_cd"]:
        if optional in out.columns:
            group_columns.append(optional)

    totals = out.groupby(group_columns, dropna=False)[["scrn_cnt", "show_cnt", "audi_cnt", "sales_amt"]].transform("sum")
    out["screen_share_proxy"] = _safe_divide(out["scrn_cnt"], totals["scrn_cnt"])
    out["show_share_proxy"] = _safe_divide(out["show_cnt"], totals["show_cnt"])
    out["audience_share_proxy"] = _safe_divide(out["audi_cnt"], totals["audi_cnt"])
    out["sales_share_proxy_calc"] = _safe_divide(out["sales_amt"], totals["sales_amt"])
    out["efficiency_gap"] = out["audience_share_proxy"] - out["screen_share_proxy"]
    out["show_efficiency_gap"] = out["audience_share_proxy"] - out["show_share_proxy"]
    return out
