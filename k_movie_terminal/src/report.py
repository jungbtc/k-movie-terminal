"""Rule-based daily business report generation."""

from __future__ import annotations

import pandas as pd

from .metrics import add_metrics
from .signals import assign_signals


def _movie_name(row: pd.Series | None) -> str:
    if row is None:
        return "해당 없음"
    return str(row.get("movie_nm", "알 수 없음"))


def _top_row(df: pd.DataFrame, column: str, ascending: bool = False) -> pd.Series | None:
    if df.empty or column not in df.columns:
        return None
    data = df.copy()
    data[column] = pd.to_numeric(data[column], errors="coerce")
    data = data.dropna(subset=[column])
    if data.empty:
        return None
    return data.sort_values(column, ascending=ascending).iloc[0]


def generate_daily_report(df_for_date: pd.DataFrame, target_dt: str) -> str:
    """Generate a compact, rule-based business report for one date."""
    if df_for_date.empty:
        return f"{target_dt}에 저장된 박스오피스 데이터가 없습니다."

    df = assign_signals(add_metrics(df_for_date))
    top_audience = _top_row(df, "audi_cnt")
    best_aps = _top_row(df, "audience_per_screen")
    under_screened = _top_row(df, "efficiency_gap")
    over_screened = _top_row(df, "efficiency_gap", ascending=True)
    fastest_decay = _top_row(df, "audi_change", ascending=True)

    total_audience = int(pd.to_numeric(df.get("audi_cnt", 0), errors="coerce").fillna(0).sum())
    total_sales = int(pd.to_numeric(df.get("sales_amt", 0), errors="coerce").fillna(0).sum())

    winners = df[df["business_signal"].isin(["STRONG DEMAND", "EXPANSION CANDIDATE"])]
    risks = df[df["risk_level"].isin(["HIGH", "MEDIUM"])]

    lines = [
        f"요약: {target_dt} 저장 기준 상위 10위 표본은 관객 {total_audience:,}명, 매출 {total_sales:,}원을 기록했습니다. 관객 수 기준 1위는 {_movie_name(top_audience)}입니다.",
        "수요 후보: "
        + (
            ", ".join(winners["movie_nm"].astype(str).head(3))
            + "는 수요 강도를 추가로 확인할 만합니다."
            if not winners.empty
            else f"{_movie_name(best_aps)}가 이 표본에서 가장 높은 스크린당 관객 효율을 보였습니다."
        ),
        "스크린 효율: "
        + (
            f"{_movie_name(under_screened)}는 관객 점유율 대비 스크린 점유율 기준으로 상영 부족 가능성이 있고, {_movie_name(over_screened)}는 같은 기준에서 과다 상영 가능성이 있습니다."
            if under_screened is not None and over_screened is not None
            else "현재 데이터만으로는 스크린 효율을 판단하기 어렵습니다."
        ),
        "감소 위험: "
        + (
            ", ".join(risks["movie_nm"].astype(str).head(3))
            + "는 상영 압박 위험 또는 효율 약세가 관찰됩니다."
            if not risks.empty
            else f"{_movie_name(fastest_decay)}의 관객 증감 신호가 가장 약하지만, 위험 신호가 높게 표시되지는 않았습니다."
        ),
        "내일 볼 영화: "
        + (
            ", ".join(df.sort_values(["business_signal", "efficiency_gap"], ascending=[True, False])["movie_nm"].astype(str).head(3))
            + ". 내일 스크린 수와 상영 횟수가 변할 때 스크린당 관객 효율이 유지되는지 확인하세요."
        ),
        "참고: 이 리포트는 저장된 KOBIS 상위 10위 데이터 기반의 휴리스틱 분석이며 전체 시장을 대표하지 않습니다. 수집일이 하루뿐이라면 흥행 지속력 판단은 임시적입니다.",
    ]
    return "\n\n".join(lines)
