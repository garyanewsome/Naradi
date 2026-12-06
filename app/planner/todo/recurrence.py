"""Repeats: weekday and interval maths, skipping an occurrence, and the
check-off history."""

from datetime import date, timedelta

from fastapi import APIRouter, HTTPException

from app.planner import core
from app.planner.core import _connect

router = APIRouter()


def _parse_weekdays(value: str | None) -> set[int]:
    if not value:
        return set()
    return {int(d) for d in value.split(",") if d}


def _next_weekday_occurrence(today: date, weekdays: set[int]) -> date:
    # Smallest delta in 1..7 whose ISO weekday (1=Monday..7=Sunday) is one
    # of the selected days — always strictly after today, even if today
    # itself is a selected day, since today's occurrence was just done.
    for delta in range(1, 8):
        candidate = today + timedelta(days=delta)
        if candidate.isoweekday() in weekdays:
            return candidate
    return today + timedelta(days=7)  # unreachable if weekdays is non-empty


def due_after_completion(recurrence_days: int | None, recurrence_weekdays: str | None) -> str | None:
    """The next due date (ISO) once a recurring item is checked off, counted
    from today, or None if it doesn't repeat."""
    if recurrence_days:
        return (core._today() + timedelta(days=recurrence_days)).isoformat()
    if recurrence_weekdays:
        return _next_weekday_occurrence(core._today(), _parse_weekdays(recurrence_weekdays)).isoformat()
    return None


def _record_completion(conn, item_id: int) -> None:
    conn.execute(
        """
        INSERT INTO todo_completions (item_id, item_text, list_name)
        SELECT i.id, i.text, l.name
        FROM todo_items i JOIN todo_lists l ON l.id = i.list_id
        WHERE i.id = %s
        """,
        (item_id,),
    )


def _remove_latest_completion(conn, item_id: int) -> None:
    conn.execute(
        """
        DELETE FROM todo_completions
        WHERE id = (SELECT id FROM todo_completions WHERE item_id = %s ORDER BY completed_at DESC, id DESC LIMIT 1)
        """,
        (item_id,),
    )


def skip_todo_item(item_id: int) -> dict | None:
    """Skips the current occurrence of a recurring item: moves it on to its
    next occurrence without treating this one as done. Returns None if the
    item doesn't exist; raises ValueError if it isn't recurring.

    The next date is counted from whichever is later, the current due date
    or today. Skipping something already due or overdue starts a fresh
    interval from today — the same as completing it would (see
    update_todo_item), so skip and complete only differ in intent, never in
    when the item comes back. Skipping one that's still in the future (an
    early skip) keeps the schedule intact instead of pulling it forward:
    the occurrence after the one on the calendar, not "today plus N."
    """
    with _connect() as conn:
        item = conn.execute(
            "SELECT due_date, recurrence_days, recurrence_weekdays FROM todo_items WHERE id = %s", (item_id,)
        ).fetchone()
    if item is None:
        return None

    today = core._today()
    base = max(item["due_date"], today) if item["due_date"] else today
    if item["recurrence_days"]:
        next_due = base + timedelta(days=item["recurrence_days"])
    elif item["recurrence_weekdays"]:
        next_due = _next_weekday_occurrence(base, _parse_weekdays(item["recurrence_weekdays"]))
    else:
        raise ValueError("Item isn't recurring, so there's no occurrence to skip.")

    with _connect() as conn:
        row = conn.execute(
            """
            UPDATE todo_items SET due_date = %s, done = false WHERE id = %s
            RETURNING id, list_id, text, done, due_date, position, recurrence_days, recurrence_weekdays, created_at
            """,
            (next_due, item_id),
        ).fetchone()
    return dict(row)


@router.post("/todo-items/{item_id}/skip")
def post_skip_todo_item(item_id: int):
    # Not named skip_todo_item: that is the function below this calls.
    try:
        item = skip_todo_item(item_id)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    if item is None:
        raise HTTPException(status_code=404, detail="No such todo item")
    return item
