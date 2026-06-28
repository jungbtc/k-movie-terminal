from __future__ import annotations

import argparse
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src import database, quota
from src.date_utils import kst_yesterday_yyyymmdd
from src.kobis_client import fetch_daily_box_office_result


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Fetch one KOBIS daily box office list into SQLite.")
    parser.add_argument("--date", default=kst_yesterday_yyyymmdd(), help="Target date in yyyymmdd format. Defaults to yesterday in KST.")
    parser.add_argument("--rep-nation", choices=["K", "F"], default=None, help="K for Korean film, F for foreign film.")
    parser.add_argument("--multi-movie", choices=["Y", "N"], default=None, help="Y for diversity film, N for commercial film.")
    parser.add_argument("--wide-area-code", default=None, help="Optional KOBIS wide area code.")
    parser.add_argument("--force", action="store_true", help="Bypass local API cache and call KOBIS again.")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    database.init_db()
    result = fetch_daily_box_office_result(
        target_dt=args.date,
        multi_movie_yn=args.multi_movie,
        rep_nation_cd=args.rep_nation,
        wide_area_cd=args.wide_area_code,
        force=args.force,
    )
    saved_count = database.upsert_daily_rows(result.rows)
    print(f"Target date: {result.target_dt}")
    print(f"Rows fetched: {len(result.rows)}")
    print(f"Rows saved: {saved_count}")
    print(f"Source: {result.source}")
    print(f"Actual API calls today: {quota.get_today_usage_count()}")
    print(f"Remaining safe calls: {quota.remaining_safe_calls()}")


if __name__ == "__main__":
    main()
