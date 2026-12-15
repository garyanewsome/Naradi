"""Reads lifting from Otrera (the workout app) through its API, as rows shaped
like Naradi's own lift_sets. app/lifts.py merges the two.

A set for a warm-up exercise of the day is left out: warm-ups don't count."""

import threading
import time
from datetime import date, timedelta

import httpx

from app.config import OTRERA_TOKEN, OTRERA_URL

_TIMEOUT = httpx.Timeout(8.0, connect=3.0)
_PAGE = 200  # the most Otrera gives at once
_FRESH_FOR = 30  # seconds one read is reused, so a page or a chat turn asks once
_NAMES_FOR = 300  # seconds the list of names is reused; a failure, a fifth of that
# Each session's sets are a request of their own, so those of an older session
# are kept until its totals change, or for this long.
_SESSION_FOR = 3600
_RECENT = timedelta(days=14)  # newer sessions are always asked for again

# Otrera's set types, in the words the spreadsheet uses.
_SET_TYPES = {
    "top": "top set", "back_off": "back off", "drop": "drop set", "mini": "mini set",
    "giant": "giant set", "myo_match": "myo rep match", "slow": "slow reps",
}

_lock = threading.Lock()
_cache: tuple[float, list[dict], dict, str | None] = (0.0, [], {}, None)
_names: tuple[float, list[str]] = (0.0, [])
_sessions: dict[str, tuple[tuple, float, dict]] = {}


class Unavailable(Exception):
    """Otrera's lifts couldn't be read; the message says why, fit to show."""


def key(name: str) -> str:
    """Capitals and spacing don't make a different exercise."""
    return " ".join(name.split()).casefold()


def _get(path: str, params: dict | None = None, missing_ok: bool = False):
    if not OTRERA_TOKEN:
        raise Unavailable("Naradi has no Otrera token (OTRERA_TOKEN)")
    try:
        response = httpx.get(
            f"{OTRERA_URL}{path}",
            params=params,
            headers={"Authorization": f"Bearer {OTRERA_TOKEN}"},
            timeout=_TIMEOUT,
        )
        if missing_ok and response.status_code == 404:
            return None
        response.raise_for_status()
        return response.json()
    except httpx.HTTPStatusError as exc:
        status = exc.response.status_code
        why = "refused Naradi's token" if status in (401, 403) else f"answered with error {status}"
        raise Unavailable(f"Otrera {why}") from exc
    except (httpx.HTTPError, httpx.InvalidURL) as exc:
        raise Unavailable("Otrera couldn't be reached") from exc
    except ValueError as exc:
        raise Unavailable("Otrera's answer couldn't be read") from exc


def _pages(path: str, params: dict | None = None) -> list[dict]:
    params = {**(params or {}), "limit": _PAGE}
    found = []
    while True:
        body = _get(path, params)
        found += body["items"]
        if not body["next_page"]:
            return found
        params = {**params, "page": body["next_page"]}


def _program(program_id: str) -> dict:
    """The program's name, its days' names and what each day's plan says."""
    found = {"name": None, "days": {}, "warm_ups": set(), "supersets": set(), "targets": {}}
    tree = _get(f"/v1/programs/{program_id}", missing_ok=True)
    if tree is None:
        return found
    found["name"] = tree["name"]
    for day in tree["days"]:
        found["days"][day["id"]] = day["name"]
        for slot in day["slots"]:
            if slot.get("warm_up"):
                found["warm_ups"].add((day["id"], slot["exercise_id"]))
            if slot.get("superset_group") is not None:
                found["supersets"].add((day["id"], slot["exercise_id"]))
            for row in slot["set_rows"]:
                if row.get("rep_target"):
                    found["targets"][row["id"]] = row["rep_target"]["text"]
    return found


def _detail(session: dict) -> dict:
    fingerprint = (session.get("updated_at"), tuple(sorted((session.get("totals") or {}).items())))
    old = date.fromisoformat(session["date"]) < date.today() - _RECENT
    held = _sessions.get(session["id"])
    if old and held and held[0] == fingerprint and time.monotonic() - held[1] < _SESSION_FOR:
        return held[2]
    detail = _get(f"/v1/sessions/{session['id']}")
    _sessions[session["id"]] = (fingerprint, time.monotonic(), detail)
    return detail


def _myo(split: list[dict] | None) -> dict:
    """"12+8++5" and the reps of each kind, or nothing where there's no split."""
    if not split:
        return {"myo_raw": None, "full_reps": None, "rest_pause_reps": None, "partial_reps": None}
    marks = {"full": "+", "rest_pause": "+", "partial": "++"}
    text = "".join(("" if i == 0 else marks[part["type"]]) + str(part["reps"]) for i, part in enumerate(split))
    totals = {kind: sum(p["reps"] for p in split if p["type"] == kind) for kind in marks}
    return {
        "myo_raw": text, "full_reps": totals["full"], "rest_pause_reps": totals["rest_pause"],
        "partial_reps": totals["partial"],
    }


