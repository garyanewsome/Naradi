"""Habits: things you do on a day, with a streak and a seven-day row, or that
count a number (see amounts.py). The routes for a habit's log, order, history
and delete are here; creating one and its settings and amounts are in amounts.py."""

from datetime import date, timedelta

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from app.planner import core
from app.planner.core import _connect
from app.planner.trackers import amounts as habit_amounts

router = APIRouter()


class HabitLogRequest(BaseModel):
    name: str


class HabitOrderRequest(BaseModel):
    ids: list[int] = Field(max_length=200)


class HabitDayRequest(BaseModel):
    date: str
    logged: bool


def init_tables(conn) -> None:
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS habits (
            id SERIAL PRIMARY KEY,
            name TEXT NOT NULL UNIQUE,
            created_at TIMESTAMPTZ NOT NULL DEFAULT now()
        )
        """
    )
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS habit_logs (
            id SERIAL PRIMARY KEY,
            habit_id INTEGER NOT NULL REFERENCES habits(id) ON DELETE CASCADE,
            logged_date DATE NOT NULL,
            UNIQUE (habit_id, logged_date)
        )
        """
    )
    # Habits that count something (trackers/amounts.py). A unit turns
    # counting on; each logged day then holds one number.
    conn.execute(
        """
        ALTER TABLE habits
            ADD COLUMN IF NOT EXISTS unit TEXT,
            ADD COLUMN IF NOT EXISTS add_up BOOLEAN NOT NULL DEFAULT true,
            ADD COLUMN IF NOT EXISTS hide_streak BOOLEAN NOT NULL DEFAULT false
        """
    )
    conn.execute("ALTER TABLE habit_logs ADD COLUMN IF NOT EXISTS amount NUMERIC(10, 2)")
    # Hand-set order on the Habits tab; habits never ordered sort last, by name.
    conn.execute("ALTER TABLE habits ADD COLUMN IF NOT EXISTS position INTEGER")


def delete_habit(habit_id: int) -> None:
    # habit_logs has ON DELETE CASCADE on its habit_id foreign key, so its
    # rows for this habit go with it — no separate cleanup needed.
    with _connect() as conn:
        conn.execute("DELETE FROM habits WHERE id = %s", (habit_id,))


def get_or_create_habit(name: str) -> dict:
    with _connect() as conn:
        row = conn.execute(
            """
            INSERT INTO habits (name) VALUES (%s)
            ON CONFLICT (name) DO UPDATE SET name = EXCLUDED.name
            RETURNING id, name
            """,
            (name,),
        ).fetchone()
    return dict(row)


def log_habit(name: str, on_date: date | None = None) -> dict:
    on_date = on_date or core._today()
    habit = get_or_create_habit(name)
    with _connect() as conn:
        conn.execute(
            """
            INSERT INTO habit_logs (habit_id, logged_date) VALUES (%s, %s)
            ON CONFLICT (habit_id, logged_date) DO NOTHING
            """,
            (habit["id"], on_date),
        )
    return habit


def habit_streak(name: str) -> int:
    """Consecutive days logged, counting back from today (or yesterday, so
    a habit already logged yesterday doesn't show as broken before today's
    log happens)."""
    with _connect() as conn:
        habit = conn.execute("SELECT id FROM habits WHERE name = %s", (name,)).fetchone()
        if not habit:
            return 0
        rows = conn.execute(
            "SELECT logged_date FROM habit_logs WHERE habit_id = %s ORDER BY logged_date DESC",
            (habit["id"],),
        ).fetchall()

    logged_dates = {row["logged_date"] for row in rows}
    if not logged_dates:
        return 0

    today = core._today()
    cursor = today if today in logged_dates else today.fromordinal(today.toordinal() - 1)
    streak = 0
    while cursor in logged_dates:
        streak += 1
        cursor = cursor.fromordinal(cursor.toordinal() - 1)
    return streak


def set_habit_order(habit_ids: list[int]) -> None:
    """Store the order the habits are shown in: first id first. Ids that no
    longer exist are ignored."""
    with _connect() as conn:
        for position, habit_id in enumerate(habit_ids):
            conn.execute("UPDATE habits SET position = %s WHERE id = %s", (position, habit_id))


