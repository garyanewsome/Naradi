"""Weigh-ins, which are logged in Otrera (the workout app) and only read here,
in pounds and named as daily_log names them."""

import time

import httpx

from app.config import OTRERA_TOKEN, OTRERA_URL

_TIMEOUT = httpx.Timeout(8.0, connect=3.0)
_PAGE = 200  # the most Otrera gives at once
_FRESH_FOR = 30  # seconds one read is reused
_LB_PER_KG = 2.20462262
FIELDS = ("weight", "weight_pf", "weight_note", "weight_pf_note")

_cache: tuple[float, dict | None, str | None] = (0.0, None, None)


def reset() -> None:
    global _cache
    _cache = (0.0, None, None)


def _pounds(weight: dict | None) -> float | None:
    if weight is None:
        return None
    value = float(weight["value"])
    return value if weight["unit"] == "lb" else round(value * _LB_PER_KG, 2)


def _load() -> dict[str, dict]:
    found, params = {}, {"limit": _PAGE}
    while True:
        response = httpx.get(
            f"{OTRERA_URL}/v1/weigh-ins",
            params=params,
            headers={"Authorization": f"Bearer {OTRERA_TOKEN}"},
            timeout=_TIMEOUT,
        )
        response.raise_for_status()
        body = response.json()
        for item in body["items"]:
            found[item["date"]] = {
                "weight": _pounds(item["home"]),
                "weight_pf": _pounds(item["pf"]),
                "weight_note": item["home_note"],
                "weight_pf_note": item["pf_note"],
            }
        if not body["next_page"]:
            return found
        params = {**params, "page": body["next_page"]}


def read() -> tuple[dict[str, dict] | None, str | None]:
    """({date: fields}, None), or (None, why not, fit to show)."""
    global _cache
    if not OTRERA_TOKEN:
        return None, "Naradi has no Otrera token (OTRERA_TOKEN)"
    at, found, why = _cache
    if at and time.monotonic() - at < _FRESH_FOR:
        return found, why
    found, why = None, None
    try:
        found = _load()
    except httpx.HTTPStatusError as exc:
        why = f"Otrera answered with error {exc.response.status_code}"
    except (httpx.HTTPError, httpx.InvalidURL):
        why = "Otrera couldn't be reached"
    except (ValueError, KeyError, TypeError):
        why = "Otrera's answer couldn't be read"
    _cache = (time.monotonic(), found, why)
    return found, why


def notice(why: str | None) -> str | None:
    return why and f"Weigh-ins may be out of date: {why}"


def problem() -> str | None:
    return notice(read()[1])
