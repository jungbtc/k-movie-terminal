from __future__ import annotations

import pandas as pd

from src.signals import assign_signals


def test_new_entry_signal() -> None:
    out = assign_signals(pd.DataFrame([{"rank_old_and_new": "NEW", "audi_change": 0, "efficiency_gap": 0}]))
    assert out.loc[0, "momentum_signal"] == "NEW ENTRY"
    assert out.loc[0, "business_signal"] == "OPENING WATCH"


def test_hot_holding_and_fast_decaying_momentum() -> None:
    out = assign_signals(
        pd.DataFrame(
            [
                {"rank_old_and_new": "OLD", "audi_change": 25, "efficiency_gap": 0},
                {"rank_old_and_new": "OLD", "audi_change": -5, "efficiency_gap": 0},
                {"rank_old_and_new": "OLD", "audi_change": -40, "efficiency_gap": 0},
            ]
        )
    )
    assert out.loc[0, "momentum_signal"] == "HOT"
    assert out.loc[1, "momentum_signal"] == "HOLDING"
    assert out.loc[2, "momentum_signal"] == "FAST DECAYING"


def test_screen_signals() -> None:
    out = assign_signals(
        pd.DataFrame(
            [
                {"rank_old_and_new": "OLD", "audi_change": 0, "efficiency_gap": 0.04},
                {"rank_old_and_new": "OLD", "audi_change": 0, "efficiency_gap": -0.04},
            ]
        )
    )
    assert out.loc[0, "screen_signal"] == "UNDER-SCREENED"
    assert out.loc[1, "screen_signal"] == "OVER-SCREENED"


def test_business_signals_and_risk() -> None:
    out = assign_signals(
        pd.DataFrame(
            [
                {"rank_old_and_new": "OLD", "audi_change": 25, "efficiency_gap": 0.05},
                {"rank_old_and_new": "OLD", "audi_change": -40, "efficiency_gap": -0.05},
            ]
        )
    )
    assert out.loc[0, "business_signal"] == "STRONG DEMAND"
    assert out.loc[0, "risk_level"] == "LOW"
    assert out.loc[1, "business_signal"] == "SCREEN PRESSURE RISK"
    assert out.loc[1, "risk_level"] == "HIGH"
