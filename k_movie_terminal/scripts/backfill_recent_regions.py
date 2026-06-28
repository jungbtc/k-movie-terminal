from __future__ import annotations

import argparse
import sys
import time
from datetime import timedelta
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src import config, database, quota
from src.date_utils import DATE_FORMAT, daterange_yyyymmdd, kst_yesterday_yyyymmdd, yyyymmdd_to_date
from src.kobis_client import fetch_daily_box_office_result


# Placeholder wide-area codes. Verify against the KOBIS common code API before
# spending quota on a large regional backfill.
WIDE_AREA_CODES = {
    "Seoul": "0105000000",
    "Busan": "0106000000",
    "Daegu": "0107000000",
    "Incheon": "0108000000",
    "Gwangju": "0109000000",
    "Daejeon": "0110000000",
    "Ulsan": "0111000000",
    "Sejong": "0112000000",
    "Gyeonggi": "0113000000",
    "Gangwon": "0114000000",
    "Chungbuk": "0115000000",
    "Chungnam": "0116000000",
    "Jeonbuk": "0117000000",
    "Jeonnam": "0118000000",
    "Gyeongbuk": "0119000000",
    "Gyeongnam": "0120000000",
    "Jeju": "0121000000",
}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Backfill recent regional daily box office data.")
    parser.add_argument("--days", type=int, default=90, help="Number of recent days to fetch.")
    parser.add_argument("--end", default=kst_yesterday_yyyymmdd(), help="End date in yyyymmdd format.")
    parser.add_argument("--sleep", type=float, default=0.2, help="Seconds to sleep after API calls.")
    parser.add_argument("--force", action="store_true", help="Refetch even when rows already exist.")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    if args.days <= 0:
        raise ValueError("--days must be greater than zero.")
    database.init_db()
    end_date = yyyymmdd_to_date(args.end)
    start_date = end_date - timedelta(days=args.days - 1)
    start = start_date.strftime(DATE_FORMAT)
    dates = daterange_yyyymmdd(start, args.end)
    total_units = len(dates) * len(WIDE_AREA_CODES)
    job_id = database.create_fetch_job(
        job_type="recent_regions_backfill",
        start_date=start,
        end_date=args.end,
        total_dates=total_units,
        notes="Regional codes are placeholders; verify against KOBIS common code API.",
    )

    completed = 0
    skipped = 0
    failed = 0

    try:
        for target_dt in dates:
            for region_name, wide_area_code in WIDE_AREA_CODES.items():
                label = f"{target_dt} {region_name}"
                if not args.force and database.date_exists(target_dt, wide_area_cd=wide_area_code):
                    skipped += 1
                    completed += 1
                    database.update_fetch_job(job_id, completed_dates=completed, failed_dates=failed)
                    print(f"{label} | skipped | {completed}/{total_units} | remaining_safe={quota.remaining_safe_calls()}")
                    continue

                try:
                    result = fetch_daily_box_office_result(
                        target_dt=target_dt,
                        wide_area_cd=wide_area_code,
                        force=args.force,
                    )
                    database.upsert_daily_rows(result.rows)
                    completed += 1
                    if result.source == "api" and args.sleep > 0:
                        time.sleep(args.sleep)
                    print(
                        f"{label} | rows={len(result.rows)} | source={result.source} | "
                        f"{completed}/{total_units} | usage={quota.get_today_usage_count()} | "
                        f"remaining_safe={quota.remaining_safe_calls()}"
                    )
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
                    database.update_fetch_job(job_id, completed_dates=completed, failed_dates=failed)
                    print(f"Failed {label}: {exc}")

        database.update_fetch_job(
            job_id,
            status="finished",
            completed_dates=completed,
            failed_dates=failed,
            finished_at=config.now_kst_iso(),
        )
        print(f"Finished regional backfill. skipped={skipped} failed={failed}")
    except KeyboardInterrupt:
        database.update_fetch_job(
            job_id,
            status="interrupted",
            completed_dates=completed,
            failed_dates=failed,
            finished_at=config.now_kst_iso(),
            notes="Interrupted by user.",
        )
        print("Interrupted. Regional backfill can be rerun safely.")


if __name__ == "__main__":
    main()
