"""The lifting Naradi shows: Otrera's, plus Naradi's own (the spreadsheet import
and pasted workouts) for every date Otrera has no lifting for. A date comes from
one or the other, so nothing counts twice. Everything that reads lifting for the
Fitness page, Trends, the recap, chat or the connector goes through here; the
import and paste code work on Naradi's own tables."""

from datetime import date

from app import otrera_lifts
from app.otrera_lifts import key as exercise_key
from app.planner import core


class Log:
    """`sets`: oldest day first, in order within a day. `problem`: a sentence to
    show when Otrera couldn't be read, else None."""

    def __init__(self, sets: list[dict], links: dict, names: dict, problem: str | None):
        self.sets, self.links, self.names, self.problem = sets, links, names, problem

    def name(self, recorded: str) -> str:
        """The name a recorded one counts under: links made in Naradi ("same
        as"), and Otrera's name for any name or alias of one of its exercises."""
        first = self.links.get(exercise_key(recorded), recorded)
        official = self.names.get(exercise_key(first), first)
        return self.links.get(exercise_key(official), official)

    def fixed(self, recorded: str) -> bool:
        """Whether that name is settled by a link or by Otrera, rather than
        being the newest spelling in the log."""
        return exercise_key(recorded) in self.links or exercise_key(recorded) in self.names


def _notice(why: str | None) -> str | None:
    return why and f"Lifts are Naradi's own records only: {why}"


def problem() -> str | None:
    return _notice(otrera_lifts.read()[2])


def read(start: date | None = None, end: date | None = None, otrera: bool = True) -> Log:
    """`otrera=False` gives Naradi's own records alone."""
    theirs, names, why = otrera_lifts.read() if otrera else ([], {}, None)
    with core._connect() as conn:
        links = {
            row["alias_key"]: row["canonical"]
            for row in conn.execute("SELECT alias_key, canonical FROM exercise_aliases").fetchall()
        }
        ours = conn.execute(
            """
            SELECT s.workout_date, w.session_name AS session, p.name AS program, s.exercise, s.bodyweight,
                   s.weight::float8 AS weight, s.weight_unit AS unit, s.reps, s.set_type, s.target,
                   s.per_side::float8 AS per_side, s.base_weight::float8 AS base_weight, s.base_kind,
                   s.myo, s.superset, s.note,
                   s.myo_raw, s.full_reps, s.rest_pause_reps, s.partial_reps
            FROM lift_sets s
            LEFT JOIN workouts w ON w.id = s.workout_id
            LEFT JOIN workout_programs p ON p.id = w.program_id
            WHERE (%(start)s::date IS NULL OR s.workout_date >= %(start)s)
              AND (%(end)s::date IS NULL OR s.workout_date <= %(end)s)
            ORDER BY s.workout_date, w.session_name, s.position
            """,
            {"start": start, "end": end},
        ).fetchall()
    # A date comes from Otrera, unless every Otrera workout that day is still
    # unfinished and Naradi has its own record: a half-logged workout must not
    # hide the fuller sheet record. Finished ones win, as does Otrera when
    # Naradi has nothing for the day.
    own_dates = {row["workout_date"] for row in ours}
    unfinished: dict = {}
    for row in theirs:
        unfinished[row["workout_date"]] = unfinished.get(row["workout_date"], True) and row.pop("unfinished", False)
    theirs = [row for row in theirs if not (unfinished[row["workout_date"]] and row["workout_date"] in own_dates)]
    covered = {row["workout_date"] for row in theirs}
    sets = [dict(row) for row in ours if row["workout_date"] not in covered]
    sets += [
        row for row in theirs
        if (start is None or row["workout_date"] >= start) and (end is None or row["workout_date"] <= end)
    ]
    sets.sort(key=lambda row: row["workout_date"])  # stable: keeps each day's order
    return Log(sets, links, names, _notice(why))
