from __future__ import annotations

import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src import config, database, quota


def main() -> None:
    database.init_db()
    with database.get_connection() as conn:
        row = conn.execute("SELECT COUNT(*) AS row_count FROM daily_box_office").fetchone()
    print(f"Actual API calls today: {quota.get_today_usage_count()}")
    print(f"Daily limit: {config.KOBIS_DAILY_LIMIT}")
    print(f"Safe stop limit: {config.KOBIS_SAFE_STOP_LIMIT}")
    print(f"Remaining safe calls: {quota.remaining_safe_calls()}")
    print(f"Latest DB date: {database.load_latest_date() or 'none'}")
    print(f"daily_box_office rows: {int(row['row_count']) if row else 0}")


if __name__ == "__main__":
    main()
