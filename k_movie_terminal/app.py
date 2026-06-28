from __future__ import annotations

import pandas as pd
import streamlit as st

from src import charts, database, quota
from src.config import DATABASE_PATH, KOBIS_DAILY_LIMIT, KOBIS_SAFE_STOP_LIMIT
from src.metrics import add_metrics
from src.report import generate_daily_report
from src.signals import assign_signals


TABLE_COLUMNS = [
    "rank",
    "movie_nm",
    "audi_cnt",
    "sales_amt",
    "scrn_cnt",
    "show_cnt",
    "audience_per_screen",
    "audience_per_show",
    "sales_per_screen",
    "avg_ticket_price",
    "audi_change",
    "sales_change",
    "efficiency_gap",
    "momentum_signal",
    "screen_signal",
    "business_signal",
    "risk_level",
]

COLUMN_LABELS = {
    "rank": "순위",
    "movie_nm": "영화명",
    "audi_cnt": "관객 수",
    "sales_amt": "매출액",
    "scrn_cnt": "스크린 수",
    "show_cnt": "상영 횟수",
    "audience_per_screen": "스크린당 관객",
    "audience_per_show": "상영당 관객",
    "sales_per_screen": "스크린당 매출",
    "sales_per_show": "상영당 매출",
    "avg_ticket_price": "평균 티켓가",
    "audi_change": "관객 증감률",
    "sales_change": "매출 증감률",
    "efficiency_gap": "효율성 격차",
    "momentum_signal": "모멘텀",
    "screen_signal": "상영 배정",
    "business_signal": "사업 신호",
    "risk_level": "위험도",
    "target_dt": "날짜",
}

SIGNAL_LABELS = {
    "NEW ENTRY": "신규 진입",
    "HOT": "상승세",
    "HOLDING": "유지",
    "DECAYING": "감소세",
    "FAST DECAYING": "급감",
    "UNDER-SCREENED": "상영 부족 가능",
    "OVER-SCREENED": "과다 상영 가능",
    "FAIRLY SCREENED": "적정 상영",
    "OPENING WATCH": "개봉 추적",
    "STRONG DEMAND": "강한 수요",
    "EXPANSION CANDIDATE": "확대 후보",
    "SCREEN PRESSURE RISK": "상영 압박 위험",
    "WEAK EFFICIENCY": "효율 약세",
    "OPENING PUSH CHECK": "개봉 배정 점검",
    "NORMAL": "정상",
}

RISK_LABELS = {
    "HIGH": "높음",
    "MEDIUM": "중간",
    "LOW": "낮음",
    "NORMAL": "정상",
}


def ko_label(value: object) -> str:
    text = str(value)
    return SIGNAL_LABELS.get(text, RISK_LABELS.get(text, text))


def format_date(value: str) -> str:
    if isinstance(value, str) and len(value) == 8:
        return f"{value[:4]}-{value[4:6]}-{value[6:]}"
    return str(value)


def unique_nonblank(df: pd.DataFrame, column: str) -> list[str]:
    if column not in df.columns:
        return []
    values = df[column].fillna("").astype(str).str.strip()
    return sorted([value for value in values.unique().tolist() if value])


def filter_data(
    df: pd.DataFrame,
    rep_nation_cd: str | None,
    multi_movie_yn: str | None,
    wide_area_cd: str | None,
    include_all_regions: bool,
) -> pd.DataFrame:
    out = df.copy()
    if rep_nation_cd:
        out = out[out["rep_nation_cd"].fillna("").astype(str) == rep_nation_cd]
    if multi_movie_yn:
        out = out[out["multi_movie_yn"].fillna("").astype(str) == multi_movie_yn]
    if not include_all_regions and wide_area_cd is not None:
        out = out[out["wide_area_cd"].fillna("").astype(str) == wide_area_cd]
    return out


def as_number(value: object) -> float:
    parsed = pd.to_numeric(pd.Series([value]), errors="coerce").iloc[0]
    return 0.0 if pd.isna(parsed) else float(parsed)


def fmt_int(value: object) -> str:
    return f"{int(round(as_number(value))):,}"


def fmt_float(value: object, digits: int = 2) -> str:
    return f"{as_number(value):,.{digits}f}"


def fmt_pct(value: object, digits: int = 1) -> str:
    return f"{as_number(value) * 100:,.{digits}f}%"


