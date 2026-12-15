"""Lifts from Otrera beside Naradi's own, with a fake Otrera."""

import os
import unittest
from datetime import date, timedelta
from unittest import mock

import httpx

TEST_DB_URL = os.environ.get("PLANNER_TEST_DB_URL")
if TEST_DB_URL:
    os.environ["PLANNER_DB_URL"] = TEST_DB_URL

from app import otrera_lifts  # noqa: E402
from app.planner import core  # noqa: E402

TODAY = date(2026, 11, 27)  # a Friday


class FakeApi:
    """Answers the GETs Naradi makes, from dicts shaped as Otrera's contract."""

    def __init__(self, case):
        self.calls: list[str] = []
        self.failure = None  # a status code or an exception
        self.sessions: dict[str, dict] = {}
        self.sets: dict[str, list] = {}
        self.exercises = {
            "bench": {"id": "bench", "name": "Flat Bench", "aliases": ["Bench Press"], "weight_shape": "stack"},
            "hang": {"id": "hang", "name": "Dead Hang", "aliases": [], "weight_shape": "bodyweight"},
            "bike": {"id": "bike", "name": "Bike", "aliases": [], "weight_shape": "bodyweight"},
        }
        self.program = {
            "id": "p1", "name": "Winter", "days": [{
                "id": "d1", "name": "Upper A", "slots": [
                    {"exercise_id": "bike", "warm_up": True, "superset_group": None, "set_rows": []},
                    {"exercise_id": "bench", "warm_up": False, "superset_group": None,
                     "set_rows": [{"id": "r1", "rep_target": {"text": "6-8"}}]},
                ],
            }],
        }
        for name, value in (
            ("OTRERA_TOKEN", "secret"), ("OTRERA_URL", "http://otrera:8000"),
            ("_cache", (0.0, [], {}, None)), ("_names", (0.0, [])), ("_sessions", {}),
        ):
            patcher = mock.patch.object(otrera_lifts, name, value)
            patcher.start()
            case.addCleanup(patcher.stop)
        patcher = mock.patch.object(otrera_lifts.httpx, "get", self.get)
        patcher.start()
        case.addCleanup(patcher.stop)

    def session(self, ident, on, sets, day="d1", label=None, status="done"):
        self.sessions[ident] = {
            "id": ident, "date": str(on), "status": status, "day_id": day, "program_id": "p1" if day else None, "label": label,
            "updated_at": "2026-11-01T00:00:00Z", "started_at": None,
            # Otrera's totals leave warm-ups out.
            "totals": {"sets": sum(s["exercise_id"] != "bike" for s in sets), "volume": 0},
        }
        self.sets[ident] = [
            {"id": f"{ident}-{i}", "position": i, "weight": None, "reps": None, **s} for i, s in enumerate(sets)
        ]

    def forget(self):
        otrera_lifts._cache = (0.0, [], {}, None)

    def get(self, url, params, headers, timeout):
        path = url.removeprefix("http://otrera:8000")
        self.calls.append(path)
        request = httpx.Request("GET", url)
        if isinstance(self.failure, Exception):
            raise self.failure
        if self.failure:
            return httpx.Response(self.failure, request=request)
        parts = path.split("/")[2:]
        if parts == ["sessions"]:
            body = {"items": list(self.sessions.values())[::-1], "next_page": None}
        elif parts[0] == "sessions":
            body = {**self.sessions[parts[1]], "exercises": [], "sets": self.sets[parts[1]]}
        elif parts == ["exercises"]:
            body = {"items": list(self.exercises.values()), "next_page": None}
        elif parts == ["programs", "p1"]:
            body = self.program
        else:
            return httpx.Response(404, request=request)
        return httpx.Response(200, json=body, request=request)


def lifted(weight, reps, exercise="bench", unit="lb", **more):
    return {"exercise_id": exercise, "weight": {"unit": unit, "total": weight}, "reps": reps, **more}


