"""Plotly chart helpers for Streamlit views."""

from __future__ import annotations

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go


def _empty_figure(title: str) -> go.Figure:
    fig = go.Figure()
    fig.update_layout(
        title=title,
        template="plotly_white",
        height=320,
        annotations=[
            {
                "text": "데이터 없음",
                "xref": "paper",
                "yref": "paper",
                "x": 0.5,
                "y": 0.5,
                "showarrow": False,
            }
        ],
    )
    return fig


def _movie_slice(df: pd.DataFrame, movie_nm: str) -> pd.DataFrame:
    if df.empty or "movie_nm" not in df.columns:
        return pd.DataFrame()
    out = df[df["movie_nm"] == movie_nm].copy()
    if "target_dt" in out.columns:
        out = out.sort_values("target_dt")
    return out


def _line_chart(df: pd.DataFrame, x: str, y: str, title: str, labels: dict[str, str] | None = None) -> go.Figure:
    if df.empty or x not in df.columns or y not in df.columns:
        return _empty_figure(title)
    fig = px.line(df, x=x, y=y, markers=True, title=title, labels=labels or {})
    fig.update_layout(template="plotly_white", height=320, margin=dict(l=20, r=20, t=55, b=20))
    return fig


def daily_audience_chart(df: pd.DataFrame, movie_nm: str) -> go.Figure:
    """Return a daily audience chart for one movie."""
    data = _movie_slice(df, movie_nm)
    return _line_chart(data, "target_dt", "audi_cnt", f"일일 관객: {movie_nm}", {"target_dt": "날짜", "audi_cnt": "관객 수"})


def daily_sales_chart(df: pd.DataFrame, movie_nm: str) -> go.Figure:
    """Return a daily sales chart for one movie."""
    data = _movie_slice(df, movie_nm)
    return _line_chart(data, "target_dt", "sales_amt", f"일일 매출: {movie_nm}", {"target_dt": "날짜", "sales_amt": "매출"})


def screen_count_chart(df: pd.DataFrame, movie_nm: str) -> go.Figure:
    """Return a screen count chart for one movie."""
    data = _movie_slice(df, movie_nm)
    return _line_chart(data, "target_dt", "scrn_cnt", f"스크린 수: {movie_nm}", {"target_dt": "날짜", "scrn_cnt": "스크린 수"})


def audience_per_screen_chart(df: pd.DataFrame, movie_nm: str) -> go.Figure:
    """Return an audience-per-screen chart for one movie."""
    data = _movie_slice(df, movie_nm)
    return _line_chart(
        data,
        "target_dt",
        "audience_per_screen",
        f"스크린당 관객: {movie_nm}",
        {"target_dt": "날짜", "audience_per_screen": "스크린당 관객"},
    )


def rank_over_time_chart(df: pd.DataFrame, movie_nm: str) -> go.Figure:
    """Return a rank trend chart with rank 1 at the top."""
    data = _movie_slice(df, movie_nm)
    fig = _line_chart(data, "target_dt", "rank", f"순위 추이: {movie_nm}", {"target_dt": "날짜", "rank": "순위"})
    fig.update_yaxes(autorange="reversed", dtick=1)
    return fig


def market_total_audience_chart(df: pd.DataFrame) -> go.Figure:
    """Return total top-10 audience by date."""
    if df.empty or "target_dt" not in df.columns or "audi_cnt" not in df.columns:
        return _empty_figure("시장 총 관객")
    data = df.groupby("target_dt", as_index=False)["audi_cnt"].sum()
    return _line_chart(data, "target_dt", "audi_cnt", "시장 총 관객", {"target_dt": "날짜", "audi_cnt": "관객 수"})


def market_total_sales_chart(df: pd.DataFrame) -> go.Figure:
    """Return total top-10 sales by date."""
    if df.empty or "target_dt" not in df.columns or "sales_amt" not in df.columns:
        return _empty_figure("시장 총 매출")
    data = df.groupby("target_dt", as_index=False)["sales_amt"].sum()
    return _line_chart(data, "target_dt", "sales_amt", "시장 총 매출", {"target_dt": "날짜", "sales_amt": "매출"})
