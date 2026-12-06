"""Shared plumbing for every planner feature: the database connection, today's
date in the app's timezone, and creating the tables on startup."""

from contextlib import contextmanager
from datetime import date, datetime
from zoneinfo import ZoneInfo

import psycopg
from psycopg.rows import dict_row

from app.config import APP_TIMEZONE, PLANNER_DB_URL

_TZ = ZoneInfo(APP_TIMEZONE)


def _today() -> date:
    # Never date.today() here — see APP_TIMEZONE's comment in config.py.
    # That's naive to the system clock's timezone, which is UTC in the pod
    # regardless of the host's actual local time.
    return datetime.now(_TZ).date()


@contextmanager
def _connect():
    # PLANNER_DB_URL is read here, in this module, when a connection opens. A
    # test that wants another database patches `core.PLANNER_DB_URL`.
    conn = psycopg.connect(PLANNER_DB_URL, row_factory=dict_row)
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()


def table_setup_steps() -> list:
    """Each feature's `init_tables(conn)`, in the order they run. A table that
    points at another (a foreign key) must come after it. Imported here, not at
    the top, because the features import this module."""
    from app import planner_db
    from app.planner import notes, settings, sketches, tasks, todo, trackers

    return [
        # Everything not yet moved into its own module (docs/refactor-plan.md).
        planner_db._init_remaining_tables,
        settings.init_tables,
        notes.init_tables,
        sketches.init_tables,
        trackers.init_tables,
        tasks.init_tables,
        todo.init_tables,
    ]


def init_planner_db() -> None:
    # NEVER drop/recreate a table here to "handle" a schema change — see the
    # warning in planner_db._init_remaining_tables. Everything is
    # CREATE ... IF NOT EXISTS / ADD COLUMN IF NOT EXISTS, in one transaction.
    with _connect() as conn:
        for step in table_setup_steps():
            step(conn)
