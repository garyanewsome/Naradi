"""The daily body and food numbers on the Fitness page: weigh-in, calories
burned and eaten, and macros. One row per day, filled in a piece at a time.
Code does every difference and average. Weeks run Monday to Sunday.

Weigh-ins are logged in Otrera and read from there. The weight columns here are
what was recorded before that, shown only when Otrera can't be read."""

import datetime
from decimal import ROUND_HALF_UP, Decimal

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, ConfigDict, Field

from app import otrera_weights
from app.planner import core

router = APIRouter()

# "weight" is the home weigh-in, "weight_pf" the one at the gym.
WEIGHTS = ("weight", "weight_pf")
CALORIES = ("burned_total", "burned_active", "calories_in", "carbs_g", "fat_g", "protein_g")
NUMBERS = (*WEIGHTS, *CALORIES)
TEXTS = ("weight_note", "weight_pf_note", "calories_as_of", "body_note", "gym_session", "gym_note")
FIELDS = (*NUMBERS, "calories_partial", *TEXTS)
_PLACES = {"weight": "0.01", "weight_pf": "0.01", "carbs_g": "0.1", "fat_g": "0.1", "protein_g": "0.1"}


def _number(low: float, high: float):
    return Field(default=None, ge=low, le=high, allow_inf_nan=False)


class DayRequest(BaseModel):
    """Only the fields sent are changed; null clears one."""

    model_config = ConfigDict(extra="forbid")

    weight: float | None = _number(40, 1000)  # pounds
    burned_total: float | None = _number(0, 20000)
    burned_active: float | None = _number(0, 20000)
    calories_in: float | None = _number(0, 20000)
    protein_g: float | None = _number(0, 2000)
    carbs_g: float | None = _number(0, 2000)
    fat_g: float | None = _number(0, 2000)
    weight_pf: float | None = _number(40, 1000)
    # True while the day's calories are still "so far": left out of averages.
    calories_partial: bool | None = None
    weight_note: str | None = Field(default=None, max_length=2000)
    weight_pf_note: str | None = Field(default=None, max_length=2000)
    calories_as_of: str | None = Field(default=None, max_length=20)
    body_note: str | None = Field(default=None, max_length=2000)
    gym_session: str | None = Field(default=None, max_length=2000)
    gym_note: str | None = Field(default=None, max_length=2000)


def public(row: dict) -> dict:
    day = {name: None if row[name] is None else float(row[name]) for name in NUMBERS}
    day.update({name: row[name] for name in TEXTS})
    day["calories_partial"] = row["calories_partial"]
    both = day["calories_in"] is not None and day["burned_total"] is not None
    # Eaten minus burned: negative is a deficit.
    day["balance"] = round(day["calories_in"] - day["burned_total"]) if both else None
    return {"date": row["log_date"].isoformat(), **day}


def _with_weigh_ins(days: list[dict], start: datetime.date, end: datetime.date) -> list[dict]:
    """The days, oldest first, with Otrera's weigh-ins in place of our own."""
    weighed, _ = otrera_weights.read()
    if weighed is None:
        return days
    blank = dict.fromkeys(otrera_weights.FIELDS)
    found = {day["date"]: {**day, **blank} for day in days}
    for on, entry in weighed.items():
        if start.isoformat() <= on <= end.isoformat():
            if on not in found:
                empty = dict.fromkeys((*NUMBERS, *TEXTS))
                found[on] = {"date": on, **empty, "calories_partial": False, "balance": None}
            found[on].update(entry)
    said = (*NUMBERS, *TEXTS)
    return [found[on] for on in sorted(found) if any(found[on][name] is not None for name in said)]


def _value(name: str, value):
    if name in NUMBERS:
        return None if value is None else Decimal(str(value)).quantize(Decimal(_PLACES.get(name, "1")), ROUND_HALF_UP)
    if name == "calories_partial":
        return bool(value)
    return (value or "").strip() or None


def save(on: datetime.date, request: DayRequest, conn=None) -> dict | None:
    """Changes the fields sent and returns the day, or None if nothing is
    left on it."""
    if on > core._today():
        raise ValueError("That date is in the future")
    sent = {name: _value(name, value) for name, value in request.model_dump(exclude_unset=True).items()}
    if not sent:
        raise ValueError("Nothing to save")
    if conn is not None:
        return _save(conn, on, sent)
    with core._connect() as own:
        return _save(own, on, sent)


