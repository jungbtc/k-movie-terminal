"""SQLite persistence for K-Movie Terminal."""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path
from typing import Any

import pandas as pd

from . import config


DAILY_COLUMNS = [
    "target_dt",
    "movie_cd",
    "movie_nm",
    "open_dt",
    "rank",
    "rank_inten",
    "rank_old_and_new",
    "sales_amt",
    "sales_share",
    "sales_inten",
    "sales_change",
    "sales_acc",
    "audi_cnt",
    "audi_inten",
    "audi_change",
    "audi_acc",
    "scrn_cnt",
    "show_cnt",
    "multi_movie_yn",
    "rep_nation_cd",
    "wide_area_cd",
    "fetched_at",
]


def normalize_filter_value(value: str | None) -> str:
    """Normalize optional filter values so SQLite uniqueness works with blanks."""
    return "" if value is None else str(value).strip()


def get_connection() -> sqlite3.Connection:
    """Return a SQLite connection using the configured database path."""
    db_path = Path(config.DATABASE_PATH)
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    return conn


def init_db() -> None:
    """Create required SQLite tables if they do not already exist."""
    with get_connection() as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS daily_box_office (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                target_dt TEXT NOT NULL,
                movie_cd TEXT NOT NULL,
                movie_nm TEXT NOT NULL,
                open_dt TEXT,
                rank INTEGER,
                rank_inten INTEGER,
                rank_old_and_new TEXT,
                sales_amt INTEGER,
                sales_share REAL,
                sales_inten INTEGER,
                sales_change REAL,
                sales_acc INTEGER,
                audi_cnt INTEGER,
                audi_inten INTEGER,
                audi_change REAL,
                audi_acc INTEGER,
                scrn_cnt INTEGER,
                show_cnt INTEGER,
                multi_movie_yn TEXT NOT NULL DEFAULT '',
                rep_nation_cd TEXT NOT NULL DEFAULT '',
                wide_area_cd TEXT NOT NULL DEFAULT '',
                fetched_at TEXT NOT NULL,
                UNIQUE(target_dt, movie_cd, multi_movie_yn, rep_nation_cd, wide_area_cd)
            );

            CREATE TABLE IF NOT EXISTS api_cache (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                endpoint_name TEXT NOT NULL,
                endpoint_url TEXT NOT NULL,
                params_hash TEXT NOT NULL,
                params_json TEXT NOT NULL,
                response_json TEXT NOT NULL,
                status_code INTEGER,
                target_dt TEXT,
                fetched_at TEXT NOT NULL,
                UNIQUE(endpoint_name, params_hash)
            );

            CREATE TABLE IF NOT EXISTS api_calls (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                usage_date_kst TEXT NOT NULL,
                endpoint_name TEXT NOT NULL,
                params_hash TEXT NOT NULL,
                params_json TEXT NOT NULL,
                target_dt TEXT,
                status TEXT NOT NULL,
                status_code INTEGER,
                error_message TEXT,
                called_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS fetch_jobs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                job_type TEXT NOT NULL,
                start_date TEXT,
                end_date TEXT,
                status TEXT NOT NULL,
                total_dates INTEGER,
                completed_dates INTEGER,
                failed_dates INTEGER,
                started_at TEXT,
                finished_at TEXT,
                notes TEXT
            );
            """
        )


def upsert_daily_rows(rows: list[dict[str, Any]]) -> int:
    """Insert or update normalized daily box office rows."""
    if not rows:
        return 0
    init_db()
    normalized_rows = []
    for row in rows:
        clean = {column: row.get(column) for column in DAILY_COLUMNS}
        clean["multi_movie_yn"] = normalize_filter_value(clean.get("multi_movie_yn"))
        clean["rep_nation_cd"] = normalize_filter_value(clean.get("rep_nation_cd"))
        clean["wide_area_cd"] = normalize_filter_value(clean.get("wide_area_cd"))
        normalized_rows.append(clean)

    placeholders = ", ".join(["?"] * len(DAILY_COLUMNS))
    columns_sql = ", ".join(DAILY_COLUMNS)
    update_columns = [column for column in DAILY_COLUMNS if column not in {"target_dt", "movie_cd", "multi_movie_yn", "rep_nation_cd", "wide_area_cd"}]
    update_sql = ", ".join([f"{column}=excluded.{column}" for column in update_columns])
    sql = f"""
        INSERT INTO daily_box_office ({columns_sql})
        VALUES ({placeholders})
        ON CONFLICT(target_dt, movie_cd, multi_movie_yn, rep_nation_cd, wide_area_cd)
        DO UPDATE SET {update_sql}
    """
    values = [[row[column] for column in DAILY_COLUMNS] for row in normalized_rows]
    with get_connection() as conn:
        conn.executemany(sql, values)
    return len(rows)


def load_daily_data(
    start_date: str | None = None,
    end_date: str | None = None,
    rep_nation_cd: str | None = None,
    multi_movie_yn: str | None = None,
    wide_area_cd: str | None = None,
) -> pd.DataFrame:
    """Load daily box office rows from SQLite as a pandas DataFrame."""
    init_db()
    clauses: list[str] = []
    params: list[Any] = []
    if start_date:
        clauses.append("target_dt >= ?")
        params.append(start_date)
    if end_date:
        clauses.append("target_dt <= ?")
        params.append(end_date)
    if rep_nation_cd is not None:
        clauses.append("rep_nation_cd = ?")
        params.append(normalize_filter_value(rep_nation_cd))
    if multi_movie_yn is not None:
        clauses.append("multi_movie_yn = ?")
        params.append(normalize_filter_value(multi_movie_yn))
    if wide_area_cd is not None:
        clauses.append("wide_area_cd = ?")
        params.append(normalize_filter_value(wide_area_cd))

    where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    sql = f"""
        SELECT *
        FROM daily_box_office
        {where_sql}
        ORDER BY target_dt ASC, COALESCE(rank, 999) ASC, movie_nm ASC
    """
    with get_connection() as conn:
        return pd.read_sql_query(sql, conn, params=params)


def load_latest_date() -> str | None:
    """Return the latest target date available in daily_box_office."""
    init_db()
    with get_connection() as conn:
        row = conn.execute("SELECT MAX(target_dt) AS latest_date FROM daily_box_office").fetchone()
    return row["latest_date"] if row and row["latest_date"] else None


def date_exists(
    target_dt: str,
    rep_nation_cd: str | None = None,
    multi_movie_yn: str | None = None,
    wide_area_cd: str | None = None,
) -> bool:
    """Return True if rows exist for a date and optional filter combination."""
    init_db()
    with get_connection() as conn:
        row = conn.execute(
            """
            SELECT COUNT(*) AS row_count
            FROM daily_box_office
            WHERE target_dt = ?
              AND rep_nation_cd = ?
              AND multi_movie_yn = ?
              AND wide_area_cd = ?
            """,
            (
                target_dt,
                normalize_filter_value(rep_nation_cd),
                normalize_filter_value(multi_movie_yn),
                normalize_filter_value(wide_area_cd),
            ),
        ).fetchone()
    return bool(row and row["row_count"])


def save_api_cache(
    endpoint_name: str,
    endpoint_url: str,
    params_hash: str,
    params_json: str | dict[str, Any],
    response_json: str | dict[str, Any],
    status_code: int | None,
    target_dt: str | None = None,
) -> None:
    """Persist a successful raw API response in the local cache."""
    init_db()
    params_payload = json.dumps(params_json, ensure_ascii=False, sort_keys=True) if isinstance(params_json, dict) else params_json
    response_payload = json.dumps(response_json, ensure_ascii=False) if isinstance(response_json, dict) else response_json
    with get_connection() as conn:
        conn.execute(
            """
            INSERT INTO api_cache (
                endpoint_name, endpoint_url, params_hash, params_json,
                response_json, status_code, target_dt, fetched_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(endpoint_name, params_hash)
            DO UPDATE SET
                endpoint_url=excluded.endpoint_url,
                params_json=excluded.params_json,
                response_json=excluded.response_json,
                status_code=excluded.status_code,
                target_dt=excluded.target_dt,
                fetched_at=excluded.fetched_at
            """,
            (
                endpoint_name,
                endpoint_url,
                params_hash,
                params_payload,
                response_payload,
                status_code,
                target_dt,
                config.now_kst_iso(),
            ),
        )


def get_api_cache(endpoint_name: str, params_hash: str) -> dict[str, Any] | None:
    """Return a cached API response row, or None when absent."""
    init_db()
    with get_connection() as conn:
        row = conn.execute(
            """
            SELECT *
            FROM api_cache
            WHERE endpoint_name = ? AND params_hash = ?
            """,
            (endpoint_name, params_hash),
        ).fetchone()
    return dict(row) if row else None


def log_api_call(
    endpoint_name: str,
    params_hash: str,
    params_json: str | dict[str, Any],
    target_dt: str | None,
    status: str,
    status_code: int | None = None,
    error_message: str | None = None,
) -> None:
    """Log one actual external KOBIS request attempt."""
    init_db()
    params_payload = json.dumps(params_json, ensure_ascii=False, sort_keys=True) if isinstance(params_json, dict) else params_json
    with get_connection() as conn:
        conn.execute(
            """
            INSERT INTO api_calls (
                usage_date_kst, endpoint_name, params_hash, params_json,
                target_dt, status, status_code, error_message, called_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                config.now_kst().date().isoformat(),
                endpoint_name,
                params_hash,
                params_payload,
                target_dt,
                status,
                status_code,
                error_message,
                config.now_kst_iso(),
            ),
        )