def display_table(df: pd.DataFrame) -> pd.DataFrame:
    out = df[[column for column in TABLE_COLUMNS if column in df.columns]].copy()
    integer_columns = ["rank", "audi_cnt", "sales_amt", "scrn_cnt", "show_cnt"]
    decimal_columns = [
        "audience_per_screen",
        "audience_per_show",
        "sales_per_screen",
        "avg_ticket_price",
        "audi_change",
        "sales_change",
        "efficiency_gap",
    ]
    for column in integer_columns:
        if column in out.columns:
            out[column] = out[column].apply(fmt_int)
    for column in decimal_columns:
        if column in out.columns:
            out[column] = out[column].apply(lambda value: fmt_float(value, 2))
    for column in ["momentum_signal", "screen_signal", "business_signal", "risk_level"]:
        if column in out.columns:
            out[column] = out[column].apply(ko_label)
    return out.rename(columns={key: value for key, value in COLUMN_LABELS.items() if key in out.columns})


def top_row(df: pd.DataFrame, column: str, ascending: bool = False) -> pd.Series | None:
    if df.empty or column not in df.columns:
        return None
    data = df.copy()
    data[column] = pd.to_numeric(data[column], errors="coerce")
    data = data.dropna(subset=[column])
    if data.empty:
        return None
    return data.sort_values(column, ascending=ascending).iloc[0]


def signal_row(df: pd.DataFrame, signal: str) -> pd.Series | None:
    if df.empty or "business_signal" not in df.columns:
        return None
    data = df[df["business_signal"] == signal]
    if data.empty:
        return None
    return top_row(data, "efficiency_gap")


def card(title: str, row: pd.Series | None, metric_label: str, metric_value: str) -> str:
    if row is None:
        movie = "데이터 없음"
        signal = ""
    else:
        movie = str(row.get("movie_nm", "알 수 없음"))
        signal = ko_label(row.get("business_signal", ""))
    return f"""
    <div class="terminal-card">
        <div class="card-title">{title}</div>
        <div class="card-movie">{movie}</div>
        <div class="card-metric">{metric_label}: {metric_value}</div>
        <div class="card-signal">{signal}</div>
    </div>
    """


def interpret_movie(history: pd.DataFrame) -> str:
    if history.empty:
        return "선택한 기간에 저장된 이 영화의 이력 데이터가 없습니다."
    latest = history.sort_values("target_dt").iloc[-1]
    observations = history["target_dt"].nunique()
    momentum = str(latest.get("momentum_signal", ""))
    screen = str(latest.get("screen_signal", ""))
    aps = as_number(latest.get("audience_per_screen", 0))

    if momentum == "NEW ENTRY" or observations < 3:
        return "신규 진입이거나 관측치가 적습니다. 흥행 지속력을 판단하려면 2-3일 정도 더 지켜보는 편이 좋습니다."
    if screen == "UNDER-SCREENED" and momentum in {"HOT", "HOLDING"}:
        return "현재 상영 배정보다 관객 수요가 더 강하게 유지되는 것으로 보입니다."
    if screen == "OVER-SCREENED" and momentum in {"DECAYING", "FAST DECAYING"}:
        return "저장된 표본에서는 상영 배정 압박이 높고 관객 효율이 약한 편입니다."
    if aps >= as_number(history["audience_per_screen"].median()):
        return "선택한 기간에서 스크린당 관객 효율은 비교적 양호하게 유지되고 있습니다."
    return "선택한 기간에서는 현재 상영 배정 대비 뚜렷한 수요 우위가 보이지 않습니다."


def render_empty_state() -> None:
    st.info("아직 저장된 일일 박스오피스 데이터가 없습니다.")
    st.markdown(
        """
        1. `.env` 파일에 `KOBIS_API_KEY`를 추가하세요.
        2. `python scripts/backfill.py --start 20260601 --end 20260627`를 실행하세요.
        3. `streamlit run app.py`로 대시보드를 실행하세요.
        """
    )


st.set_page_config(page_title="K-Movie Terminal", page_icon="K", layout="wide")
st.markdown(
    """
    <style>
    .block-container {padding-top: 1.5rem;}
    .terminal-card {
        border: 1px solid #d5dbe3;
        border-radius: 8px;
        padding: 14px 14px 12px 14px;
        min-height: 126px;
        background: #ffffff;
    }
    .card-title {font-size: 0.78rem; color: #526070; letter-spacing: 0;}
    .card-movie {font-size: 1.05rem; font-weight: 700; color: #111827; margin-top: 7px; line-height: 1.25;}
    .card-metric {font-size: 0.88rem; color: #1f2937; margin-top: 8px;}
    .card-signal {font-size: 0.78rem; color: #25635f; margin-top: 8px; font-weight: 700;}
    .small-note {color: #667085; font-size: 0.88rem;}
    </style>
    """,
    unsafe_allow_html=True,
)

database.init_db()
raw_data = database.load_daily_data()

st.title("K-Movie Terminal")
st.caption("KOBIS 기반 한국 영화 박스오피스 비즈니스 신호")

