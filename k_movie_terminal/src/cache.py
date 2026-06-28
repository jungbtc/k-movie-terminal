"""Cache key helpers for KOBIS API responses."""

from __future__ import annotations

import hashlib
import json
from typing import Any

from . import database


def normalize_params(params: dict[str, Any]) -> dict[str, str]:
    """Return meaningful API params without API key or empty optional values."""
    normalized: dict[str, str] = {}
    for key, value in params.items():
        if key == "key" or value is None:
            continue
        text = str(value).strip()
        if text == "":
            continue
        normalized[key] = text
    return dict(sorted(normalized.items()))


def hash_params(params: dict[str, Any]) -> str:
    """Hash normalized params so equivalent requests share the same cache key."""
    payload = json.dumps(normalize_params(params), ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def get_cached_response(endpoint_name: str, params: dict[str, Any]) -> dict[str, Any] | None:
    """Return a cached raw response for endpoint and params, if present."""
    row = database.get_api_cache(endpoint_name, hash_params(params))
    if not row:
        return None
    return json.loads(row["response_json"])


def save_cached_response(
    endpoint_name: str,
    endpoint_url: str,
    params: dict[str, Any],
    response_json: dict[str, Any],
    status_code: int | None,
    target_dt: str | None = None,
) -> None:
    """Save a successful raw API response using the normalized cache key."""
    normalized = normalize_params(params)
    database.save_api_cache(
        endpoint_name=endpoint_name,
        endpoint_url=endpoint_url,
        params_hash=hash_params(params),
        params_json=normalized,
        response_json=response_json,
        status_code=status_code,
        target_dt=target_dt,
    )
