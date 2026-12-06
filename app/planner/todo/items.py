"""Todo items: add, list, edit, move between lists, check off and delete."""

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from app.planner.core import _connect
from app.planner.todo.recurrence import _record_completion, _remove_latest_completion, due_after_completion

router = APIRouter()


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


def _exclusive_recurrence(recurrence_days: int | None, recurrence_weekdays: str | None) -> tuple[int | None, str | None]:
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
    return recurrence_days, recurrence_weekdays


def _completion_reset(
    item_id: int, recurrence_days: int | None, recurrence_weekdays: str | None
) -> tuple[bool, str] | None:
    """What checking off a recurring item turns into: (done, due_date) with
    done False and the next due date, or None if the item isn't recurring
    (counting a repeat set in the same request)."""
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
    due_date = due_after_completion(effective_days, effective_weekdays)
    return None if due_date is None else (False, due_date)


def _changed_fields(
    text: str | None,
    done: bool | None,
    due_date: str | None,
    position: float | None,
    recurrence_days: int | None,
    recurrence_weekdays: str | None,
    list_id: int | None,
) -> tuple[list[str], list]:
    """The SET clauses and their values for the fields the caller sent."""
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
    return fields, params


def _save_item(item_id: int, fields: list[str], params: list, requested_done: bool | None) -> dict:
    """Writes the changes and the matching check-off history in one transaction."""
    with _connect() as conn:
        # Locked so two simultaneous "done" requests for a one-off item can't
        # both see it as open and record it twice.
        before = None
        if requested_done is not None:
            before = conn.execute("SELECT done FROM todo_items WHERE id = %s FOR UPDATE", (item_id,)).fetchone()
        if fields:
            params = [*params, item_id]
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
    return dict(row)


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
    recurrence_days, recurrence_weekdays = _exclusive_recurrence(recurrence_days, recurrence_weekdays)

    # What the caller asked for: `done` is overwritten below for recurring
    # items, but the check-off still has to be recorded.
    requested_done = done

    if done is True:
        reset = _completion_reset(item_id, recurrence_days, recurrence_weekdays)
        if reset is not None:
            done, due_date = reset

    fields, params = _changed_fields(
        text, done, due_date, position, recurrence_days, recurrence_weekdays, list_id
    )
    # Returned so callers (the PATCH route) can sync the client to what
    # actually happened server-side — critical for a recurring item, where
    # "mark done" can silently turn into "reset to open, due_date advanced"
    # instead of the plain done=True the caller asked for.
    return _save_item(item_id, fields, params, requested_done)


def delete_todo_item(item_id: int) -> None:
    with _connect() as conn:
        conn.execute("DELETE FROM todo_items WHERE id = %s", (item_id,))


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


@router.delete("/todo-items/{item_id}")
def remove_todo_item(item_id: int):
    delete_todo_item(item_id)
    return {"status": "ok"}