class ClientTests(unittest.TestCase):
    def setUp(self):
        self.api = FakeApi(self)

    def test_rows(self):
        self.api.session("s1", "2026-11-21", [
            {"exercise_id": "bike", "seconds": 300},
            lifted(225, 25, set_row_id="r1", set_type="top", note="slow", rest_pause=True, split=[
                {"reps": 12, "type": "full"}, {"reps": 8, "type": "rest_pause"}, {"reps": 5, "type": "partial"},
            ]),
            {"exercise_id": "hang", "seconds": 45},
        ])
        rows, names = otrera_lifts.load()
        self.assertEqual([r["exercise"] for r in rows], ["Flat Bench", "Dead Hang"])  # no warm-up
        bench, hang = rows
        self.assertEqual(
            (bench["session"], bench["program"], bench["weight"], bench["unit"], bench["reps"], bench["target"]),
            ("Upper A", "Winter", 225.0, "lb", 25, "6-8"),
        )
        self.assertEqual((bench["set_type"], bench["myo_raw"], bench["note"]), ("top set", "12+8++5", "slow"))
        self.assertEqual((hang["weight"], hang["unit"], hang["reps"], hang["seconds"]), (None, None, 0, 45))
        self.assertTrue(hang["bodyweight"])
        self.assertEqual(names["bench press"], "Flat Bench")

    def test_warm_ups_only_is_no_lifting(self):
        self.api.session("s1", "2026-11-21", [{"exercise_id": "bike", "seconds": 300}])
        self.assertEqual(otrera_lifts.load(), ([], {}))
        self.assertEqual(self.api.calls, ["/v1/sessions"])

    def test_old_sessions_are_read_once_until_they_change(self):
        self.api.session("s1", "2020-01-01", [lifted(100, 5)])
        otrera_lifts.load()
        otrera_lifts.load()
        self.assertEqual(self.api.calls.count("/v1/sessions/s1"), 1)
        self.api.sessions["s1"]["totals"]["volume"] = 600
        otrera_lifts.load()
        self.assertEqual(self.api.calls.count("/v1/sessions/s1"), 2)

    def test_failures(self):
        for failure, why in (
            (401, "Otrera refused Naradi's token"),
            (500, "Otrera answered with error 500"),
            (httpx.ConnectError("no"), "Otrera couldn't be reached"),
        ):
            with self.subTest(why=why):
                self.api.failure = failure
                self.api.forget()
                self.assertEqual(otrera_lifts.read(), ([], {}, why))

    def test_no_token(self):
        with mock.patch.object(otrera_lifts, "OTRERA_TOKEN", ""):
            self.assertIn("no Otrera token", otrera_lifts.read()[2])
        self.assertEqual(self.api.calls, [])


