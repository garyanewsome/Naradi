"""Tallies: things you count, like cups of coffee. One whole number per day,
bumped up or down one at a time. No streaks — the point is the count per day
and how it moves over time. Code does every total."""

from datetime import date, timedelta
from datetime import date as Day

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from app.planner import core
from app.planner.core import _connect

router = APIRouter()

RECENT_DAYS = 7
CHART_DAYS = 30
MAX_COUNT = 10_000


class NewTallyRequest(BaseModel):
    name: str = Field(max_length=100)
    group_name: str | None = Field(default=None, max_length=100)


class TallyUpdateRequest(BaseModel):
    """Whichever of these is sent changes; an empty or null group_name takes the tally out of its group."""

    name: str | None = Field(default=None, max_length=100)
    group_name: str | None = Field(default=None, max_length=100)


class BumpRequest(BaseModel):
    delta: int = Field(default=1, ge=-MAX_COUNT, le=MAX_COUNT)
    # Defaults to today in the app's timezone; the client can name an earlier day.
    date: Day | None = None


def init_tables(conn) -> None:
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS tallies (
            id SERIAL PRIMARY KEY,
            name TEXT NOT NULL UNIQUE,
            created_at TIMESTAMPTZ NOT NULL DEFAULT now()
        )
        """
    )
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS tally_counts (
            tally_id INTEGER NOT NULL REFERENCES tallies(id) ON DELETE CASCADE,
            count_date DATE NOT NULL,
            count INTEGER NOT NULL CHECK (count >= 0),
            PRIMARY KEY (tally_id, count_date)
        )
        """
    )
    # Added after the first release; existing tallies simply have no group.
    conn.execute("ALTER TABLE tallies ADD COLUMN IF NOT EXISTS group_name TEXT")


def summary(counts: dict[date, int], today: date) -> dict:
    """Totals for the card. Weeks start Monday, like the habit amounts."""
    week_start = today - timedelta(days=today.weekday())
    this_week = sum(c for d, c in counts.items() if week_start <= d <= today)
    last_week = sum(c for d, c in counts.items() if week_start - timedelta(days=7) <= d < week_start)
    last_30 = [counts.get(today - timedelta(days=i), 0) for i in range(CHART_DAYS)]
    return {
        "today": counts.get(today, 0),
        "this_week": this_week,
        "last_week": last_week,
        "all_time": sum(counts.values()),
        "average_30": round(sum(last_30) / CHART_DAYS, 1),
    }


def series(counts: dict[date, int], today: date, days: int = CHART_DAYS) -> list[dict]:
    """One point per day, oldest first, zero where nothing was counted."""
    return [
        {"date": (day := today - timedelta(days=i)).isoformat(), "count": counts.get(day, 0)}
        for i in range(days - 1, -1, -1)
    ]


def _counts(conn, tally_id: int) -> dict[date, int]:
    rows = conn.execute("SELECT count_date, count FROM tally_counts WHERE tally_id = %s", (tally_id,)).fetchall()
    return {r["count_date"]: r["count"] for r in rows}


def list_all() -> list[dict]:
    today = core._today()
    with _connect() as conn:
        tallies = conn.execute("SELECT id, name, group_name FROM tallies ORDER BY created_at, id").fetchall()
        return [
            {
                **t,
                "totals": summary(counts := _counts(conn, t["id"]), today),
                "last_7_days": series(counts, today, RECENT_DAYS),
                "last_30_days": series(counts, today),
            }
            for t in tallies
        ]


def _group(name: str | None) -> str | None:
    return " ".join(name.split()) or None if name else None


def create(name: str, group_name: str | None = None) -> int:
    name = " ".join(name.split())
    if not name:
        raise ValueError("Name the tally")
    with _connect() as conn:
        row = conn.execute(
            "INSERT INTO tallies (name, group_name) VALUES (%s, %s) ON CONFLICT (name) DO NOTHING RETURNING id",
            (name, _group(group_name)),
        ).fetchone()
    if row is None:
        raise ValueError(f"There's already a tally called {name}")
    return row["id"]


def bump(tally_id: int, delta: int, on_date: date | None = None) -> int | None:
    """Add delta to a day's count, never below zero. The day's new count, or
    None if the tally doesn't exist."""
    today = core._today()
    on_date = on_date or today
    if on_date > today:
        raise ValueError("That day hasn't happened yet")
    with _connect() as conn:
        if conn.execute("SELECT 1 FROM tallies WHERE id = %s", (tally_id,)).fetchone() is None:
            return None
        row = conn.execute(
            """
            INSERT INTO tally_counts (tally_id, count_date, count) VALUES (%s, %s, GREATEST(%s, 0))
            ON CONFLICT (tally_id, count_date)
            DO UPDATE SET count = GREATEST(tally_counts.count + %s, 0)
            RETURNING count
            """,
            (tally_id, on_date, delta, delta),
        ).fetchone()
    return row["count"]


def rename(tally_id: int, name: str) -> bool:
    """False if the tally doesn't exist; ValueError if the name is empty or taken."""
    name = " ".join(name.split())
    if not name:
        raise ValueError("Name the tally")
    with _connect() as conn:
        if conn.execute("SELECT 1 FROM tallies WHERE name = %s AND id <> %s", (name, tally_id)).fetchone():
            raise ValueError(f"There's already a tally called {name}")
        return conn.execute("UPDATE tallies SET name = %s WHERE id = %s RETURNING id", (name, tally_id)).fetchone() is not None


def set_group(tally_id: int, group_name: str | None) -> bool:
    """Puts the tally in a group, or takes it out with an empty name. False if it doesn't exist."""
    with _connect() as conn:
        return conn.execute(
            "UPDATE tallies SET group_name = %s WHERE id = %s RETURNING id", (_group(group_name), tally_id)
        ).fetchone() is not None


def delete(tally_id: int) -> None:
    with _connect() as conn:
        conn.execute("DELETE FROM tallies WHERE id = %s", (tally_id,))


@router.get("/tallies")
def get_tallies():
    return {"tallies": list_all()}


@router.post("/tallies")
def post_tally(request: NewTallyRequest):
    try:
        return {"id": create(request.name, request.group_name)}
    except ValueError as err:
        raise HTTPException(status_code=400, detail=str(err))


@router.post("/tallies/{tally_id}/bump")
def post_bump(tally_id: int, request: BumpRequest):
    try:
        count = bump(tally_id, request.delta, request.date)
    except ValueError as err:
        raise HTTPException(status_code=400, detail=str(err))
    if count is None:
        raise HTTPException(status_code=404, detail="No such tally")
    return {"count": count}


@router.patch("/tallies/{tally_id}")
def patch_tally(tally_id: int, request: TallyUpdateRequest):
    found = True
    try:
        if "name" in request.model_fields_set and request.name is not None:
            found = rename(tally_id, request.name)
        if found and "group_name" in request.model_fields_set:
            found = set_group(tally_id, request.group_name)
    except ValueError as err:
        raise HTTPException(status_code=400, detail=str(err))
    if not found:
        raise HTTPException(status_code=404, detail="No such tally")
    return {"ok": True}


@router.delete("/tallies/{tally_id}")
def remove_tally(tally_id: int):
    delete(tally_id)
    return {"ok": True}
