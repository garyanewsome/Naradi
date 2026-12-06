"""Tasks (tracked by which quadrant they're filed under) and habit tracking — a separate Postgres
database from the SQLite conversation history in db.py. Kept out of
Hindsight deliberately: Hindsight is semantic recall over durable facts,
not a place for structured, constantly-mutating state like task status
or habit streaks."""

from datetime import date, timedelta

# Moved into app/planner/ (docs/refactor-plan.md). Re-exported so every
# `planner_db.xxx` caller keeps working until the facade is removed.
from app.planner import core
from app.planner.core import PLANNER_DB_URL, _connect, init_planner_db  # noqa: F401
from app.planner.notes import (  # noqa: F401
    create_note,
    create_note_with_content,
    delete_note,
    get_note,
    list_notes,
    list_recent_notes,
    record_note_export,
    reorder_notes,
    search_notes_content,
    update_note,
)
from app.planner.settings import get_setting, set_setting  # noqa: F401
from app.planner.trackers.habits import (  # noqa: F401
    delete_habit,
    get_or_create_habit,
    habit_amounts_by_day,
    habit_history,
    habit_last_n_days,
    habit_streak,
    list_habits_with_streaks,
    log_habit,
    set_habit_log,
    set_habit_order,
)
from app.planner.sketches import create_sketch, delete_sketch, list_sketches, update_sketch  # noqa: F401
from app.planner.todo import (  # noqa: F401
    create_todo_item,
    create_todo_list,
    delete_todo_item,
    delete_todo_list,
    find_open_todo_items_by_text,
    find_todo_list_by_name,
    get_or_create_todo_list,
    list_agenda_items,
    list_all_open_todo_items,
    list_todo_items,
    list_todo_lists,
    skip_todo_item,
    update_todo_item,
    update_todo_list,
)
from app.planner.tasks import (  # noqa: F401
    complete_task,
    create_task,
    delete_task,
    find_open_tasks_by_title,
    list_tasks,
    reopen_task,
    update_task,
)


def _today() -> date:
    # Asks core each time, so a test that fixes today's date patches
    # `core._today` once and every feature module sees it.
    return core._today()