@unittest.skipUnless(TEST_DB_URL, "PLANNER_TEST_DB_URL not set")
class MergeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        assert core.PLANNER_DB_URL == TEST_DB_URL
        core.init_planner_db()

    def setUp(self):
        self.wipe()
        patcher = mock.patch.object(core, "_today", return_value=TODAY)
        patcher.start()
        self.addCleanup(patcher.stop)
        self.api = FakeApi(self)

    def tearDown(self):
        self.wipe()

    def wipe(self):
        with core._connect() as conn:
            for table in ("lift_sets", "exercise_aliases"):
                conn.execute(f"DELETE FROM {table}")

    def own(self, on, exercise, weight, reps):
        with core._connect() as conn:
            conn.execute(
                "INSERT INTO lift_sets (workout_date, position, exercise, weight, weight_unit, reps) "
                "VALUES (%s, 1, %s, %s, 'lb', %s)",
                (on, exercise, weight, reps),
            )

    def both(self):
        """The 21st is in both, the 24th only in Naradi, the 26th only in Otrera."""
        self.own("2026-11-21", "Flat Bench", 500, 1)
        self.own("2026-11-24", "bench press", 200, 8)
        self.api.session("s1", "2026-11-21", [lifted(225, 7), lifted(45, 10, exercise="bike")])
        self.api.session("s2", "2026-11-26", [lifted(235, 5)])

    def test_otrera_wins_a_date_and_the_rest_stays(self):
        from app import lifts, workout_import, workouts

        self.both()
        log = lifts.read()
        self.assertIsNone(log.problem)
        self.assertEqual(
            [(str(r["workout_date"]), r["weight"]) for r in log.sets],
            [("2026-11-21", 225.0), ("2026-11-24", 200.0), ("2026-11-26", 235.0)],
        )
        days, problem = workouts.history()
        self.assertEqual([d["volume"] for d in days], [{"lb": 1175}, {"lb": 1600}, {"lb": 1575}])
        # Otrera's alias puts Naradi's "bench press" under its exercise.
        [bench] = workout_import.list_exercises()
        self.assertEqual((bench["name"], bench["sets"], bench["linked"]), ("Flat Bench", 3, []))
        history = workout_import.exercise_history("bench press")
        self.assertEqual([d["date"] for d in history["days"]], ["2026-11-26", "2026-11-24", "2026-11-21"])
        self.assertEqual(history["best"]["weight"], 235)
        # The import still sees only its own.
        self.assertEqual(sum(e["sets"] for e in workout_import.list_exercises(otrera=False)), 2)

    def test_an_unfinished_workout_does_not_hide_a_fuller_record(self):
        from app import lifts

        self.own("2026-11-21", "Flat Bench", 500, 1)
        self.own("2026-11-24", "Flat Bench", 200, 8)
        self.api.session("s1", "2026-11-21", [lifted(225, 7)], status="in_progress")  # sheet has it
        self.api.session("s2", "2026-11-24", [lifted(205, 8)], status="done")  # finished: Otrera wins
        self.api.session("s3", "2026-11-26", [lifted(235, 5)], status="in_progress")  # nothing else has it
        log = lifts.read()
        self.assertEqual(
            [(str(r["workout_date"]), r["weight"]) for r in log.sets],
            [("2026-11-21", 500.0), ("2026-11-24", 205.0), ("2026-11-26", 235.0)],
        )
        self.assertFalse(any("unfinished" in r for r in log.sets))

    def test_recap_charts_trends_and_chat(self):
        from app import recap, recap_facts, trends, workout_charts, workout_chat

        self.both()
        facts = recap_facts.week_facts(date(2026, 11, 22))
        self.assertEqual([str(g["date"]) for g in facts["gym"]], ["2026-11-24", "2026-11-26"])
        self.assertEqual((facts["volume"], facts["previous_volume"], facts["previous_gym_days"]), (2775, 1575, 1))
        self.assertEqual([b["new"]["weight"] for b in facts["new_bests"]], [235])
        self.assertIsNone(facts["lifts_error"])
        charts = workout_charts.charts(4)
        self.assertEqual([w["volume"] for w in charts["weeks"]][-2:], [1575, 2775])
        self.assertEqual(charts["bests"][0]["weight"], 235)
        self.assertEqual([w["gym_days"] for w in trends.trends(4)["weeks"]][-2:], [1, 2])
        self.assertIn("done on 3 days", workout_chat.lifts("bench"))
        self.assertNotIn("500", workout_chat.lifts("bench"))
        self.assertNotIn("Naradi's own", recap.body(facts))

    def test_unreachable_shows_naradis_own_and_says_so(self):
        from app import connector, recap, recap_facts, workout_charts, workout_chat, workouts

        self.both()
        self.api.failure = httpx.ConnectError("no")
        why = "Lifts are Naradi's own records only: Otrera couldn't be reached"
        days, problem = workouts.history()
        self.assertEqual((problem, [d["date"] for d in days]), (why, ["2026-11-24", "2026-11-21"]))
        self.assertEqual(workout_charts.charts(4)["lifts_error"], why)
        self.assertIn(why, recap.body(recap_facts.week_facts(date(2026, 11, 22))))
        reply = workout_chat.lifts("bench")
        self.assertIn("500 lb x 1", reply)
        self.assertIn(why, reply)
        self.assertIn(why, connector.session(TODAY))

    def test_held_exercise_reads_in_seconds(self):
        from app import workout_chat

        self.api.session("s1", TODAY - timedelta(days=1), [{"exercise_id": "hang", "seconds": 45}])
        self.assertIn("45 seconds at bodyweight", workout_chat.lifts("dead hang"))

    def test_chat_spots_an_otrera_exercise(self):
        from app import workout_chat

        self.assertTrue(workout_chat.mentions("when did I last flat bench?"))


if __name__ == "__main__":
    unittest.main()
