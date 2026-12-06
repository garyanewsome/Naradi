"""Scratch notes (the Notes page and the add_scratch_note chat tool): quick
capture, with the first line serving as the title. Routes live in
notes_routes.py, which also needs the vault export."""

from app.planner.core import _connect


def init_tables(conn) -> None:
    # Simplenote-style scratchpad — no title field, the first line of
    # `content` serves as the title in the list. A quick-capture spot
    # for ideas on the go, meant to get copied into Obsidian later, not
    # to replace it.
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS notes (
            id SERIAL PRIMARY KEY,
            content TEXT NOT NULL DEFAULT '',
            created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
            updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
        )
        """
    )
    # Which scratch notes have been copied into the Obsidian vault, and
    # where. Keeps a double click or a repeated chat request from filing
    # the same note twice, and lets the Notes page show it. Cascades, so
    # deleting a scratch note never leaves a stale row.
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS note_vault_exports (
            note_id INTEGER PRIMARY KEY REFERENCES notes(id) ON DELETE CASCADE,
            vault_path TEXT NOT NULL,
            exported_at TIMESTAMPTZ NOT NULL DEFAULT now()
        )
        """
    )
    conn.execute(
        """
        UPDATE note_vault_exports SET vault_path = '01 Naradi/' || substr(vault_path, length('01 Hermes/') + 1)
        WHERE vault_path LIKE '01 Hermes/%'
        """
    )
    # Hand-arranged order for the notes list (lowest first). Additive and
    # backfilled from the old "most recently edited first" order, so the
    # list looks exactly the same the moment this ships. Editing a note no
    # longer moves it — only dragging does, and new notes go to the top.
    conn.execute("ALTER TABLE notes ADD COLUMN IF NOT EXISTS position DOUBLE PRECISION")
    conn.execute(
        """
        UPDATE notes SET position = sub.rn
        FROM (SELECT id, ROW_NUMBER() OVER (ORDER BY updated_at DESC, id DESC) AS rn FROM notes) sub
        WHERE notes.id = sub.id AND notes.position IS NULL
        """
    )


def list_notes() -> list[dict]:
    with _connect() as conn:
        rows = conn.execute(
            """
            SELECT n.id, n.content, n.created_at, n.updated_at, e.vault_path
            FROM notes n LEFT JOIN note_vault_exports e ON e.note_id = n.id
            ORDER BY n.position, n.id DESC
            """
        ).fetchall()
    return [dict(row) for row in rows]


# New notes go to the top of the hand-arranged order.
_TOP_POSITION = "COALESCE((SELECT MIN(position) FROM notes) - 1, 0)"


def create_note() -> dict:
    with _connect() as conn:
        row = conn.execute(
            f"INSERT INTO notes (position) VALUES ({_TOP_POSITION}) "
            "RETURNING id, content, created_at, updated_at"
        ).fetchone()
    return dict(row)


def reorder_notes(ids: list[int]) -> None:
    # `ids` is the full list in its new top-to-bottom order. Notes created on
    # another device since this client last loaded aren't in it; they keep
    # their own (top-of-list) position rather than being pushed anywhere.
    with _connect() as conn:
        conn.execute(
            """
            UPDATE notes SET position = v.pos
            FROM unnest(%s::int[]) WITH ORDINALITY AS v(id, pos)
            WHERE notes.id = v.id
            """,
            (ids,),
        )


def create_note_with_content(content: str) -> dict:
    # Separate from create_note() (always blank, for the "+ New note" UI
    # flow that then autosaves as you type) — the add_scratch_note chat
    # tool has the content up front, so it should land in one insert, not
    # a blank note immediately followed by an update.
    with _connect() as conn:
        row = conn.execute(
            f"INSERT INTO notes (content, position) VALUES (%s, {_TOP_POSITION}) "
            "RETURNING id, content, created_at, updated_at",
            (content,),
        ).fetchone()
    return dict(row)


def search_notes_content(query: str, limit: int = 5) -> list[dict]:
    with _connect() as conn:
        rows = conn.execute(
            "SELECT id, content, updated_at FROM notes WHERE content ILIKE %s ORDER BY updated_at DESC LIMIT %s",
            (f"%{query}%", limit),
        ).fetchall()
    return [dict(row) for row in rows]


def list_recent_notes(limit: int = 10) -> list[dict]:
    with _connect() as conn:
        rows = conn.execute(
            "SELECT id, content, updated_at FROM notes ORDER BY updated_at DESC LIMIT %s",
            (limit,),
        ).fetchall()
    return [dict(row) for row in rows]


def update_note(note_id: int, content: str) -> None:
    with _connect() as conn:
        conn.execute(
            "UPDATE notes SET content = %s, updated_at = now() WHERE id = %s",
            (content, note_id),
        )


def get_note(note_id: int) -> dict | None:
    with _connect() as conn:
        row = conn.execute(
            """
            SELECT n.id, n.content, e.vault_path
            FROM notes n LEFT JOIN note_vault_exports e ON e.note_id = n.id
            WHERE n.id = %s
            """,
            (note_id,),
        ).fetchone()
    return dict(row) if row else None


def record_note_export(note_id: int, vault_path: str) -> None:
    with _connect() as conn:
        conn.execute(
            """
            INSERT INTO note_vault_exports (note_id, vault_path) VALUES (%s, %s)
            ON CONFLICT (note_id) DO UPDATE SET vault_path = EXCLUDED.vault_path, exported_at = now()
            """,
            (note_id, vault_path),
        )


def delete_note(note_id: int) -> None:
    with _connect() as conn:
        conn.execute("DELETE FROM notes WHERE id = %s", (note_id,))
