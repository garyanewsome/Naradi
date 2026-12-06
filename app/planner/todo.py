"""Todo: everyday checklists (groceries, errands) in named lists, with optional
due dates and repeats, a Today/Tomorrow agenda across all lists, and a history
of check-offs. Deliberately separate from the quadrant task board (tasks.py).

Moved here whole from planner_db; Refactor 7 splits it into lists, items,
recurrence and the agenda."""

from datetime import date, timedelta

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from app.planner import core
from app.planner.core import _connect

router = APIRouter()


class TodoListRequest(BaseModel):
    name: str


class TodoListUpdateRequest(BaseModel):
    name: str | None = None
    position: float | None = None


class TodoItemRequest(BaseModel):
    text: str
    due_date: str | None = None
    recurrence_days: int | None = None
    recurrence_weekdays: str | None = None


class TodoItemUpdateRequest(BaseModel):
    text: str | None = None
    done: bool | None = None
    due_date: str | None = None
    position: float | None = None
    recurrence_days: int | None = None
    recurrence_weekdays: str | None = None
    list_id: int | None = None


def init_tables(conn) -> None:
    # Deliberately separate from `tasks` — a plain everyday checklist
    # (groceries, errands), kept simple on purpose so it never grows
    # the quadrant/notes/due-date machinery that makes sense for the
    # music-production/dev task board but would just be friction here.
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS todo_lists (
            id SERIAL PRIMARY KEY,
            name TEXT NOT NULL,
            created_at TIMESTAMPTZ NOT NULL DEFAULT now()
        )
        """
    )
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS todo_items (
            id SERIAL PRIMARY KEY,
            list_id INTEGER NOT NULL REFERENCES todo_lists(id) ON DELETE CASCADE,
            text TEXT NOT NULL,
            done BOOLEAN NOT NULL DEFAULT false,
            due_date DATE,
            created_at TIMESTAMPTZ NOT NULL DEFAULT now()
        )
        """
    )
    conn.execute("ALTER TABLE todo_items ADD COLUMN IF NOT EXISTS due_date DATE")
    # Additive, same as tasks' own position column above — backfilled
    # below rather than defaulted to 0, so existing lists/items don't
    # all collapse onto the same position (they'd still *render* in a
    # reasonable order via the id/created_at tiebreak, but the first
    # drag-reorder on any of them would be starting from a meaningless
    # value instead of their actual current order).
    conn.execute("ALTER TABLE todo_lists ADD COLUMN IF NOT EXISTS position DOUBLE PRECISION")
    conn.execute("ALTER TABLE todo_items ADD COLUMN IF NOT EXISTS position DOUBLE PRECISION")
    conn.execute(
        """
        UPDATE todo_lists SET position = sub.rn
        FROM (SELECT id, ROW_NUMBER() OVER (ORDER BY created_at) AS rn FROM todo_lists) sub
        WHERE todo_lists.id = sub.id AND todo_lists.position IS NULL
        """
    )
    conn.execute(
        """
        UPDATE todo_items SET position = sub.rn
        FROM (SELECT id, ROW_NUMBER() OVER (PARTITION BY list_id ORDER BY created_at) AS rn FROM todo_items) sub
        WHERE todo_items.id = sub.id AND todo_items.position IS NULL
        """
    )
    # NULL = one-off (the default/common case); a positive integer = an
    # item that, on completion, resets itself to open with due_date
    # pushed out that many days from today rather than staying checked
    # off — "take out trash every 3 days" without needing the full
    # streak-tracking machinery habits already own (a recurring todo
    # doesn't need a log of every past completion, just "when's it due
    # next").
    conn.execute("ALTER TABLE todo_items ADD COLUMN IF NOT EXISTS recurrence_days INTEGER")
    # The other recurrence mode: specific days of the week ("every Mon/
    # Wed/Fri") instead of a fixed N-day interval. Comma-separated ISO
    # weekday numbers (1=Monday..7=Sunday), e.g. "1,3,5" — a plain TEXT
    # column rather than a Postgres array so it round-trips through
    # Python as a single string with zero type-adapter fuss. The two
    # recurrence modes are mutually exclusive on a given item (see
    # update_todo_item); NULL here means "not using this mode."
    conn.execute("ALTER TABLE todo_items ADD COLUMN IF NOT EXISTS recurrence_weekdays TEXT")
    # One row per check-off, for history and charts. A column on
    # todo_items couldn't do this: a recurring item resets to open when
    # completed, so each completion needs its own row. Item text and list
    # name are copied, and there is no FK, so history survives renames
    # and deletes. History starts when this table first exists.
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS todo_completions (
            id SERIAL PRIMARY KEY,
            item_id INTEGER NOT NULL,
            item_text TEXT NOT NULL,
            list_name TEXT NOT NULL,
            completed_at TIMESTAMPTZ NOT NULL DEFAULT now()
        )
        """
    )


def list_todo_lists() -> list[dict]:
    # due_today_count / overdue_count drive the sidebar's "something's due
    # today" star and "something's overdue" ! markers — computed from the app's own timezone-aware today (see _today's own
    # comment for why: Postgres's CURRENT_DATE would use the pod's/DB
    # server's timezone, which isn't necessarily APP_TIMEZONE).
    today = core._today()
    with _connect() as conn:
        rows = conn.execute(
            """
            SELECT l.id, l.name, l.position,
                   count(i.id) FILTER (WHERE NOT i.done) AS open_count,
                   count(i.id) FILTER (WHERE NOT i.done AND i.due_date = %s) AS due_today_count,
                   count(i.id) FILTER (WHERE NOT i.done AND i.due_date < %s) AS overdue_count
            FROM todo_lists l
            LEFT JOIN todo_items i ON i.list_id = l.id
            GROUP BY l.id, l.name, l.position
            ORDER BY l.position
            """,
            (today, today),
        ).fetchall()
    return [dict(row) for row in rows]


def create_todo_list(name: str) -> dict:
    with _connect() as conn:
        row = conn.execute(
            """
            INSERT INTO todo_lists (name, position)
            VALUES (%s, COALESCE((SELECT MAX(position) + 1 FROM todo_lists), 0))
            RETURNING id, name, position
            """,
            (name,),
        ).fetchone()
    return {**dict(row), "open_count": 0, "due_today_count": 0, "overdue_count": 0}


def update_todo_list(list_id: int, name: str | None = None, position: float | None = None) -> None:
    fields, params = [], []
    if name is not None:
        fields.append("name = %s")
        params.append(name)
    if position is not None:
        fields.append("position = %s")
        params.append(position)
    if not fields:
        return
    params.append(list_id)
    with _connect() as conn:
        conn.execute(f"UPDATE todo_lists SET {', '.join(fields)} WHERE id = %s", params)


def delete_todo_list(list_id: int) -> None:
    # todo_items has ON DELETE CASCADE on its list_id foreign key, so its
    # rows for this list go with it — no separate cleanup needed.
    with _connect() as conn:
        conn.execute("DELETE FROM todo_lists WHERE id = %s", (list_id,))


def find_todo_list_by_name(name: str) -> dict | None:
    with _connect() as conn:
        row = conn.execute(
            "SELECT id, name FROM todo_lists WHERE name ILIKE %s ORDER BY created_at LIMIT 1",
            (f"%{name}%",),
        ).fetchone()
    return dict(row) if row else None


def get_or_create_todo_list(name: str) -> dict:
    # Chat's add_todo_item tool: naming a list that doesn't exist yet should
    # just create it (same reasoning as habits' get_or_create_habit), not
    # error — "add X to my errands list" is a perfectly normal way to start
    # a new list, not a typo to reject.
    existing = find_todo_list_by_name(name)
    if existing:
        return existing
    return create_todo_list(name)


def list_all_open_todo_items() -> list[dict]:
    with _connect() as conn:
        rows = conn.execute(
            """
            SELECT i.id, i.text, i.due_date, l.name AS list_name
            FROM todo_items i
            JOIN todo_lists l ON l.id = i.list_id
            WHERE NOT i.done
            ORDER BY l.name, i.created_at
            """
        ).fetchall()
    return [dict(row) for row in rows]


def find_open_todo_items_by_text(text: str, list_id: int | None = None) -> list[dict]:
    query = """
        SELECT i.id, i.text, i.due_date, l.name AS list_name
        FROM todo_items i JOIN todo_lists l ON l.id = i.list_id
        WHERE NOT i.done AND i.text ILIKE %s
    """
    params: list = [f"%{text}%"]
    if list_id is not None:
        query += " AND i.list_id = %s"
        params.append(list_id)
    query += " ORDER BY i.created_at DESC"
    with _connect() as conn:
        rows = conn.execute(query, params).fetchall()
    return [dict(row) for row in rows]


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


def list_todo_items(list_id: int) -> list[dict]:
    # Open items first (in position order), done items below — the common
    # shape for a simple checklist, so finishing something doesn't reshuffle
    # what you're still working through. position is scoped to the whole
    # list (open and done items share one axis), which is fine since the
    # done/open split is the primary sort key regardless.
    with _connect() as conn:
        rows = conn.execute(
            """
            SELECT id, list_id, text, done, due_date, position, recurrence_days, recurrence_weekdays, created_at
            FROM todo_items
            WHERE list_id = %s
            ORDER BY done, position
            """,
            (list_id,),
        ).fetchall()
    return [dict(row) for row in rows]


def create_todo_item(
    list_id: int,
    text: str,
    recurrence_days: int | None = None,
    recurrence_weekdays: str | None = None,
    due_date: str | None = None,
) -> dict:
    with _connect() as conn:
        row = conn.execute(
            """
            INSERT INTO todo_items (list_id, text, position, due_date, recurrence_days, recurrence_weekdays)
            VALUES (%s, %s, COALESCE((SELECT MAX(position) + 1 FROM todo_items WHERE list_id = %s), 0), %s, %s, %s)
            RETURNING id, list_id, text, done, due_date, position, recurrence_days, recurrence_weekdays, created_at
            """,
            (list_id, text, list_id, due_date or None, recurrence_days, recurrence_weekdays),
        ).fetchone()
    return dict(row)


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


def update_todo_item(
    item_id: int,
    text: str | None = None,
    done: bool | None = None,
    due_date: str | None = None,
    position: float | None = None,
    recurrence_days: int | None = None,
    recurrence_weekdays: str | None = None,
    list_id: int | None = None,
) -> dict:
    # list_id: move the item to another list, appended at the end of it
    # (unless an explicit position is also given). Raises ValueError if the
    # destination list doesn't exist.
    #
    # recurrence_days: None means "don't touch"; 0 is the sentinel for
    # "clear it" (a real interval can never be 0). recurrence_weekdays:
    # None means "don't touch"; "" is the clear sentinel (same convention
    # as due_date, since this is also a string field). The two recurrence
    # modes are mutually exclusive — setting one to a real value clears
    # the other, so an item is never simultaneously "every 3 days" and
    # "every Mon/Wed/Fri."
    if recurrence_days is not None and recurrence_days != 0:
        recurrence_weekdays = ""
    elif recurrence_weekdays is not None and recurrence_weekdays != "":
        recurrence_days = 0

    # What the caller asked for: `done` is overwritten below for recurring
    # items, but the check-off still has to be recorded.
    requested_done = done

    if done is True:
        with _connect() as conn:
            current = conn.execute(
                "SELECT recurrence_days, recurrence_weekdays FROM todo_items WHERE id = %s", (item_id,)
            ).fetchone()
        effective_days = current["recurrence_days"] if current else None
        effective_weekdays = current["recurrence_weekdays"] if current else None
        if recurrence_days is not None:
            effective_days = None if recurrence_days == 0 else recurrence_days
        if recurrence_weekdays is not None:
            effective_weekdays = recurrence_weekdays or None

        # Recurring items don't stay checked off — completing one resets it
        # to open with the next due date, so finishing early or late never
        # compounds drift; it's always "from when I actually did it," not
        # "from when it was originally scheduled."
        if effective_days:
            done = False
            due_date = (core._today() + timedelta(days=effective_days)).isoformat()
        elif effective_weekdays:
            done = False
            due_date = _next_weekday_occurrence(core._today(), _parse_weekdays(effective_weekdays)).isoformat()

    fields, params = [], []
    if text is not None:
        fields.append("text = %s")
        params.append(text)
    if done is not None:
        fields.append("done = %s")
        params.append(done)
    if due_date is not None:
        # "" (present but empty) means clear it — same convention as
        # update_task's due_date arg.
        fields.append("due_date = %s")
        params.append(due_date or None)
    if position is not None:
        fields.append("position = %s")
        params.append(position)
    if recurrence_days is not None:
        fields.append("recurrence_days = %s")
        params.append(None if recurrence_days == 0 else recurrence_days)
    if recurrence_weekdays is not None:
        fields.append("recurrence_weekdays = %s")
        params.append(recurrence_weekdays or None)
    if list_id is not None:
        with _connect() as conn:
            if conn.execute("SELECT 1 FROM todo_lists WHERE id = %s", (list_id,)).fetchone() is None:
                raise ValueError(f"No todo list with id {list_id}")
        fields.append("list_id = %s")
        params.append(list_id)
        if position is None:
            fields.append("position = COALESCE((SELECT MAX(position) + 1 FROM todo_items WHERE list_id = %s), 0)")
            params.append(list_id)

    with _connect() as conn:
        # Locked so two simultaneous "done" requests for a one-off item can't
        # both see it as open and record it twice.
        before = None
        if requested_done is not None:
            before = conn.execute("SELECT done FROM todo_items WHERE id = %s FOR UPDATE", (item_id,)).fetchone()
        if fields:
            params.append(item_id)
            row = conn.execute(
                f"""
                UPDATE todo_items SET {', '.join(fields)} WHERE id = %s
                RETURNING id, list_id, text, done, due_date, position, recurrence_days, recurrence_weekdays, created_at
                """,
                params,
            ).fetchone()
        else:
            row = conn.execute(
                """
                SELECT id, list_id, text, done, due_date, position, recurrence_days, recurrence_weekdays, created_at
                FROM todo_items WHERE id = %s
                """,
                (item_id,),
            ).fetchone()
        # Same transaction as the update, so history and item state can't
        # disagree.
        if before is not None:
            if requested_done and not before["done"]:
                _record_completion(conn, item_id)
            elif not requested_done and before["done"]:
                _remove_latest_completion(conn, item_id)
    # Returned so callers (the PATCH route) can sync the client to what
    # actually happened server-side — critical for a recurring item, where
    # "mark done" can silently turn into "reset to open, due_date advanced"
    # instead of the plain done=True the caller asked for.
    return dict(row)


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


def delete_todo_item(item_id: int) -> None:
    with _connect() as conn:
        conn.execute("DELETE FROM todo_items WHERE id = %s", (item_id,))


@router.get("/todo-lists")
def get_todo_lists():
    return {"lists": list_todo_lists()}


@router.post("/todo-lists")
def post_todo_list(request: TodoListRequest):
    return create_todo_list(request.name)


@router.patch("/todo-lists/{list_id}")
def patch_todo_list(list_id: int, request: TodoListUpdateRequest):
    update_todo_list(list_id, name=request.name, position=request.position)
    return {"status": "ok"}


@router.delete("/todo-lists/{list_id}")
def remove_todo_list(list_id: int):
    delete_todo_list(list_id)
    return {"status": "ok"}


@router.get("/todo-lists/{list_id}/items")
def get_todo_items(list_id: int):
    return {"items": list_todo_items(list_id)}


@router.post("/todo-lists/{list_id}/items")
def post_todo_item(list_id: int, request: TodoItemRequest):
    return create_todo_item(
        list_id,
        request.text,
        due_date=request.due_date,
        recurrence_days=request.recurrence_days,
        recurrence_weekdays=request.recurrence_weekdays,
    )


@router.patch("/todo-items/{item_id}")
def patch_todo_item(item_id: int, request: TodoItemUpdateRequest):
    # Returns the actual resulting item, not just {"status": "ok"} — a
    # recurring item's "mark done" can turn into "reset to open, due_date
    # advanced" server-side, and the client needs the real outcome to
    # reflect that instead of assuming done=True stuck.
    try:
        return update_todo_item(
            item_id,
            text=request.text,
            done=request.done,
            due_date=request.due_date,
            position=request.position,
            recurrence_days=request.recurrence_days,
            recurrence_weekdays=request.recurrence_weekdays,
            list_id=request.list_id,
        )
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc))


@router.get("/todo-items/agenda")
def get_todo_agenda():
    return list_agenda_items()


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


@router.delete("/todo-items/{item_id}")
def remove_todo_item(item_id: int):
    delete_todo_item(item_id)
    return {"status": "ok"}
