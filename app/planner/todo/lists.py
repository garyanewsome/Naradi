"""Todo lists: the named lists that items live in."""

from fastapi import APIRouter
from pydantic import BaseModel

from app.planner import core
from app.planner.core import _connect

router = APIRouter()


class TodoListRequest(BaseModel):
    name: str


class TodoListUpdateRequest(BaseModel):
    name: str | None = None
    position: float | None = None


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
