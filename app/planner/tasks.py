"""Tasks: the four-quadrant board (do, schedule, next, backlog). Each task's
position is per quadrant, so moving one never renumbers another quadrant."""

from typing import Literal

from fastapi import APIRouter
from pydantic import BaseModel

from app.planner.core import _connect

router = APIRouter()

Quadrant = Literal["do", "schedule", "next", "backlog"]


class TaskRequest(BaseModel):
    title: str
    quadrant: Quadrant
    due_date: str | None = None
    notes: str | None = None


class TaskUpdateRequest(BaseModel):
    quadrant: Quadrant | None = None
    title: str | None = None
    notes: str | None = None
    position: float | None = None
    # Distinguishing "omitted" (None, don't touch) from "clear it" needs a
    # value that isn't None but also isn't a real date — "" means clear,
    # matching how title/notes already treat an empty-but-present string as
    # a real value, not "field not sent". See update_task's due_date arg.
    due_date: str | None = None


def init_tables(conn) -> None:
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS tasks (
            id SERIAL PRIMARY KEY,
            title TEXT NOT NULL,
            notes TEXT,
            quadrant TEXT NOT NULL CHECK (quadrant IN ('do', 'schedule', 'next', 'backlog')),
            status TEXT NOT NULL DEFAULT 'open' CHECK (status IN ('open', 'done')),
            due_date DATE,
            position DOUBLE PRECISION NOT NULL DEFAULT 0,
            created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
            completed_at TIMESTAMPTZ
        )
        """
    )


def create_task(
    title: str,
    quadrant: str,
    due_date: str | None = None,
    notes: str | None = None,
) -> dict:
    with _connect() as conn:
        # Append to the end of this quadrant's own order — the position
        # space is per-quadrant, not global, so moving a task to a
        # different quadrant never has to renumber anything there.
        row = conn.execute(
            """
            INSERT INTO tasks (title, notes, quadrant, due_date, position)
            VALUES (%s, %s, %s, %s, COALESCE((SELECT MAX(position) + 1 FROM tasks WHERE quadrant = %s), 0))
            RETURNING id, title, notes, quadrant, status, due_date, position
            """,
            (title, notes, quadrant, due_date, quadrant),
        ).fetchone()
    return dict(row)


def list_tasks(status: str | None = "open") -> list[dict]:
    query = "SELECT id, title, notes, quadrant, status, due_date, position, completed_at FROM tasks"
    params: tuple = ()
    if status:
        query += " WHERE status = %s"
        params = (status,)
    # Board order (quadrant/position) doesn't mean anything once a task is
    # done — most-recently-finished-first is what you actually want when
    # looking back at what got done.
    query += " ORDER BY completed_at DESC" if status == "done" else " ORDER BY quadrant, position"
    with _connect() as conn:
        rows = conn.execute(query, params).fetchall()
    return [dict(row) for row in rows]


def reopen_task(task_id: int) -> None:
    with _connect() as conn:
        conn.execute("UPDATE tasks SET status = 'open', completed_at = NULL WHERE id = %s", (task_id,))


def find_open_tasks_by_title(title_query: str) -> list[dict]:
    with _connect() as conn:
        rows = conn.execute(
            """
            SELECT id, title, notes, quadrant, status, due_date, position
            FROM tasks
            WHERE status = 'open' AND title ILIKE %s
            ORDER BY created_at DESC
            """,
            (f"%{title_query}%",),
        ).fetchall()
    return [dict(row) for row in rows]


def update_task(
    task_id: int,
    quadrant: str | None = None,
    title: str | None = None,
    notes: str | None = None,
    position: float | None = None,
    due_date: str | None = None,
) -> None:
    fields, params = [], []
    if quadrant is not None:
        fields.append("quadrant = %s")
        params.append(quadrant)
    if title is not None:
        fields.append("title = %s")
        params.append(title)
    if notes is not None:
        fields.append("notes = %s")
        params.append(notes)
    if position is not None:
        fields.append("position = %s")
        params.append(position)
    if due_date is not None:
        # "" (present but empty) means clear it — a real NULL, not the
        # literal string "" — vs None meaning the field was never sent.
        fields.append("due_date = %s")
        params.append(due_date or None)
    if not fields:
        return
    params.append(task_id)
    with _connect() as conn:
        conn.execute(f"UPDATE tasks SET {', '.join(fields)} WHERE id = %s", params)


def complete_task(task_id: int) -> None:
    with _connect() as conn:
        conn.execute(
            "UPDATE tasks SET status = 'done', completed_at = now() WHERE id = %s",
            (task_id,),
        )


def delete_task(task_id: int) -> None:
    with _connect() as conn:
        conn.execute("DELETE FROM tasks WHERE id = %s", (task_id,))


@router.get("/tasks")
def get_tasks(status: str | None = "open"):
    return {"tasks": list_tasks(status=status)}


@router.post("/tasks")
def post_task(request: TaskRequest):
    return create_task(
        request.title,
        quadrant=request.quadrant,
        due_date=request.due_date,
        notes=request.notes,
    )


@router.patch("/tasks/{task_id}")
def patch_task(task_id: int, request: TaskUpdateRequest):
    update_task(
        task_id,
        quadrant=request.quadrant,
        title=request.title,
        notes=request.notes,
        position=request.position,
        due_date=request.due_date,
    )
    return {"status": "ok"}


@router.patch("/tasks/{task_id}/complete")
def patch_task_complete(task_id: int):
    complete_task(task_id)
    return {"status": "ok"}


@router.patch("/tasks/{task_id}/reopen")
def patch_task_reopen(task_id: int):
    reopen_task(task_id)
    return {"status": "ok"}


@router.delete("/tasks/{task_id}")
def remove_task(task_id: int):
    delete_task(task_id)
    return {"status": "ok"}