def habit_amounts_by_day(conn, habit_id: int) -> dict[date, float]:
    rows = conn.execute(
        "SELECT logged_date, amount::float8 AS amount FROM habit_logs WHERE habit_id = %s AND amount IS NOT NULL",
        (habit_id,),
    ).fetchall()
    return {row["logged_date"]: row["amount"] for row in rows}


def habit_history(habit_id: int) -> dict | None:
    """Every date this habit was logged, for the calendar popup. `today` is
    the app's own timezone-aware date so the calendar agrees with the streak
    about which day it is. None if the habit doesn't exist."""
    today = core._today()
    with _connect() as conn:
        habit = conn.execute(
            "SELECT id, name, unit, add_up, hide_streak FROM habits WHERE id = %s", (habit_id,)
        ).fetchone()
        if habit is None:
            return None
        rows = conn.execute(
            "SELECT logged_date FROM habit_logs WHERE habit_id = %s ORDER BY logged_date",
            (habit_id,),
        ).fetchall()
        amounts = habit_amounts_by_day(conn, habit_id)
    return {
        **habit,
        "today": today.isoformat(),
        "dates": [row["logged_date"].isoformat() for row in rows],
        "amounts": {day.isoformat(): n for day, n in amounts.items()},
        "chart": habit_amounts.chart(amounts, habit["add_up"], today),
    }


def habit_last_n_days(habit_id: int, days: int = 7) -> list[dict]:
    """Real per-day history, oldest to newest (last element is today) — not
    derived from the streak, so a gap earlier in the week shows correctly
    even if today's log continues an otherwise-broken streak. Each day
    carries its own date so the UI can toggle a specific day, not just
    today."""
    today = core._today()
    start = today - timedelta(days=days - 1)
    with _connect() as conn:
        rows = conn.execute(
            "SELECT logged_date, amount::float8 AS amount FROM habit_logs WHERE habit_id = %s AND logged_date >= %s",
            (habit_id, start),
        ).fetchall()
    logged = {row["logged_date"]: row["amount"] for row in rows}
    return [
        {"date": day.isoformat(), "logged": day in logged, "amount": logged.get(day)}
        for day in (start + timedelta(days=i) for i in range(days))
    ]


def set_habit_log(habit_id: int, on_date: date, logged: bool) -> None:
    with _connect() as conn:
        if logged:
            conn.execute(
                "INSERT INTO habit_logs (habit_id, logged_date) VALUES (%s, %s) ON CONFLICT (habit_id, logged_date) DO NOTHING",
                (habit_id, on_date),
            )
        else:
            conn.execute(
                "DELETE FROM habit_logs WHERE habit_id = %s AND logged_date = %s",
                (habit_id, on_date),
            )


def list_habits_with_streaks() -> list[dict]:
    today = core._today()
    with _connect() as conn:
        rows = conn.execute("SELECT id, name, unit, add_up, hide_streak FROM habits ORDER BY position NULLS LAST, name").fetchall()
        totals = {
            row["id"]: habit_amounts.summary(habit_amounts_by_day(conn, row["id"]), today)
            for row in rows if row["unit"]
        }
    return [
        {
            **row,
            "streak": habit_streak(row["name"]),
            "last_7_days": habit_last_n_days(row["id"]),
            "totals": totals.get(row["id"]),
        }
        for row in rows
    ]


@router.get("/habits")
def get_habits():
    return {"habits": list_habits_with_streaks()}


@router.get("/habits/{habit_id}/history")
def get_habit_history(habit_id: int):
    history = habit_history(habit_id)
    if history is None:
        raise HTTPException(status_code=404, detail="No such habit")
    return history


@router.put("/habits/order")
def put_habit_order(request: HabitOrderRequest):
    set_habit_order(list(dict.fromkeys(request.ids)))
    return {"ok": True}


@router.post("/habits/log")
def post_habit_log(request: HabitLogRequest):
    log_habit(request.name)
    return {"streak": habit_streak(request.name)}


@router.patch("/habits/{habit_id}/log")
def patch_habit_log(habit_id: int, request: HabitDayRequest):
    set_habit_log(habit_id, date.fromisoformat(request.date), request.logged)
    return {"status": "ok"}


@router.delete("/habits/{habit_id}")
def remove_habit(habit_id: int):
    delete_habit(habit_id)
    return {"status": "ok"}
