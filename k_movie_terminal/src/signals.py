"""Heuristic business signals for demand and screen allocation."""

from __future__ import annotations

import pandas as pd


HOT_AUDIENCE_CHANGE = 20
HOLDING_MIN_AUDIENCE_CHANGE = -10
FAST_DECAYING_AUDIENCE_CHANGE = -30
UNDER_SCREENED_GAP = 0.03
OVER_SCREENED_GAP = -0.03


def _momentum_signal(row: pd.Series) -> str:
    old_new = str(row.get("rank_old_and_new", "")).upper()
    audi_change = pd.to_numeric(row.get("audi_change", 0), errors="coerce")
    audi_change = 0 if pd.isna(audi_change) else float(audi_change)
    if old_new == "NEW":
        return "NEW ENTRY"
    if audi_change >= HOT_AUDIENCE_CHANGE:
        return "HOT"
    if HOLDING_MIN_AUDIENCE_CHANGE <= audi_change < HOT_AUDIENCE_CHANGE:
        return "HOLDING"
    if audi_change < FAST_DECAYING_AUDIENCE_CHANGE:
        return "FAST DECAYING"
    return "DECAYING"


def _screen_signal(row: pd.Series) -> str:
    gap = pd.to_numeric(row.get("efficiency_gap", 0), errors="coerce")
    gap = 0 if pd.isna(gap) else float(gap)
    if gap >= UNDER_SCREENED_GAP:
        return "UNDER-SCREENED"
    if gap <= OVER_SCREENED_GAP:
        return "OVER-SCREENED"
    return "FAIRLY SCREENED"


def _business_signal(momentum: str, screen: str) -> str:
    if momentum == "NEW ENTRY":
        return "OPENING WATCH"
    if momentum == "HOT" and screen == "UNDER-SCREENED":
        return "STRONG DEMAND"
    if momentum == "HOLDING" and screen == "UNDER-SCREENED":
        return "EXPANSION CANDIDATE"
    if momentum == "FAST DECAYING" and screen == "OVER-SCREENED":
        return "SCREEN PRESSURE RISK"
    if momentum == "DECAYING" and screen == "OVER-SCREENED":
        return "WEAK EFFICIENCY"
    if momentum == "HOT" and screen == "OVER-SCREENED":
        return "OPENING PUSH CHECK"
    return "NORMAL"


def _risk_level(momentum: str, business: str) -> str:
    if business == "SCREEN PRESSURE RISK" or momentum == "FAST DECAYING":
        return "HIGH"
    if business == "WEAK EFFICIENCY":
        return "MEDIUM"
    if business in {"STRONG DEMAND", "EXPANSION CANDIDATE"}:
        return "LOW"
    return "NORMAL"


def assign_signals(df: pd.DataFrame) -> pd.DataFrame:
    """Add heuristic signal columns to a DataFrame."""
    out = df.copy()
    if out.empty:
        for column in ["momentum_signal", "screen_signal", "business_signal", "risk_level"]:
            out[column] = pd.Series(dtype="object")
        return out

    out["momentum_signal"] = out.apply(_momentum_signal, axis=1)
    out["screen_signal"] = out.apply(_screen_signal, axis=1)
    out["business_signal"] = [
        _business_signal(momentum, screen)
        for momentum, screen in zip(out["momentum_signal"], out["screen_signal"])
    ]
    out["risk_level"] = [
        _risk_level(momentum, business)
        for momentum, business in zip(out["momentum_signal"], out["business_signal"])
    ]
    return out
