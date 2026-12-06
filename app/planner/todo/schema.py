"""Todo tables. Creation order and the additive ALTERs/backfills are exactly
as they were in todo.py; never drop or recreate a table."""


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