def _save(conn, on: datetime.date, sent: dict) -> dict | None:
    conn.execute("SELECT pg_advisory_xact_lock(hashtext('daily_log'))")
    row = conn.execute("SELECT * FROM daily_log WHERE log_date = %s", (on,)).fetchone()
    merged = {name: sent[name] if name in sent else (row[name] if row else None) for name in FIELDS}
    merged["calories_partial"] = bool(merged["calories_partial"])
    total, active = merged["burned_total"], merged["burned_active"]
    if total is not None and active is not None and active > total:
        raise ValueError(f"{on:%b %-d}: active calories can't be more than total calories burned")
    if all(merged[name] is None for name in (*NUMBERS, *TEXTS)):
        conn.execute("DELETE FROM daily_log WHERE log_date = %s", (on,))
        return None
    # With no calories left there is nothing to be partial about.
    if all(merged[name] is None for name in CALORIES):
        merged["calories_partial"], merged["calories_as_of"] = False, None
    columns = ", ".join(FIELDS)
    marks = ", ".join(f"%({name})s" for name in FIELDS)
    updates = ", ".join(f"{name} = EXCLUDED.{name}" for name in FIELDS)
    saved = conn.execute(
        f"""
        INSERT INTO daily_log (log_date, {columns}) VALUES (%(log_date)s, {marks})
        ON CONFLICT (log_date) DO UPDATE SET {updates}, updated_at = now()
        RETURNING *
        """,
        {**merged, "log_date": on},
    ).fetchone()
    return public(saved)


def summary(days: list[dict], start: datetime.date, end: datetime.date) -> dict:
    """Averages over the days that have each number, with how many that was."""
    inside = [d for d in days if start.isoformat() <= d["date"] <= end.isoformat()]
    averages, counts = {}, {}
    for name in (*NUMBERS, "balance"):
        # Unfinished calorie days would drag the averages down.
        counted = [d for d in inside if not (d["calories_partial"] and name not in WEIGHTS)]
        values = [d[name] for d in counted if d[name] is not None]
        places = 1 if name in _PLACES else 0
        averages[name] = round(sum(values) / len(values), places) if values else None
        counts[name] = len(values)
    return {"start": start.isoformat(), "days": len(inside), "average": averages, "counts": counts}


def week_summary(days: list[dict], start: datetime.date) -> dict:
    return summary(days, start, start + datetime.timedelta(days=6))


def between(conn, start: datetime.date, end: datetime.date) -> list[dict]:
    """Logged days in the range, oldest first."""
    rows = conn.execute(
        "SELECT * FROM daily_log WHERE log_date BETWEEN %s AND %s ORDER BY log_date", (start, end)
    ).fetchall()
    return _with_weigh_ins([public(row) for row in rows], start, end)


def log(weeks: int) -> dict:
    today = core._today()
    monday = today - datetime.timedelta(days=today.weekday())
    start = monday - datetime.timedelta(weeks=weeks - 1)
    last_monday = monday - datetime.timedelta(weeks=1)
    with core._connect() as conn:
        rows = conn.execute(
            "SELECT * FROM daily_log WHERE log_date >= %s ORDER BY log_date", (min(start, last_monday),)
        ).fetchall()
    days = _with_weigh_ins([public(row) for row in rows], min(start, last_monday), today)[::-1]
    return {
        "today": today.isoformat(),
        "start": start.isoformat(),
        "days": [d for d in days if d["date"] >= start.isoformat()],
        "this_week": week_summary(days, monday),
        "last_week": week_summary(days, last_monday),
        "weight_problem": otrera_weights.problem(),
    }


@router.get("/daily")
def get_daily(weeks: int = Query(default=13, ge=1, le=520)):
    return log(weeks)


@router.put("/daily/{on}")
def put_daily(on: datetime.date, request: DayRequest):
    if request.model_fields_set & set(otrera_weights.FIELDS):
        raise HTTPException(status_code=400, detail="Weigh-ins are logged in Otrera")
    try:
        return {"day": save(on, request)}
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


def init_tables(conn) -> None:
    """Creates this feature's tables (see core.table_setup_steps; never drop or
    recreate one, only add)."""
    # Daily body and food numbers (app/daily_log.py). Weight is in pounds.
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS daily_log (
            log_date DATE PRIMARY KEY,
            weight NUMERIC(6, 2),
            burned_total INTEGER,
            burned_active INTEGER,
            calories_in INTEGER,
            protein_g NUMERIC(6, 1),
            carbs_g NUMERIC(6, 1),
            fat_g NUMERIC(6, 1),
            updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
        )
        """
    )
    # What the daily note also records (app/daily_import.py).
    conn.execute(
        """
        ALTER TABLE daily_log
            ADD COLUMN IF NOT EXISTS weight_pf NUMERIC(6, 2),
            ADD COLUMN IF NOT EXISTS calories_partial BOOLEAN NOT NULL DEFAULT false,
            ADD COLUMN IF NOT EXISTS weight_note TEXT,
            ADD COLUMN IF NOT EXISTS weight_pf_note TEXT,
            ADD COLUMN IF NOT EXISTS calories_as_of TEXT,
            ADD COLUMN IF NOT EXISTS body_note TEXT,
            ADD COLUMN IF NOT EXISTS gym_session TEXT,
            ADD COLUMN IF NOT EXISTS gym_note TEXT
        """
    )