with st.sidebar:
    st.header("컨트롤")
    st.metric("오늘 API 호출", quota.get_today_usage_count())
    quota_cols = st.columns(2)
    quota_cols[0].metric("안전 잔여 호출", quota.remaining_safe_calls())
    quota_cols[1].metric("안전 중단선", KOBIS_SAFE_STOP_LIMIT)
    st.caption(f"일일 한도: {KOBIS_DAILY_LIMIT:,}. 기준: 로컬 api_calls 테이블.")

if raw_data.empty:
    render_empty_state()
    st.stop()

processed = assign_signals(add_metrics(raw_data))
available_dates = sorted(processed["target_dt"].dropna().astype(str).unique().tolist())
latest_index = len(available_dates) - 1

with st.sidebar:
    selected_date = st.selectbox("날짜", available_dates, index=latest_index, format_func=format_date)
    if len(available_dates) > 1:
        default_start = available_dates[max(0, latest_index - 29)]
        start_date, end_date = st.select_slider(
            "기간",
            options=available_dates,
            value=(default_start, selected_date),
            format_func=format_date,
        )
    else:
        start_date = end_date = selected_date

    search_text = st.text_input("영화 검색", "")

    rep_values = unique_nonblank(processed, "rep_nation_cd")
    rep_labels = {"": "전체", "K": "한국 영화", "F": "외국 영화"}
    rep_choice = None
    if rep_values:
        label_to_value = {"전체": None} | {rep_labels.get(value, value): value for value in rep_values}
        rep_choice_label = st.selectbox("국적 필터", list(label_to_value.keys()))
        rep_choice = label_to_value[rep_choice_label]

    multi_values = unique_nonblank(processed, "multi_movie_yn")
    multi_labels = {"Y": "다양성 영화", "N": "상업 영화"}
    multi_choice = None
    if multi_values:
        label_to_value = {"전체": None} | {multi_labels.get(value, value): value for value in multi_values}
        multi_choice_label = st.selectbox("영화 유형 필터", list(label_to_value.keys()))
        multi_choice = label_to_value[multi_choice_label]

    region_values_all = processed["wide_area_cd"].fillna("").astype(str).str.strip().unique().tolist()
    region_values = sorted([value for value in region_values_all if value])
    include_all_regions = False
    region_choice = None
    if region_values:
        options = ["전국", "전체 지역"] + region_values
        region_label = st.selectbox("지역 필터", options)
        if region_label == "전체 지역":
            include_all_regions = True
            region_choice = None
        elif region_label == "전국":
            region_choice = ""
        else:
            region_choice = region_label

filtered = filter_data(processed, rep_choice, multi_choice, region_choice, include_all_regions)
range_data = filtered[(filtered["target_dt"] >= start_date) & (filtered["target_dt"] <= end_date)].copy()
daily_data = filtered[filtered["target_dt"] == selected_date].copy()

if daily_data.empty:
    st.warning("선택한 날짜와 필터에 맞는 데이터가 없습니다.")
    st.stop()

st.subheader("최신 일일 터미널")
daily_table = daily_data.sort_values("rank")
if search_text.strip():
    query = search_text.strip().lower()
    daily_table = daily_table[daily_table["movie_nm"].fillna("").astype(str).str.lower().str.contains(query)]
st.dataframe(display_table(daily_table), width="stretch", hide_index=True)

st.subheader("신호 카드")
top_audience = top_row(daily_data, "audi_cnt")
strongest_demand = signal_row(daily_data, "STRONG DEMAND")
if strongest_demand is None:
    strongest_demand = top_row(daily_data, "efficiency_gap")
most_under = top_row(daily_data, "efficiency_gap")
most_over = top_row(daily_data, "efficiency_gap", ascending=True)
fastest_decay = top_row(daily_data, "audi_change", ascending=True)
highest_aps = top_row(daily_data, "audience_per_screen")
highest_sps = top_row(daily_data, "sales_per_screen")

cards = [
    ("관객 수 1위", top_audience, "관객 수", fmt_int(top_audience.get("audi_cnt")) if top_audience is not None else "0"),
    ("수요 강도 최고", strongest_demand, "효율성 격차", fmt_float(strongest_demand.get("efficiency_gap"), 3) if strongest_demand is not None else "0"),
    ("상영관 확대 가능", most_under, "효율성 격차", fmt_float(most_under.get("efficiency_gap"), 3) if most_under is not None else "0"),
    ("과배정 가능성", most_over, "효율성 격차", fmt_float(most_over.get("efficiency_gap"), 3) if most_over is not None else "0"),
    ("관객 감소세 최고", fastest_decay, "관객 증감률", fmt_float(fastest_decay.get("audi_change"), 2) if fastest_decay is not None else "0"),
    ("스크린당 관객 최고", highest_aps, "스크린당 관객", fmt_float(highest_aps.get("audience_per_screen"), 2) if highest_aps is not None else "0"),
    ("스크린당 매출 최고", highest_sps, "스크린당 매출", fmt_int(highest_sps.get("sales_per_screen")) if highest_sps is not None else "0"),
]
for start in range(0, len(cards), 4):
    columns = st.columns(4)
    for column, item in zip(columns, cards[start : start + 4]):
        column.markdown(card(*item), unsafe_allow_html=True)