def _number(value) -> float | None:
    return None if value is None else float(value)


def _rows(session: dict, detail: dict, program: dict, exercises: dict) -> list[dict]:
    day_id = session.get("day_id")
    sets = sorted(
        (s for s in detail["sets"]
         if not s.get("deleted_at") and (day_id, s["exercise_id"]) not in program["warm_ups"]),
        key=lambda s: (s["position"], s["id"]),
    )
    order: dict[str, int] = {}
    notes: dict[str, list[str]] = {}
    for item in sets:
        order.setdefault(item["exercise_id"], len(order) + 1)
        said = notes.setdefault(item["exercise_id"], [])
        if item.get("note") and item["note"] not in said:
            said.append(item["note"])
    rows = []
    for item in sets:
        exercise = exercises[item["exercise_id"]]
        weight = item.get("weight") or {}
        total = _number(weight.get("total"))
        row = {
            "workout_date": date.fromisoformat(session["date"]),
            "session": program["days"].get(day_id) or session.get("label"),
            "program": program["name"],
            "exercise": exercise["name"],
            "bodyweight": total is None and exercise.get("weight_shape") in ("bodyweight", "assisted"),
            "weight": total,
            "unit": None if total is None else weight["unit"],
            "reps": item.get("reps") or 0,
            "set_type": _SET_TYPES.get(item.get("set_type"), item.get("set_type")),
            "target": program["targets"].get(item.get("set_row_id")),
            "per_side": _number(weight.get("per_side")),
            "base_weight": _number(weight.get("base")),
            "base_kind": None,
            "myo": bool(item.get("rest_pause")),
            "superset": (day_id, item["exercise_id"]) in program["supersets"],
            "note": "; ".join(notes[item["exercise_id"]]) or None,
            "exercise_order": order[item["exercise_id"]],
            **_myo(item.get("split")),
        }
        # A held exercise: seconds in place of reps.
        if item.get("seconds") and not item.get("reps"):
            row["seconds"] = item["seconds"]
        rows.append(row)
    return rows


def load() -> tuple[list[dict], dict]:
    """Every lifting set in Otrera, oldest day first and in order within a day,
    and {key of each name and alias: the exercise's name}. Raises Unavailable."""
    try:
        sessions = _pages("/v1/sessions", {"kind": "lifting"})
        # Totals leave warm-ups out, so none counted means nothing to read.
        sessions = [s for s in sessions if s["totals"]["sets"]]
        if not sessions:
            return [], {}
        exercises = {e["id"]: e for e in _pages("/v1/exercises")}
        programs = {i: _program(i) for i in {s["program_id"] for s in sessions if s.get("program_id")}}
        none = {"name": None, "days": {}, "warm_ups": set(), "supersets": set(), "targets": {}}
        planned = [(s, programs.get(s.get("program_id"), none)) for s in sessions]
        planned.sort(key=lambda p: (
            p[0]["date"], p[1]["days"].get(p[0].get("day_id")) or p[0].get("label") or "",
            p[0].get("started_at") or "",
        ))
        rows = []
        for session, program in planned:
            detail = _detail(session)
            for item in detail["sets"]:
                if item["exercise_id"] not in exercises:  # removed or merged since
                    exercises[item["exercise_id"]] = _get(f"/v1/exercises/{item['exercise_id']}")
            said = _rows(session, detail, program, exercises)
            for row in said:
                row["unfinished"] = session.get("status") != "done"
            rows += said
        names = {
            key(said): exercise["name"]
            for exercise in exercises.values() if not exercise.get("deleted_at")
            for said in [*exercise.get("aliases", []), exercise["name"]]
        }
    except (ValueError, KeyError, TypeError, AttributeError) as exc:
        raise Unavailable("Otrera's answer couldn't be read") from exc
    return rows, names


def read() -> tuple[list[dict], dict, str | None]:
    """(rows, names, None), or ([], {}, why not)."""
    global _cache
    with _lock:
        until, rows, names, problem = _cache
        if time.monotonic() >= until:
            try:
                (rows, names), problem = load(), None
            except Unavailable as exc:
                rows, names, problem = [], {}, str(exc)
            _cache = (time.monotonic() + _FRESH_FOR, rows, names, problem)
    return [dict(r) for r in rows], names, problem


def names() -> list[str]:
    """Every exercise Otrera knows, for spotting one in a chat message. Reused
    for a few minutes, since it is asked on most chat turns."""
    global _names
    until, known = _names
    if time.monotonic() < until:
        return known
    failed = False
    try:
        known = [e["name"] for e in _pages("/v1/exercises")]
    except (Unavailable, KeyError, TypeError):
        failed = True
    _names = (time.monotonic() + (_NAMES_FOR / 5 if failed else _NAMES_FOR), known)
    return known
