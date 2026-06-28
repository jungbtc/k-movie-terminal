from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src import config, database, quota
from src.date_utils import daterange_yyyymmdd
from src.kobis_client import fetch_daily_box_office_result


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Backfill nationwide KOBIS daily top-10 data.")
    parser.add_argument("--start", required=True, help="Start date in yyyymmdd format.")
    parser.add_argument("--end", required=True, help="End date in yyyymmdd format.")
    parser.add_argument("--force", action="store_true", help="Refetch even when rows already exist.")
    parser.add_argument("--sleep", type=float, default=0.2, help="Seconds to sleep after API calls.")
    return parser.parse_args()


def print_progress(target_dt: str, completed: int, total: int, skipped: int, failed: int) -> None:
    print(
        f"{target_dt} | {completed}/{total} complete | skipped={skipped} | failed={failed} | "
        f"usage={quota.get_today_usage_count()} | remaining_safe={quota.remaining_safe_calls()}"
    )


def main() -> None:
    args = parse_args()
    database.init_db()
    dates = daterange_yyyymmdd(args.start, args.end)
    job_id = database.create_fetch_job(
        job_type="nationwide_backfill",
        start_date=args.start,
        end_date=args.end,
        total_dates=len(dates),
        notes="Nationwide daily top-10 backfill.",
    )
    completed = 0
    skipped = 0
    failed = 0

    try:
        for target_dt in dates:
            if not args.force and database.date_exists(target_dt):
                skipped += 1
                completed += 1
                database.update_fetch_job(job_id, completed_dates=completed, failed_dates=failed)
                print_progress(target_dt, completed, len(dates), skipped, failed)
                continue

            try:
                result = fetch_daily_box_office_result(target_dt=target_dt, force=args.force)
                database.upsert_daily_rows(result.rows)
                completed += 1
                if result.source == "api" and args.sleep > 0:
                    time.sleep(args.sleep)
            except RuntimeError as exc:
                if str(exc) == quota.SAFE_STOP_MESSAGE:
                    database.update_fetch_job(
                        job_id,
                        status="quota_stopped",
                        completed_dates=completed,
                        failed_dates=failed,
                        finished_at=config.now_kst_iso(),
                        notes=str(exc),
                    )
                    print(str(exc))
                    return
                failed += 1
                print(f"Failed {target_dt}: {exc}")
            finally:
                database.update_fetch_job(job_id, completed_dates=completed, failed_dates=failed)
                print_progress(target_dt, completed, len(dates), skipped, failed)

        database.update_fetch_job(
            job_id,
            status="finished",
            completed_dates=completed,
            failed_dates=failed,
            finished_at=config.now_kst_iso(),
        )
    except KeyboardInterrupt:
        database.update_fetch_job(
            job_id,
            status="interrupted",
            completed_dates=completed,
            failed_dates=failed,
            finished_at=config.now_kst_iso(),
            notes="Interrupted by user.",
        )
        print("Interrupted. Backfill can be rerun safely.")


if __name__ == "__main__":
    main()