st.subheader("영화 상세")
movie_options = sorted(range_data["movie_nm"].dropna().astype(str).unique().tolist())
if not movie_options:
    st.info("선택한 기간에 표시할 영화가 없습니다.")
else:
    preferred = top_audience.get("movie_nm") if top_audience is not None else movie_options[0]
    default_index = movie_options.index(preferred) if preferred in movie_options else 0
    selected_movie = st.selectbox("영화", movie_options, index=default_index)
    movie_history = range_data[range_data["movie_nm"] == selected_movie].sort_values("target_dt")

    chart_col_1, chart_col_2 = st.columns(2)
    chart_col_1.plotly_chart(charts.daily_audience_chart(range_data, selected_movie), width="stretch")
    chart_col_2.plotly_chart(charts.daily_sales_chart(range_data, selected_movie), width="stretch")
    chart_col_3, chart_col_4 = st.columns(2)
    chart_col_3.plotly_chart(charts.screen_count_chart(range_data, selected_movie), width="stretch")
    chart_col_4.plotly_chart(charts.audience_per_screen_chart(range_data, selected_movie), width="stretch")
    st.plotly_chart(charts.rank_over_time_chart(range_data, selected_movie), width="stretch")
    st.write(interpret_movie(movie_history))
    history_columns = ["target_dt", "rank", "audi_cnt", "sales_amt", "scrn_cnt", "show_cnt", "audience_per_screen", "efficiency_gap", "business_signal", "risk_level"]
    st.dataframe(display_table(movie_history[[column for column in history_columns if column in movie_history.columns]]), width="stretch", hide_index=True)

st.subheader("시장 상태")
total_audience = as_number(daily_data["audi_cnt"].sum())
total_sales = as_number(daily_data["sales_amt"].sum())
total_screens = as_number(daily_data["scrn_cnt"].sum())
total_shows = as_number(daily_data["show_cnt"].sum())
avg_audience_per_screen = total_audience / total_screens if total_screens else 0
audience_sorted = pd.to_numeric(daily_data["audi_cnt"], errors="coerce").fillna(0).sort_values(ascending=False)
top_1_concentration = audience_sorted.head(1).sum() / total_audience if total_audience else 0
top_3_concentration = audience_sorted.head(3).sum() / total_audience if total_audience else 0

market_cols = st.columns(4)
market_cols[0].metric("상위 10위 관객", fmt_int(total_audience))
market_cols[1].metric("상위 10위 매출", fmt_int(total_sales))
market_cols[2].metric("스크린 수", fmt_int(total_screens))
market_cols[3].metric("상영 횟수", fmt_int(total_shows))
market_cols_2 = st.columns(4)
market_cols_2[0].metric("평균 스크린당 관객", fmt_float(avg_audience_per_screen, 2))
market_cols_2[1].metric("상위 3편 집중도", fmt_pct(top_3_concentration))
market_cols_2[2].metric("1위 집중도", fmt_pct(top_1_concentration))
if daily_data["rep_nation_cd"].fillna("").astype(str).str.strip().ne("").any():
    korean_rows = daily_data[daily_data["rep_nation_cd"].fillna("").astype(str) == "K"]
    korean_audience = as_number(korean_rows["audi_cnt"].sum()) if not korean_rows.empty else 0
    korean_share = korean_audience / total_audience if total_audience else 0
    market_cols_2[3].metric("한국 영화 행 수", f"{len(korean_rows):,}", fmt_pct(korean_share))
else:
    market_cols_2[3].metric("한국 영화 행 수", "N/A")

trend_col_1, trend_col_2 = st.columns(2)
trend_col_1.plotly_chart(charts.market_total_audience_chart(range_data), width="stretch")
trend_col_2.plotly_chart(charts.market_total_sales_chart(range_data), width="stretch")

st.subheader("일일 비즈니스 리포트")
st.write(generate_daily_report(daily_data, selected_date))

with st.expander("관리 도구"):
    st.write("대시보드 모드는 DB 전용입니다. 데이터 수집은 캐시와 쿼터 확인을 거치는 터미널 스크립트를 사용하세요.")
    st.code("python scripts/fetch_daily.py --date 20260627", language="bash")
    st.code("python scripts/backfill.py --start 20260601 --end 20260627", language="bash")
    st.code("python scripts/inspect_quota.py", language="bash")
    st.caption(f"SQLite 데이터베이스: {DATABASE_PATH}")
