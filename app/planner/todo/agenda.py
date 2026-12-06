"""The Today/Tomorrow agenda across all lists."""

from datetime import timedelta

from fastapi import APIRouter, Query

from app.planner import core
from app.planner.core import _connect

router = APIRouter()


def list_agenda_items() -> dict:
    """Open items across ALL lists that need attention soon, for the Today
    and Tomorrow views: overdue, due today, and due tomorrow. Bucketed here
    (not in the browser) against the app's own timezone-aware today, so it
    agrees with the due_today_count/overdue_count on the list sidebar — the
    pod's/DB's clock and the user's device clock can disagree about which
    day it is for hours each evening. Each item carries list_name so a
    combined view can say where it came from."""
    today = core._today()
    tomorrow = today + timedelta(days=1)
    with _connect() as conn:
        rows = conn.execute(
            """
            SELECT i.id, i.list_id, l.name AS list_name, i.text, i.done, i.due_date, i.position,
                   i.recurrence_days, i.recurrence_weekdays, i.created_at
            FROM todo_items i
            JOIN todo_lists l ON l.id = i.list_id
            WHERE NOT i.done AND i.due_date IS NOT NULL AND i.due_date <= %s
            ORDER BY i.due_date, l.position, i.position
            """,
            (tomorrow,),
        ).fetchall()
    overdue, due_today, due_tomorrow = [], [], []
    for row in rows:
        item = dict(row)
        if item["due_date"] < today:
            overdue.append(item)
        elif item["due_date"] == today:
            due_today.append(item)
        else:
            due_tomorrow.append(item)
    return {"today": today.isoformat(), "overdue": overdue, "due_today": due_today, "tomorrow": due_tomorrow}


@router.get("/todo-items/agenda")
def get_todo_agenda():
    return list_agenda_items()


MAX_SEARCH_RESULTS = 50


def search_items(query: str) -> list[dict]:
    """Items on any list whose text has every word typed, in any order, ignoring
    case. Open items first, then by list order; each carries its list's name."""
    words = [w for w in query.split() if w]
    if not words:
        return []
    # % and _ in what was typed are text, not wildcards.
    patterns = ["%" + w.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") + "%" for w in words]
    with _connect() as conn:
        rows = conn.execute(
            """
            SELECT i.id, i.list_id, l.name AS list_name, i.text, i.done, i.due_date
            FROM todo_items i
            JOIN todo_lists l ON l.id = i.list_id
            WHERE i.text ILIKE ALL(%s)
            ORDER BY i.done, l.position, i.position
            LIMIT %s
            """,
            (patterns, MAX_SEARCH_RESULTS),
        ).fetchall()
    return [dict(r) for r in rows]


@router.get("/todo-items/search")
def get_todo_search(q: str = Query("", max_length=200)):
    return search_items(q)
