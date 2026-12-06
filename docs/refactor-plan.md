# Naradi refactor plan: modular monolith

Goal: make Naradi easy to reason about without changing what it does. No new
services, no new deploy targets. One FastAPI app, one Postgres, one React
build, organized by feature instead of by layer.

## Why

- `app/planner_db.py` (1,384 lines) holds tasks, habits, todo, settings, notes
  and sketches. `app/tools.py` (1,924 lines) holds every chat tool plus the
  tool catalog. `app/main.py` has 54 routes. `TodoView.jsx` is 1,631 lines.
- One feature spreads over shared files. Adding tallies meant editing
  `planner_db.py`, `main.py` and `api.js`.
- Hidden coupling: `app.main` can't import without `openpyxl` (pulled in by
  workout import through the chat module), and `chat.py` imports the habit,
  workout and daily chat modules directly.
- Most DB tests skip unless `PLANNER_TEST_DB_URL` is set, so DB-touching
  refactors currently can't be verified.

## Target shape

The pattern already proven by `tallies.py` and `habit_amounts.py`: a domain
owns its tables, logic, routes and tests behind one small router.

```
app/
  planner/
    core.py        # _connect, _today, init_planner_db (runs each domain's init_tables in a fixed order)
    settings.py    # get_setting / set_setting
    sketches.py    # tables, logic, router
    notes.py
    tasks.py
    trackers/      # habits.py, amounts.py, tallies.py, one router in __init__.py
    todo/          # schema, lists, items, recurrence, agenda (split in card 7)
  tools/           # chat tools, one file per group, each registers its own tools + keywords
  main.py          # app creation, middleware, include_router calls only
frontend/src/
  api/             # one file per domain, index.js re-exports everything
  views/ + components/   # big views broken into components
```

`planner_db.py` stayed as a thin facade that re-exported the moved functions
while the cards ran; card 10 deleted it.

## Rules for every card

1. No behavior change. Same URLs, same JSON, same table and column names.
2. The route snapshot test and the whole test suite pass before and after.
3. `cd frontend && npm run build` passes.
4. Move code, don't rewrite it. Fix a bug only if it blocks the move, and say so.
5. Each domain's `init_tables(conn)` keeps the exact order the tables are
   created in today (foreign keys depend on it). Never drop or recreate a
   table (see the warning at the top of `init_planner_db`).
6. No deploys, pushes or `sudo`. The deploy is Gary's.
7. Cards run one at a time and each is merged before the next starts. They
   all touch `planner_db.py` and `main.py`, so parallel branches would conflict.

## Cards, in order

**1. Safety net.** Add `scripts/test-db.sh` that starts a throwaway local
Postgres (`psql` and `pg_ctl` are installed) and runs the suite with
`PLANNER_TEST_DB_URL` set, so the DB tests actually run. Add a test that lists
every method and path from `app.main.app` and compares it to a checked-in
snapshot (`tests/route_snapshot.txt`). Done when the suite runs with no
DB-test skips and the snapshot test passes.

**2. Planner core and settings.** Create `app/planner/core.py` with
`_connect`, `_today` and `init_planner_db`, which calls a list of domain
`init_tables`. Move settings into `app/planner/settings.py`. Re-export from
`planner_db`. Proves the pattern on the smallest piece.

**3. Sketches and notes.** Move both into `app/planner/` with their routes
from `main.py` into their own routers.

**4. Trackers.** Move habits (including `habit_amounts.py` and the habit
routes in `main.py`) and tallies into one `app/planner/trackers/` package with a
single router (a package, not one file: habit amounts and tallies both define
`summary` and `create`). Habit chat stays where it is for now.

**5. Tasks.** Move tasks and their routes.

**6. Todo, part 1.** Move all the todo code, unchanged, into one
`app/planner/todo.py` with its ten routes: the lists, the items, the repeat
logic, the Today agenda, skip and the check-off history. It moves whole because
`update_todo_item` (about 120 lines) mixes plain edits with repeat and history
logic, so a file split before that function is split would force modules to
import each other's private helpers. Watch for route handlers that share a name
with the data function they call (`skip_todo_item` did).

**7. Todo, part 2.** Split `todo.py` into a package: `lists.py`, `items.py`,
`recurrence.py` (weekday and interval maths, skip, the check-off history) and
`agenda.py`, and break `update_todo_item` into small named functions while
keeping the `test_todo_*` tests green.
Done: `todo/` has `schema.py`, `lists.py`, `items.py`, `recurrence.py` and `agenda.py`, one router in `__init__.py`; `update_todo_item` is now `_exclusive_recurrence`, `_completion_reset`, `_changed_fields` and `_save_item` (the repeat date maths is `recurrence.due_after_completion`). The other 32 functions moved verbatim.

**8. Chat tools.** Turn `tools.py` into a `tools/` package: one file per group
(vault, tasks, habits, chores, workouts, audio, shows, todo, notes, research,
audio-analysis). Each file exports its tool definitions and its group keywords.
`select_tools` and `TOOLS` assemble them. Tool names and descriptions must not
change, because the model's tool-calling is tuned to them.
Done: 14 files in `app/tools/` (vault, memory, image, tasks, habits, chores, workouts, audio, shows, todo, notes, research, audio_analysis, web). Each exports `TOOLS`, `HANDLERS`, `GROUPS`, `KEYWORDS`; `__init__.py` assembles them in the original `TOOL_ORDER` and keeps `select_tools` / `with_audio_tools`. `tests/tools_snapshot.json` (made from the old `tools.py` first) pins definitions, order, groups, keywords and what gets selected for 23 sample messages. All 55 functions and constants moved verbatim.