def _init_remaining_tables(conn) -> None:
    """Creates the tables of every feature not yet moved into app/planner/."""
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
    # Daily body and food numbers (app/daily_log.py). Weight is in pounds.
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS daily_log (
            log_date DATE PRIMARY KEY,
            weight NUMERIC(6, 2),
            burned_total INTEGER,
            burned_active INTEGER,
            calories_in INTEGER,
            protein_g NUMERIC(6, 1),
            carbs_g NUMERIC(6, 1),
            fat_g NUMERIC(6, 1),
            updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
        )
        """
    )
    # What the daily note also records (app/daily_import.py).
    conn.execute(
        """
        ALTER TABLE daily_log
            ADD COLUMN IF NOT EXISTS weight_pf NUMERIC(6, 2),
            ADD COLUMN IF NOT EXISTS calories_partial BOOLEAN NOT NULL DEFAULT false,
            ADD COLUMN IF NOT EXISTS weight_note TEXT,
            ADD COLUMN IF NOT EXISTS weight_pf_note TEXT,
            ADD COLUMN IF NOT EXISTS calories_as_of TEXT,
            ADD COLUMN IF NOT EXISTS body_note TEXT,
            ADD COLUMN IF NOT EXISTS gym_session TEXT,
            ADD COLUMN IF NOT EXISTS gym_note TEXT
        """
    )
    # What the daily notes last said, so an automatic import can tell a
    # change in a note from a correction made in Naradi.
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS daily_note_seen (
            log_date DATE NOT NULL,
            field TEXT NOT NULL,
            value JSONB,
            PRIMARY KEY (log_date, field)
        )
        """
    )
    # Spreadsheet import warnings the user has dismissed, by their text.
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS sheet_warning_dismissals (
            warning TEXT PRIMARY KEY,
            dismissed_at TIMESTAMPTZ NOT NULL DEFAULT now()
        )
        """
    )
    # Every Obsidian task the nightly import (app/vault_tasks.py) has
    # ever brought in, keyed by a hash of its normalized text. Kept
    # separately from todo_items on purpose: a task you complete OR
    # delete in Naradi must never get re-imported the next night just
    # because it's still an open checkbox in the vault, so "already
    # imported" can't be inferred from whether the item still exists.
    # todo_item_id is informational only — no FK, so deleting the item
    # (or its whole list) doesn't take the tombstone with it.
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS vault_task_imports (
            task_key TEXT PRIMARY KEY,
            todo_item_id INTEGER,
            imported_at TIMESTAMPTZ NOT NULL DEFAULT now()
        )
        """
    )
    # Workout log (app/workouts.py, app/workout_import.py). Pastes are
    # kept verbatim so entries can be re-read if the parser improves;
    # lift_sets and walks are the current parsed state of each day. A
    # lift set comes from either a paste or a spreadsheet workout.
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS workout_programs (
            id SERIAL PRIMARY KEY,
            name TEXT NOT NULL UNIQUE,
            created_at TIMESTAMPTZ NOT NULL DEFAULT now()
        )
        """
    )
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS workouts (
            id SERIAL PRIMARY KEY,
            program_id INTEGER NOT NULL REFERENCES workout_programs(id),
            session_name TEXT NOT NULL,
            workout_date DATE NOT NULL,
            source_file TEXT,
            imported_at TIMESTAMPTZ NOT NULL DEFAULT now(),
            UNIQUE (workout_date, session_name)
        )
        """
    )
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS exercise_aliases (
            alias_key TEXT PRIMARY KEY,
            canonical TEXT NOT NULL
        )
        """
    )
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS workout_pastes (
            id SERIAL PRIMARY KEY,
            raw_text TEXT NOT NULL,
            saved_at TIMESTAMPTZ NOT NULL DEFAULT now()
        )
        """
    )
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS lift_sets (
            id SERIAL PRIMARY KEY,
            paste_id INTEGER REFERENCES workout_pastes(id),
            workout_id INTEGER REFERENCES workouts(id),
            workout_date DATE NOT NULL,
            position INTEGER NOT NULL,
            exercise TEXT NOT NULL,
            bodyweight BOOLEAN NOT NULL DEFAULT false,
            weight NUMERIC(8, 2),
            weight_unit TEXT CHECK (weight_unit IN ('lb', 'kg')),
            reps INTEGER NOT NULL,
            -- Spreadsheet detail. weight above is always the full load;
            -- per_side and base_weight are set for plate machines.
            exercise_order INTEGER,
            set_type TEXT,
            target TEXT,
            planned_sets INTEGER,
            superset BOOLEAN NOT NULL DEFAULT false,
            per_side NUMERIC(8, 2),
            base_weight NUMERIC(8, 2),
            base_kind TEXT,
            reps_raw TEXT,
            myo BOOLEAN NOT NULL DEFAULT false,
            note TEXT
        )
        """
    )
    # The Myo column's text, and its split of reps (the total) into full,
    # rest-pause and partial reps. NULL where no split was recorded.
    conn.execute(
        """
        ALTER TABLE lift_sets
            ADD COLUMN IF NOT EXISTS myo_raw TEXT,
            ADD COLUMN IF NOT EXISTS full_reps INTEGER,
            ADD COLUMN IF NOT EXISTS rest_pause_reps INTEGER,
            ADD COLUMN IF NOT EXISTS partial_reps INTEGER
        """
    )
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS walks (
            id SERIAL PRIMARY KEY,
            paste_id INTEGER NOT NULL REFERENCES workout_pastes(id),
            workout_date DATE NOT NULL,
            position INTEGER NOT NULL,
            activity TEXT NOT NULL,
            distance NUMERIC(8, 2),
            distance_unit TEXT CHECK (distance_unit IN ('mi', 'km')),
            duration_seconds INTEGER
        )
        """
    )
    # Everything that isn't lifting: walks, rides, holds (app/activities.py
    # and walk lines in a paste). Replaces the walks table above, which is
    # no longer written; its rows are copied across once, when this table
    # is first created, so a deleted entry never comes back.
    first_time = conn.execute("SELECT to_regclass('activities') AS found").fetchone()["found"] is None
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS activities (
            id SERIAL PRIMARY KEY,
            paste_id INTEGER REFERENCES workout_pastes(id),
            activity_date DATE NOT NULL,
            activity TEXT NOT NULL,
            distance NUMERIC(8, 2),
            distance_unit TEXT CHECK (distance_unit IN ('mi', 'km')),
            duration_seconds INTEGER,
            created_at TIMESTAMPTZ NOT NULL DEFAULT now()
        )
        """
    )
    if first_time:
        conn.execute(
            """
            INSERT INTO activities (paste_id, activity_date, activity, distance, distance_unit, duration_seconds)
            SELECT paste_id, workout_date, activity, distance, distance_unit, duration_seconds
            FROM walks ORDER BY workout_date, position
            """
        )
    # Where an activity came from, so a re-import only replaces its own.
    conn.execute("ALTER TABLE activities ADD COLUMN IF NOT EXISTS source TEXT")
    # Chores (app/chores.py): never finished, so they only have a log of
    # the days they were done.
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS chores (
            id SERIAL PRIMARY KEY,
            name TEXT NOT NULL,
            every_days INTEGER,
            created_at TIMESTAMPTZ NOT NULL DEFAULT now()
        )
        """
    )
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS chore_logs (
            chore_id INTEGER NOT NULL REFERENCES chores(id) ON DELETE CASCADE,
            done_date DATE NOT NULL,
            created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
            PRIMARY KEY (chore_id, done_date)
        )
        """
    )
    # Weekly recaps (app/recap.py). vault_markdown is what the vault note
    # holds, to tell when the recap has been updated since.
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS recaps (
            week_start DATE PRIMARY KEY,
            facts JSONB NOT NULL,
            summary TEXT,
            markdown TEXT NOT NULL,
            generated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
            vault_path TEXT,
            vault_markdown TEXT,
            vault_error TEXT
        )
        """
    )
    # Saved vault paths follow the notes: recaps moved under "01 Hermes"
    # (2026-11-26), and that folder became "01 Naradi" with the rename.
    conn.execute(
        """
        UPDATE recaps SET vault_path = replace(vault_path, '40 Personal/Weekly Recaps/', '01 Naradi/Weekly Recaps/')
        WHERE vault_path LIKE '40 Personal/Weekly Recaps/%'
        """
    )
    conn.execute(
        """
        UPDATE recaps SET vault_path = '01 Naradi/' || substr(vault_path, length('01 Hermes/') + 1)
        WHERE vault_path LIKE '01 Hermes/%'
        """
    )
    # TV and movies (app/entertainment.py).
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS entertainment (
            id SERIAL PRIMARY KEY,
            title TEXT NOT NULL,
            kind TEXT NOT NULL CHECK (kind IN ('tv', 'movie')),
            group_name TEXT,
            status TEXT NOT NULL CHECK (status IN ('want', 'watching', 'waiting', 'paused', 'done')),
            season INTEGER,
            episode INTEGER,
            return_date DATE,
            where_to_watch TEXT,
            note TEXT,
            created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
            updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
        )
        """
    )
    # "Recommended": things others suggested, kept apart from what was
    # logged by choice. Widens the status check; no rows are touched.
    conn.execute("ALTER TABLE entertainment ADD COLUMN IF NOT EXISTS recommended_by TEXT")
    allowed = conn.execute(
        """
        SELECT pg_get_constraintdef(oid) AS rule FROM pg_constraint
        WHERE conrelid = 'entertainment'::regclass AND conname = 'entertainment_status_check'
        """
    ).fetchone()
    if allowed is None or "recommended" not in allowed["rule"]:
        # One statement, so there is no moment without a check.
        conn.execute(
            """
            ALTER TABLE entertainment
                DROP CONSTRAINT IF EXISTS entertainment_status_check,
                ADD CONSTRAINT entertainment_status_check
                    CHECK (status IN ('recommended', 'want', 'watching', 'waiting', 'paused', 'done'))
            """
        )


def get_imported_vault_task_keys() -> set[str]:
    with _connect() as conn:
        rows = conn.execute("SELECT task_key FROM vault_task_imports").fetchall()
    return {row["task_key"] for row in rows}


def record_vault_task_import(task_key: str, todo_item_id: int | None) -> None:
    with _connect() as conn:
        conn.execute(
            "INSERT INTO vault_task_imports (task_key, todo_item_id) VALUES (%s, %s) ON CONFLICT DO NOTHING",
            (task_key, todo_item_id),
        )
