"""What happened in a week. Every count, total and comparison in the recap is
worked out here, in code."""

from datetime import date, timedelta

from app import activities, chores, daily_log, lifts, workout_import
from app.planner import core
from app.config import APP_TIMEZONE


def _activities(rows: list[dict]) -> list[dict]:
    found: dict[str, dict] = {}
    for row in rows:
        entry = found.setdefault(
            workout_import.exercise_key(row["activity"]),
            {"name": row["activity"], "count": 0, "seconds": 0, "miles": 0.0},
        )
        entry["count"] += 1
        entry["seconds"] += row["duration_seconds"] or 0
        if row["distance"] is not None:
            km = row["distance_unit"] == "km"
            entry["miles"] += row["distance"] / 1.609344 if km else row["distance"]
    return [
        {"name": e["name"], "count": e["count"], "minutes": round(e["seconds"] / 60), "miles": round(e["miles"], 2)}
        for e in sorted(found.values(), key=lambda e: e["name"].casefold())
    ]


def _new_bests(log: lifts.Log, start: date, end: date) -> list[dict]:
    """Exercises whose best set this week beats everything before it. A first
    ever session isn't a record."""
    grouped: dict[str, dict] = {}
    # Oldest day first.
    for row in log.sets:
        if row["workout_date"] > end:
            continue
        name = log.name(row["exercise"])
        group = grouped.setdefault(workout_import.exercise_key(name), {"name": name, "before": [], "week": []})
        item = {f: row[f] for f in ("weight", "unit", "per_side", "reps", "seconds") if f in row}
        group["week" if row["workout_date"] >= start else "before"].append(item)
    bests = []
    for group in grouped.values():
        if not group["before"] or not group["week"]:
            continue
        old = workout_import.best_set(group["before"])
        new = workout_import.best_set(group["week"])
        # Ties go to the first listed, so only a strictly better set wins.
        if workout_import.best_set([old, new]) is new:
            bests.append({"exercise": group["name"], "new": new, "old": old})
    return sorted(bests, key=lambda b: b["exercise"].casefold())


def _volume(sets: list[dict]) -> int:
    """Full load in pounds."""
    return round(sum(
        s["weight"] * s["reps"] * (workout_import.LB_PER_KG if s["unit"] == "kg" else 1)
        for s in sets if s["weight"] is not None
    ))


def _gym_days(sets: list[dict]) -> list[dict]:
    days: dict[date, list[dict]] = {}
    for item in sets:
        days.setdefault(item["workout_date"], []).append(item)
    return [
        {"date": on, "session": ", ".join(sorted({s["session"] for s in found if s["session"]})),
         "sets": len(found), "volume": _volume(found)}
        for on, found in sorted(days.items())
    ]


def week_facts(week_start: date) -> dict:
    """`week_start` is a Sunday (weeks run Sunday to Saturday here). "Slipping" is as things stand today."""
    today = core._today()
    end = week_start + timedelta(days=6)
    previous = week_start - timedelta(weeks=1)
    next_start, next_end = end + timedelta(days=1), end + timedelta(days=7)
    log = lifts.read(end=end)
    gym = _gym_days([s for s in log.sets if s["workout_date"] >= week_start])
    before = [s for s in log.sets if previous <= s["workout_date"] < week_start]
    previous_gym_days = len({s["workout_date"] for s in before})
    previous_volume = _volume(before)
    with core._connect() as conn:
        def rows(query, **params):
            return [dict(r) for r in conn.execute(query, {"tz": APP_TIMEZONE, **params}).fetchall()]

        tasks_done = rows(
            """SELECT title FROM tasks WHERE status = 'done'
               AND (completed_at AT TIME ZONE %(tz)s)::date BETWEEN %(a)s AND %(b)s ORDER BY completed_at""",
            a=week_start, b=end,
        )
        todos_done = rows(
            """SELECT item_text AS text, list_name AS list FROM todo_completions
               WHERE (completed_at AT TIME ZONE %(tz)s)::date BETWEEN %(a)s AND %(b)s ORDER BY completed_at""",
            a=week_start, b=end,
        )
        habits = rows(
            """SELECT h.name,
                 count(l.id) FILTER (WHERE l.logged_date BETWEEN %(a)s AND %(b)s) AS days,
                 count(l.id) FILTER (WHERE l.logged_date BETWEEN %(p)s AND %(a)s::date - 1) AS previous
               FROM habits h LEFT JOIN habit_logs l ON l.habit_id = h.id
               GROUP BY h.id, h.name ORDER BY lower(h.name)""",
            a=week_start, b=end, p=previous,
        )
        chores_done = rows(
            """SELECT c.name, l.done_date AS date FROM chore_logs l JOIN chores c ON c.id = l.chore_id
               WHERE l.done_date BETWEEN %(a)s AND %(b)s ORDER BY l.done_date, lower(c.name)""",
            a=week_start, b=end,
        )
        overdue_todos = rows(
            """SELECT i.text, l.name AS list, i.due_date AS date FROM todo_items i
               JOIN todo_lists l ON l.id = i.list_id
               WHERE NOT i.done AND i.due_date < %(today)s ORDER BY i.due_date""",
            today=today,
        )
        overdue_tasks = rows(
            "SELECT title, due_date AS date FROM tasks WHERE status = 'open' AND due_date < %(today)s ORDER BY due_date",
            today=today,
        )
        upcoming = rows(
            """SELECT text AS title, due_date AS date FROM todo_items
               WHERE NOT done AND due_date BETWEEN %(a)s AND %(b)s
               UNION ALL
               SELECT title, due_date FROM tasks WHERE status = 'open' AND due_date BETWEEN %(a)s AND %(b)s
               ORDER BY date, title""",
            a=next_start, b=next_end,
        )
        logged_days = daily_log.between(conn, previous, end)
    bests = _new_bests(log, week_start, end)
    logged, activities_error = activities.read(week_start, end)

    for group in (gym, chores_done, overdue_todos, overdue_tasks, upcoming):
        for row in group:
            row["date"] = row["date"].isoformat()
    return {
        "week_start": week_start.isoformat(),
        "week_end": end.isoformat(),
        "as_of": today.isoformat(),
        "complete": today > end,
        "tasks_done": [t["title"] for t in tasks_done],
        "todos_done": todos_done,
        "habits": habits,
        "gym": gym,
        "volume": sum(d["volume"] for d in gym),
        "previous_volume": previous_volume,
        "previous_gym_days": previous_gym_days,
        "new_bests": bests,
        "lifts_error": log.problem,
        "activities": _activities(logged),
        "activities_error": activities_error,
        "chores_done": chores_done,
        "daily": {
            "week": daily_log.week_summary(logged_days, week_start),
            "previous": daily_log.week_summary(logged_days, previous),
        },
        "slipping": {
            "todos": overdue_todos,
            "tasks": overdue_tasks,
            "chores": [c["name"] for c in chores.list_chores() if c["due"]],
            "habits": [h["name"] for h in habits if h["days"] == 0 and h["previous"] > 0],
        },
        "upcoming": upcoming,
    }
