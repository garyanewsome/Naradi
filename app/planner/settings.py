"""Small key/value store for app-level preferences (the weather location, the
menu order, the chat persona). Server-side so a change made on the phone shows
up on the desktop too, which localStorage couldn't do."""

from psycopg.types.json import Jsonb

from app.planner.core import _connect


def init_tables(conn) -> None:
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS app_settings (
            key TEXT PRIMARY KEY,
            value JSONB NOT NULL,
            updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
        )
        """
    )


def get_setting(key: str, default=None):
    with _connect() as conn:
        row = conn.execute("SELECT value FROM app_settings WHERE key = %s", (key,)).fetchone()
    return row["value"] if row else default


def set_setting(key: str, value) -> None:
    with _connect() as conn:
        conn.execute(
            """
            INSERT INTO app_settings (key, value) VALUES (%s, %s)
            ON CONFLICT (key) DO UPDATE SET value = EXCLUDED.value, updated_at = now()
            """,
            (key, Jsonb(value)),
        )
