"""Activities: walks, rides, a deep squat sit. They are logged in Otrera (the
workout app) and only read here, through its API. Gym lifting lives in
workouts.py / workout_import.py."""

import time
from datetime import date

import httpx
from fastapi import APIRouter

from app.config import OTRERA_TOKEN, OTRERA_URL
from app.planner import core

router = APIRouter()

_TIMEOUT = httpx.Timeout(8.0, connect=3.0)
_PAGE = 200  # the most Otrera gives at once
_NAMES_FOR = 300  # seconds the list of names is reused; a failure, a fifth of that
_names: tuple[float, list[str]] = (0.0, [])


class Unavailable(Exception):
    """Activities couldn't be read; the message is fit to show."""


def _entry(item: dict) -> dict:
    distance = item.get("distance")
    return {
        "id": item["id"],
        "activity_date": date.fromisoformat(item["date"]),
        "activity": item["type"],
        "distance": None if distance is None else float(distance["value"]),
        "distance_unit": None if distance is None else distance["unit"],
        "duration_seconds": item.get("seconds"),
        "note": item.get("note"),
    }


def entries(start: date | None = None, end: date | None = None) -> list[dict]:
    """Oldest first; activity_date is a date object. Raises Unavailable."""
    if not OTRERA_TOKEN:
        raise Unavailable("Activities can't be shown: Naradi has no Otrera token (OTRERA_TOKEN)")
    params = {"limit": _PAGE}
    if start:
        params["from"] = start.isoformat()
    if end:
        params["to"] = end.isoformat()
    found = []
    try:
        while True:
            response = httpx.get(
                f"{OTRERA_URL}/v1/activities",
                params=params,
                headers={"Authorization": f"Bearer {OTRERA_TOKEN}"},
                timeout=_TIMEOUT,
            )
            response.raise_for_status()
            body = response.json()
            found += [_entry(item) for item in body["items"]]
            if not body["next_page"]:
                break
            params = {**params, "page": body["next_page"]}
    except httpx.HTTPStatusError as exc:
        status = exc.response.status_code
        why = "refused Naradi's token" if status in (401, 403) else f"answered with error {status}"
        raise Unavailable(f"Activities can't be shown: Otrera {why}") from exc
    except (httpx.HTTPError, httpx.InvalidURL) as exc:
        raise Unavailable("Activities can't be shown: Otrera couldn't be reached") from exc
    except (ValueError, KeyError, TypeError) as exc:
        raise Unavailable("Activities can't be shown: Otrera's answer couldn't be read") from exc
    return found[::-1]  # Otrera lists newest first


def read(start: date | None = None, end: date | None = None) -> tuple[list[dict], str | None]:
    """(entries, None), or ([], why not) for a page that can do without them."""
    try:
        return entries(start, end), None
    except Unavailable as exc:
        return [], str(exc)


def names() -> list[str]:
    """Every activity logged, for spotting one in a chat message. Reused for a
    few minutes, since it is asked on most chat turns."""
    global _names
    until, known = _names
    if time.monotonic() < until:
        return known
    logged, problem = read()
    if problem is None:
        known = list(dict.fromkeys(r["activity"] for r in logged))
    _names = (time.monotonic() + (_NAMES_FOR / 5 if problem else _NAMES_FOR), known)
    return known


@router.get("/activities")
def get_activities(start: date | None = None, end: date | None = None):
    logged, problem = read(start, end)
    return {
        "entries": [
            {**{k: v for k, v in row.items() if k != "activity_date"}, "date": row["activity_date"].isoformat()}
            for row in reversed(logged)
        ],
        "error": problem,
    }


def init_tables(conn) -> None:
    """Creates this feature's tables (see core.table_setup_steps; never drop or
    recreate one, only add)."""
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS walks (
            id SERIAL PRIMARY KEY,
            paste_id INTEGER NOT NULL REFERENCES workout_pastes(id),
            workout_date DATE NOT NULL,
            position INTEGER NOT NULL,
            activity TEXT NOT NULL,
            distance NUMERIC(8, 2),
            distance_unit TEXT CHECK (distance_unit IN ('mi', 'km')),
            duration_seconds INTEGER
        )
        """
    )
    # What Naradi logged before Otrera took activities over. Its entries were
    # copied to Otrera, so it is kept as a record and no longer read or
    # written. The walks table above was copied into it once, when it was
    # first created.
    first_time = conn.execute("SELECT to_regclass('activities') AS found").fetchone()["found"] is None
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS activities (
            id SERIAL PRIMARY KEY,
            paste_id INTEGER REFERENCES workout_pastes(id),
            activity_date DATE NOT NULL,
            activity TEXT NOT NULL,
            distance NUMERIC(8, 2),
            distance_unit TEXT CHECK (distance_unit IN ('mi', 'km')),
            duration_seconds INTEGER,
            created_at TIMESTAMPTZ NOT NULL DEFAULT now()
        )
        """
    )
    if first_time:
        conn.execute(
            """
            INSERT INTO activities (paste_id, activity_date, activity, distance, distance_unit, duration_seconds)
            SELECT paste_id, workout_date, activity, distance, distance_unit, duration_seconds
            FROM walks ORDER BY workout_date, position
            """
        )
    # Where an activity came from: typed, pasted or read from a daily note.
    conn.execute("ALTER TABLE activities ADD COLUMN IF NOT EXISTS source TEXT")