**9. Decouple imports.** `app.main` must import with optional dependencies
missing: make `openpyxl` (and any similar heavy import) lazy where it is used.
Replace the direct imports of domain chat modules in `chat.py` with a small
registry. Add a test that imports `app.main` with `openpyxl` blocked.
Done: `openpyxl` is imported inside `workout_sheet.parse` and `tone_analysis` (numpy) inside the one tool that uses it, so `app.main` starts without either (`tests/test_import_isolation.py` blocks both in a subprocess). `chat.py` no longer imports the shows, habits, workouts or daily chat modules: each exposes `HOOKS` (`app/chat_hooks.py`) and `app/chat_domains.py` lists them in order. `chat.py` still imports `audio_jobs` for its follow-up and promise checks, which are chat logic rather than per-turn state. One small change: a failing workout or daily note is now logged and skipped like the habit one always was, instead of failing the turn.

**10. Remove the facade.** Point every caller at the new modules, delete
`planner_db.py`, and update tests and docs.
Done: `planner_db.py` is deleted. Every caller now uses the module that owns the thing (`core` for the connection, today's date and `init_planner_db`; `settings`, `notes`, `tasks`, `todo` and the habit module imported as `planner_*` aliases where a local name would clash). The tables that were still in `planner_db._init_remaining_tables` moved to an `init_tables` in the feature that uses them (daily_log, daily_import, workout_import, vault_tasks, workouts, activities, chores, recap, entertainment) and `core.table_setup_steps` lists them in the order they always ran. Checked against main: the fresh schema is identical (27 tables) and starting an existing database changes nothing. The old "everything on planner_db still exists" test became a check that every `core.<name>` and `planner_*.<name>` reference is real, which is the kind of mistake that broke the recap earlier.

**11. Frontend api split.** Split `frontend/src/api.js` into
`frontend/src/api/` by domain with an `index.js` that re-exports, so no import
elsewhere changes. Move the shared fetch wrapper and `habitRequest` helper to
`api/http.js` (and rename `habitRequest`, since tallies use it too).
Done: `frontend/src/api/` has `http.js` (the shared wrappers: `apiFetch`, `fetchWithTimeout`, `failureText`, `apiRequest` which was `workoutRequest`, and `jsonRequest` which was `habitRequest`) and one file per area: auth, chat, tasks, habits, todo, system, notes, sketches, fitness, chores, trends, settings, recap, entertainment, tallies. `api/index.js` re-exports all 91 names, so named imports are untouched; only the path changed from `../api.js` to `../api/index.js` in 28 files. Everything else moved verbatim (checked by script).

**12. TodoView.** Break `TodoView.jsx` (1,631 lines) into `ListPicker`,
`TodoItemRow`, the add-item modal and the view itself, one file each.
Done: `TodoView.jsx` went from 1,631 to 466 lines. The parts are in `frontend/src/components/todo/`: `ListPicker` (with its smart-list rows), `TodoItemRow`, `AddItemModal`, `RecurrencePopover`, `MoveToListPopover`, `ConfirmDeleteList`, `AgendaView`, `icons.jsx` and `constants.js`. All 1,522 code lines are the same as before (checked by script); only the imports and `export` keywords are new.

**13. Other large views.** Same treatment for `TodayView.jsx`, `NotesView.jsx`
and `ChatView.jsx`, one card each.
Done: `TodayView` 817 -> 348 lines (`components/today/`: Card, AlertsBanner, WeatherCard/WeatherHero, LocationPopover, icons, shared colours and `announceChange`), `NotesView` 793 -> 271 (`components/notes/`: NoteList, NoteEditor, VaultBar, ConfirmDeleteNote, note text helpers), `ChatView` 904 -> 833 (`components/chat/`: icons, audio type picker, MsgActionButton). The code lines are unchanged in all three (script check). ChatView is still big because nearly all of it is one component whose parts share state and the streaming loop; splitting that needs a rewrite (hooks for the stream and the recorder), which this plan doesn't do.

**14. Trackers naming.** Rename `HabitsView.jsx` to `TrackersView.jsx` (file
and component only; the `habits` view key and URL stay). Split its habit list
into `HabitsPanel` so it matches `TalliesPanel`.
Done: `views/TrackersView.jsx` owns the title, the Habits/Tally tabs and the Reorder button (the `habits` view key and URL are unchanged); `components/HabitsPanel.jsx` owns the habit list, add form and dialogs. One small restructure beyond moving code: the panel reports its habit count up so Reorder still hides with fewer than two habits, and switching tabs now reloads the habits (the panel remounts). Every other line is unchanged.

## Not in this plan

- Separate backend services. Extract one only if it needs a different runtime,
  failure mode or scaling (the vault-keeper, statusd and audio-scripts test).
- Schema changes, API changes, or UI changes.
- Tally reordering and per-day tally edits (feature work, not refactor).

## Risks

- **Table creation order.** Foreign keys mean order matters. Mitigation: the
  fresh-database test (`tests/test_fresh_database.py`) plus the Postgres test
  runner from card 1.
- **Chat behavior drift.** The chat model is tuned to the current tool
  descriptions. Mitigation: card 8 moves text verbatim, with a test that
  snapshots the tool names, descriptions and parameters.
- **Merge conflicts.** Mitigation: strictly sequential cards.
