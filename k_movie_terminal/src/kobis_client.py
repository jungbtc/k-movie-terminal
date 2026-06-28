"""Cached KOBIS/KOFIC API client for daily box office data."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import requests

from . import cache, config, database, quota
from .date_utils import yyyymmdd_to_date


DAILY_BOX_OFFICE_ENDPOINT = "daily_box_office"
DAILY_BOX_OFFICE_URL = "http://www.kobis.or.kr/kobisopenapi/webservice/rest/boxoffice/searchDailyBoxOfficeList.json"

INT_FIELDS = {
    "rank": "rank",
    "rankInten": "rank_inten",
    "salesAmt": "sales_amt",
    "salesInten": "sales_inten",
    "salesAcc": "sales_acc",
    "audiCnt": "audi_cnt",
    "audiInten": "audi_inten",
    "audiAcc": "audi_acc",
    "scrnCnt": "scrn_cnt",
    "showCnt": "show_cnt",
}

FLOAT_FIELDS = {
    "salesShare": "sales_share",
    "salesChange": "sales_change",
    "audiChange": "audi_change",
}

TEXT_FIELDS = {
    "movieCd": "movie_cd",
    "movieNm": "movie_nm",
    "openDt": "open_dt",
    "rankOldAndNew": "rank_old_and_new",
}


@dataclass(frozen=True)
class FetchDailyResult:
    """Result object for scripts that need source metadata."""

    rows: list[dict[str, Any]]
    source: str
    target_dt: str
    cache_hit: bool
    params_hash: str


def _to_int(value: Any) -> int | None:
    if value is None:
        return None
    text = str(value).replace(",", "").strip()
    if text == "":
        return None
    try:
        return int(float(text))
    except ValueError:
        return None


def _to_float(value: Any) -> float | None:
    if value is None:
        return None
    text = str(value).replace(",", "").strip()
    if text == "":
        return None
    try:
        return float(text)
    except ValueError:
        return None


def _build_params(
    target_dt: str,
    api_key: str | None = None,
    item_per_page: int = 10,
    multi_movie_yn: str | None = None,
    rep_nation_cd: str | None = None,
    wide_area_cd: str | None = None,
) -> dict[str, Any]:
    params: dict[str, Any] = {
        "targetDt": target_dt,
        "itemPerPage": item_per_page,
        "multiMovieYn": multi_movie_yn,
        "repNationCd": rep_nation_cd,
        "wideAreaCd": wide_area_cd,
    }
    if api_key:
        params["key"] = api_key
    return params


def _extract_error(data: dict[str, Any]) -> str | None:
    fault = data.get("faultInfo")
    if not fault:
        return None
    message = fault.get("message") or "KOBIS returned an error response."
    code = fault.get("errorCode")
    return f"{message} (code: {code})" if code else message


def _normalize_response(
    response_json: dict[str, Any],
    target_dt: str,
    multi_movie_yn: str | None,
    rep_nation_cd: str | None,
    wide_area_cd: str | None,
) -> list[dict[str, Any]]:
    box_office = response_json.get("boxOfficeResult") or {}
    items = box_office.get("dailyBoxOfficeList") or []
    rows: list[dict[str, Any]] = []
    fetched_at = config.now_kst_iso()

    for item in items:
        row: dict[str, Any] = {
            "target_dt": target_dt,
            "multi_movie_yn": database.normalize_filter_value(multi_movie_yn),
            "rep_nation_cd": database.normalize_filter_value(rep_nation_cd),
            "wide_area_cd": database.normalize_filter_value(wide_area_cd),
            "fetched_at": fetched_at,
        }
        for source, target in TEXT_FIELDS.items():
            value = item.get(source)
            row[target] = str(value).strip() if value is not None else ""
        for source, target in INT_FIELDS.items():
            row[target] = _to_int(item.get(source))
        for source, target in FLOAT_FIELDS.items():
            row[target] = _to_float(item.get(source))
        rows.append(row)
    return rows


def fetch_daily_box_office_result(
    target_dt: str,
    item_per_page: int = 10,
    multi_movie_yn: str | None = None,
    rep_nation_cd: str | None = None,
    wide_area_cd: str | None = None,
    force: bool = False,
) -> FetchDailyResult:
    """Fetch one daily box office list through cache and quota controls."""
    yyyymmdd_to_date(target_dt)
    if not 1 <= item_per_page <= 10:
        raise ValueError("item_per_page must be between 1 and 10 for the KOBIS daily endpoint.")

    params_without_key = _build_params(
        target_dt=target_dt,
        item_per_page=item_per_page,
        multi_movie_yn=multi_movie_yn,
        rep_nation_cd=rep_nation_cd,
        wide_area_cd=wide_area_cd,
    )
    params_hash = cache.hash_params(params_without_key)

    if not force:
        cached_response = cache.get_cached_response(DAILY_BOX_OFFICE_ENDPOINT, params_without_key)
        if cached_response is not None:
            rows = _normalize_response(cached_response, target_dt, multi_movie_yn, rep_nation_cd, wide_area_cd)
            return FetchDailyResult(rows=rows, source="cache", target_dt=target_dt, cache_hit=True, params_hash=params_hash)

    quota.assert_can_make_api_call()
    api_key = config.require_kobis_api_key()
    params = {**params_without_key, "key": api_key}
    sanitized_params = cache.normalize_params(params)

    try:
        response = requests.get(DAILY_BOX_OFFICE_URL, params=params, timeout=20)
        status_code = response.status_code
    except requests.RequestException as exc:
        database.log_api_call(
            endpoint_name=DAILY_BOX_OFFICE_ENDPOINT,
            params_hash=params_hash,
            params_json=sanitized_params,
            target_dt=target_dt,
            status="request_error",
            status_code=None,
            error_message=str(exc),
        )
        raise RuntimeError(f"KOBIS request failed for {target_dt}: {exc}") from exc

    try:
        response_json = response.json()
    except ValueError as exc:
        database.log_api_call(
            endpoint_name=DAILY_BOX_OFFICE_ENDPOINT,
            params_hash=params_hash,
            params_json=sanitized_params,
            target_dt=target_dt,
            status="json_error",
            status_code=status_code,
            error_message="KOBIS response was not valid JSON.",
        )
        raise RuntimeError(f"KOBIS response for {target_dt} was not valid JSON.") from exc

    if status_code >= 400:
        database.log_api_call(
            endpoint_name=DAILY_BOX_OFFICE_ENDPOINT,
            params_hash=params_hash,
            params_json=sanitized_params,
            target_dt=target_dt,
            status="http_error",
            status_code=status_code,
            error_message=response.text[:500],
        )
        raise RuntimeError(f"KOBIS HTTP error {status_code} for {target_dt}.")

    kobis_error = _extract_error(response_json)
    if kobis_error:
        database.log_api_call(
            endpoint_name=DAILY_BOX_OFFICE_ENDPOINT,
            params_hash=params_hash,
            params_json=sanitized_params,
            target_dt=target_dt,
            status="kobis_error",
            status_code=status_code,
            error_message=kobis_error,
        )
        raise RuntimeError(f"KOBIS error for {target_dt}: {kobis_error}")

    if "boxOfficeResult" not in response_json:
        database.log_api_call(
            endpoint_name=DAILY_BOX_OFFICE_ENDPOINT,
            params_hash=params_hash,
            params_json=sanitized_params,
            target_dt=target_dt,
            status="missing_fields",
            status_code=status_code,
            error_message="Response did not contain boxOfficeResult.",
        )
        raise RuntimeError(f"KOBIS response for {target_dt} did not contain boxOfficeResult.")

    database.log_api_call(
        endpoint_name=DAILY_BOX_OFFICE_ENDPOINT,
        params_hash=params_hash,
        params_json=sanitized_params,
        target_dt=target_dt,
        status="success",
        status_code=status_code,
        error_message=None,
    )
    cache.save_cached_response(
        endpoint_name=DAILY_BOX_OFFICE_ENDPOINT,
        endpoint_url=DAILY_BOX_OFFICE_URL,
        params=params,
        response_json=response_json,
        status_code=status_code,
        target_dt=target_dt,
    )
    rows = _normalize_response(response_json, target_dt, multi_movie_yn, rep_nation_cd, wide_area_cd)
    return FetchDailyResult(rows=rows, source="api", target_dt=target_dt, cache_hit=False, params_hash=params_hash)


def fetch_daily_box_office(
    target_dt: str,
    item_per_page: int = 10,
    multi_movie_yn: str | None = None,
    rep_nation_cd: str | None = None,
    wide_area_cd: str | None = None,
    force: bool = False,
) -> list[dict[str, Any]]:
    """Return normalized daily box office rows."""
    return fetch_daily_box_office_result(
        target_dt=target_dt,
        item_per_page=item_per_page,
        multi_movie_yn=multi_movie_yn,
        rep_nation_cd=rep_nation_cd,
        wide_area_cd=wide_area_cd,
        force=force,
    ).rows
