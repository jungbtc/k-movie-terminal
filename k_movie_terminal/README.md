# K-Movie Terminal

K-Movie Terminal is a local Korean box-office business intelligence dashboard powered by the KOBIS/KOFIC Open API. It focuses on the product question:

> Is this movie genuinely demanded by audiences, or is it being pushed by screen/showtime allocation?

This is not a fan-ranking page. The dashboard emphasizes screen efficiency, audience demand, showtime pressure, decay risk, under-screened opportunities, and over-screened risk.

## Architecture

Normal dashboard usage is database-only:

```text
KOBIS API -> cached fetch layer -> SQLite database -> Streamlit dashboard
```

The Streamlit app does not call KOBIS from normal UI controls. API traffic is handled by scripts in `scripts/`, and every actual external call is logged in `api_calls`.

## Setup

Use Python 3.11 or newer.

```bash
pip install -r requirements.txt
cp .env.example .env
```

Edit `.env`:

```bash
KOBIS_API_KEY=your_kobis_api_key_here
DATABASE_PATH=data/k_movie_terminal.sqlite
KOBIS_DAILY_LIMIT=3000
KOBIS_SAFE_STOP_LIMIT=2900
```

The app reads `KOBIS_API_KEY` only in fetch scripts. The Streamlit dashboard can open without an API key if the SQLite database already has data.

## Initialize And Fetch

Fetch one day:

```bash
python scripts/fetch_daily.py --date 20260627
```

Fetch yesterday in Korea time:

```bash
python scripts/fetch_daily.py
```

Backfill a range:

```bash
python scripts/backfill.py --start 20260601 --end 20260627
```

Run the dashboard:

```bash
streamlit run app.py
```

Inspect quota and local data status:

```bash
python scripts/inspect_quota.py
```

## Quota Strategy

Assume a KOBIS daily request limit of 3,000 calls per API key.

- The app UI reads from SQLite only.
- KOBIS calls are made by scripts.
- Every successful response is cached in `api_cache`.
- Same endpoint plus same meaningful params will not be called twice unless `--force` is used.
- The API key is removed before cache hashing and is never saved to SQLite.
- Actual external calls are tracked in `api_calls`.
- Fetching stops at 2,900 calls per day by default.
- Cache hits do not count against quota.
- Failed external attempts still count as actual attempts.
- Backfills are safe to interrupt and rerun.

## Recommended Collection Plan

Phase 1: fetch nationwide daily box office first.

```bash
python scripts/backfill.py --start 20200101 --end 20260627
```

That is one API call per day. A 3,000-call daily limit can cover about 3,000 days of nationwide top-10 data.

Phase 2: fetch recent regional data only.

```bash
python scripts/backfill_recent_regions.py --days 90
```

Do not region-backfill 10 years by default. With 17 regions, one year costs about 6,205 calls.

The regional script includes a documented placeholder dictionary for `wideAreaCd` values. Verify and update those codes with the KOBIS common code API before spending quota on large regional jobs.

Phase 3: add movie detail, company, people, or distributor APIs only when the MVP already has enough daily box-office coverage.

## What The Dashboard Shows

- Latest daily top-10 terminal table
- Audience, sales, screen, and showtime efficiency
- Momentum, screen allocation, business, and risk signals
- Signal cards for demand and allocation pressure
- Movie trend charts
- Market health metrics
- Rule-based daily business report

Signals are heuristic business labels, not facts. The UI uses wording like "appears over-screened", "may be under-screened", and "shows screen pressure risk".

## Data Limitations

The MVP uses the KOBIS daily box office JSON endpoint:

```text
http://www.kobis.or.kr/kobisopenapi/webservice/rest/boxoffice/searchDailyBoxOfficeList.json
```

The default collection path stores nationwide top-10 rows. Top-10 data is not the whole market. Regional and Korean/foreign filters are supported in the fetch layer, but the dashboard works even if only nationwide data has been collected.

## Tests

```bash
pytest
```

The test suite covers date validation, safe metric calculations, and business signal assignment.

## Roadmap

- Confirm regional code values against KOBIS common codes.
- Add a controlled movie-detail fetch layer after the daily dataset is useful.
- Add distributor/company analytics only after quota-efficient collection patterns are established.
- Add exportable daily reports.
- Add richer job inspection and cache diagnostics.
