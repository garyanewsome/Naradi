"""The planner database, split by feature (see docs/refactor-plan.md).

`core` holds the shared plumbing (connection, today's date, table setup) and
each feature module owns its own tables, logic and routes. `app/planner_db.py`
re-exports what has moved, so callers don't change while the split happens."""
