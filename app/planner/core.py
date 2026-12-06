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
    from app import activities, chores, daily_import, daily_log, entertainment, recap, vault_tasks, workout_import, workouts
    from app.planner import notes, settings, sketches, tasks, todo, trackers

    return [
        # The order the tables were always created in; foreign keys depend on it
        # (lift_sets and activities point at workouts and workout_pastes,
        # chore_logs at chores).
        daily_log.init_tables,
        daily_import.init_tables,
        workout_import.init_tables,
        vault_tasks.init_tables,
        workouts.init_tables,
        activities.init_tables,
        chores.init_tables,
        recap.init_tables,
        entertainment.init_tables,
        settings.init_tables,
        notes.init_tables,
        sketches.init_tables,
        trackers.init_tables,
        tasks.init_tables,
        todo.init_tables,
    ]


def init_planner_db() -> None:
    # NEVER drop/recreate a table here to "handle" a schema change, no
    # matter how early-stage this looks. An earlier version of this
    # function did exactly that (drop tasks if it predated the quadrant
    # column, again if it predated position) on the reasoning that no
    # real data existed yet to lose — true the first time, false by the
    # second: it silently deleted a real, in-use set of tasks on a
    # routine deploy, with no backup to recover from. Any future schema
    # change adds columns additively (ALTER TABLE ... ADD COLUMN IF NOT
    # EXISTS, with a backfill UPDATE if existing rows need real values,
    # never a default that discards information) and touches existing
    # rows only to migrate their data forward, never to wipe them.
    # Everything is CREATE ... IF NOT EXISTS / ADD COLUMN IF NOT EXISTS, in
    # one transaction.
    with _connect() as conn:
        for step in table_setup_steps():
            step(conn)