def count_api_calls_today() -> int:
    """Return today's count of actual external API call attempts."""
    init_db()
    with get_connection() as conn:
        row = conn.execute(
            "SELECT COUNT(*) AS call_count FROM api_calls WHERE usage_date_kst = ?",
            (config.now_kst().date().isoformat(),),
        ).fetchone()
    return int(row["call_count"]) if row else 0


def create_fetch_job(
    job_type: str,
    start_date: str | None = None,
    end_date: str | None = None,
    status: str = "running",
    total_dates: int | None = None,
    completed_dates: int = 0,
    failed_dates: int = 0,
    notes: str | None = None,
) -> int:
    """Create a fetch job row and return its id."""
    init_db()
    with get_connection() as conn:
        cursor = conn.execute(
            """
            INSERT INTO fetch_jobs (
                job_type, start_date, end_date, status, total_dates,
                completed_dates, failed_dates, started_at, notes
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                job_type,
                start_date,
                end_date,
                status,
                total_dates,
                completed_dates,
                failed_dates,
                config.now_kst_iso(),
                notes,
            ),
        )
        return int(cursor.lastrowid)


def update_fetch_job(job_id: int, **fields: Any) -> None:
    """Update selected fields on a fetch job."""
    if not fields:
        return
    allowed = {
        "status",
        "total_dates",
        "completed_dates",
        "failed_dates",
        "started_at",
        "finished_at",
        "notes",
    }
    invalid = sorted(set(fields) - allowed)
    if invalid:
        raise ValueError(f"Unsupported fetch job fields: {', '.join(invalid)}")
    assignments = ", ".join([f"{field} = ?" for field in fields])
    values = list(fields.values()) + [job_id]
    with get_connection() as conn:
        conn.execute(f"UPDATE fetch_jobs SET {assignments} WHERE id = ?", values)
