"""The planner database, split by feature (see docs/refactor-plan.md).

`core` holds the shared plumbing (connection, today's date, table setup) and
each feature module owns its own tables, logic and routes. Features outside
this package (workouts, chores, recaps, ...) keep their own `init_tables` too;
`core.table_setup_steps` lists them all in the order they run."""
