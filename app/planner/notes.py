"""Scratch notes (the Notes page's sticky notes and the add_scratch_note chat
tool): quick capture, with the first line serving as the title, and optional
color-coded tags. Routes live in
notes_routes.py, which also needs the vault export."""

import re
import unicodedata

from app.planner.core import _connect

# Names of the colors a tag can have; the page decides what each one looks like.
TAG_COLORS = ("red", "orange", "yellow", "green", "teal", "blue", "purple", "pink")


def _in_tag(ch: str) -> bool:
    # Letters, numbers, and emoji with the invisible parts that build them
    # (variation selector, joiner, skin tone).
    return (
        ch.isalnum()
        or ch in "_/-\u200d"
        or unicodedata.category(ch) in ("So", "Mn", "Mc", "Me")
        or "\U0001F3FB" <= ch <= "\U0001F3FF"
    )


def clean_tags(tags: list[str]) -> list[str]:
    """Lowercase, no '#', spaces turned to '-' (so each is also a valid Obsidian
    tag), no blanks or repeats, order kept: the first tag colors the card."""
    cleaned = []
    for tag in tags:
        kept = "".join(ch if _in_tag(ch) else " " for ch in tag.lower())
        name = re.sub(r" +", "-", kept.strip()).strip("-/")[:30]
        if name and name not in cleaned:
            cleaned.append(name)
    return cleaned


def _remember_colors(conn, tags: list[str]) -> None:
    # A tag gets its color the first time it's used: the one fewest tags have.
    for name in tags:
        counts = {color: 0 for color in TAG_COLORS}
        for row in conn.execute("SELECT color, count(*) AS n FROM note_tags GROUP BY color").fetchall():
            if row["color"] in counts:
                counts[row["color"]] = row["n"]
        conn.execute(
            "INSERT INTO note_tags (name, color) VALUES (%s, %s) ON CONFLICT (name) DO NOTHING",
            (name, min(TAG_COLORS, key=counts.__getitem__)),
        )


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
    # Sticky-note tags. A tag's color lives apart from the notes, so it's the
    # same everywhere and survives the tag's last note being deleted.
    conn.execute("ALTER TABLE notes ADD COLUMN IF NOT EXISTS tags TEXT[] NOT NULL DEFAULT '{}'")
    conn.execute("CREATE TABLE IF NOT EXISTS note_tags (name TEXT PRIMARY KEY, color TEXT NOT NULL)")


def list_notes() -> list[dict]:
    with _connect() as conn:
        rows = conn.execute(
            """
            SELECT n.id, n.content, n.tags, n.created_at, n.updated_at, e.vault_path
            FROM notes n LEFT JOIN note_vault_exports e ON e.note_id = n.id
            ORDER BY n.position, n.id DESC
            """
        ).fetchall()
    return [dict(row) for row in rows]


# New notes go to the top of the hand-arranged order.
_TOP_POSITION = "COALESCE((SELECT MIN(position) FROM notes) - 1, 0)"


def list_tags() -> list[dict]:
    """The tags that are on at least one note, with their colors."""
    with _connect() as conn:
        rows = conn.execute(
            "SELECT name, color FROM note_tags t "
            "WHERE EXISTS (SELECT 1 FROM notes n WHERE t.name = ANY(n.tags)) ORDER BY name"
        ).fetchall()
    return [dict(row) for row in rows]


def set_tag_color(name: str, color: str) -> None:
    # An upsert: a color can be picked for a tag whose note isn't saved yet.
    with _connect() as conn:
        for tag in clean_tags([name]):
            conn.execute(
                "INSERT INTO note_tags (name, color) VALUES (%s, %s) "
                "ON CONFLICT (name) DO UPDATE SET color = EXCLUDED.color",
                (tag, color),
            )


def create_note(content: str = "", tags: list[str] | None = None) -> dict:
    tags = clean_tags(tags or [])
    with _connect() as conn:
        _remember_colors(conn, tags)
        row = conn.execute(
            f"INSERT INTO notes (content, tags, position) VALUES (%s, %s, {_TOP_POSITION}) "
            "RETURNING id, content, tags, created_at, updated_at",
            (content, tags),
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


def update_note(note_id: int, content: str | None = None, tags: list[str] | None = None) -> None:
    # Only what's given changes. Retagging isn't an edit, so it leaves
    # updated_at (the "edited 5m ago" line) alone.
    with _connect() as conn:
        if content is not None:
            conn.execute(
                "UPDATE notes SET content = %s, updated_at = now() WHERE id = %s",
                (content, note_id),
            )
        if tags is not None:
            tags = clean_tags(tags)
            _remember_colors(conn, tags)
            conn.execute("UPDATE notes SET tags = %s WHERE id = %s", (tags, note_id))


def get_note(note_id: int) -> dict | None:
    with _connect() as conn:
        row = conn.execute(
            """
            SELECT n.id, n.content, n.tags, e.vault_path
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
