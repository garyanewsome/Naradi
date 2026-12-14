import os
import unittest
from datetime import date
from unittest import mock

import httpx

TEST_DB_URL = os.environ.get("PLANNER_TEST_DB_URL")
if TEST_DB_URL:
    os.environ["PLANNER_DB_URL"] = TEST_DB_URL

from app import activities  # noqa: E402
from app.planner import core  # noqa: E402
from tests.fake_otrera import FakeOtrera  # noqa: E402


def item(on, type_="Work walk", distance={"value": 1.5, "unit": "mi"}, seconds=1800, note=None):
    return {"id": f"{on}-{type_}", "type": type_, "date": on, "distance": distance, "seconds": seconds, "note": note}


class OtreraClientTests(unittest.TestCase):
    def setUp(self):
        for name, value in (("OTRERA_TOKEN", "secret"), ("OTRERA_URL", "http://otrera:8000"), ("_names", (0.0, []))):
            patcher = mock.patch.object(activities, name, value)
            patcher.start()
            self.addCleanup(patcher.stop)

    def serve(self, *answers):
        """Each answer is a page's (items, next_page), a status code or an exception."""
        calls = []

        def get(url, params, headers, timeout):
            calls.append((url, params, headers))
            answer = answers[min(len(calls), len(answers)) - 1]
            if isinstance(answer, Exception):
                raise answer
            request = httpx.Request("GET", url)
            if isinstance(answer, int):
                return httpx.Response(answer, request=request)
            if isinstance(answer, tuple):
                return httpx.Response(200, json={"items": answer[0], "next_page": answer[1]}, request=request)
            return httpx.Response(200, text=answer, request=request)

        patcher = mock.patch.object(activities.httpx, "get", get)
        patcher.start()
        self.addCleanup(patcher.stop)
        return calls

    def test_reads_every_page_oldest_first(self):
        calls = self.serve(
            ([item("2026-11-27")], "p2"),
            ([item("2026-11-20", "Bike", distance=None, seconds=None, note="easy")], None),
        )
        found = activities.entries(date(2026, 11, 1), date(2026, 11, 30))
        self.assertEqual([r["activity"] for r in found], ["Bike", "Work walk"])
        self.assertEqual(
            found[0],
            {"id": "2026-11-20-Bike", "activity_date": date(2026, 11, 20), "activity": "Bike", "distance": None,
             "distance_unit": None, "duration_seconds": None, "note": "easy"},
        )
        url, params, headers = calls[0]
        self.assertEqual((url, headers), ("http://otrera:8000/v1/activities", {"Authorization": "Bearer secret"}))
        self.assertEqual(params, {"limit": 200, "from": "2026-11-01", "to": "2026-11-30"})
        self.assertEqual(calls[1][1]["page"], "p2")

    def test_trouble_says_what_is_wrong(self):
        for answer, words in (
            (401, "refused Naradi's token"),
            (403, "refused Naradi's token"),
            (500, "answered with error 500"),
            (httpx.ConnectError("x"), "couldn't be reached"),
            (httpx.ReadTimeout("x"), "couldn't be reached"),
            ("not json", "couldn't be read"),
            (([{"type": "Walk"}], None), "couldn't be read"),
        ):
            with self.subTest(words=words):
                self.serve(answer)
                found, problem = activities.read()
                self.assertEqual(found, [])
                self.assertIn(words, problem)

    def test_without_a_token_nothing_is_asked(self):
        calls = self.serve(([], None))
        with mock.patch.object(activities, "OTRERA_TOKEN", ""):
            self.assertIn("no Otrera token", activities.read()[1])
        self.assertEqual(calls, [])

    def test_names_are_reused_for_a_while(self):
        calls = self.serve(([item("2026-11-27"), item("2026-11-26", "Bike")], None), 500)
        self.assertEqual(activities.names(), ["Bike", "Work walk"])
        self.assertEqual(activities.names(), ["Bike", "Work walk"])
        self.assertEqual(len(calls), 1)
        with mock.patch.object(activities.time, "monotonic", return_value=10**9):
            # Otrera down: the names known so far are kept.
            self.assertEqual(activities.names(), ["Bike", "Work walk"])
        self.assertEqual(len(calls), 2)


@unittest.skipUnless(TEST_DB_URL, "PLANNER_TEST_DB_URL not set")
class ActivityRouteTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from fastapi import FastAPI
        from fastapi.testclient import TestClient

        from app import workouts

        assert core.PLANNER_DB_URL == TEST_DB_URL
        core.init_planner_db()
        app = FastAPI()
        app.include_router(activities.router)
        app.include_router(workouts.router)
        cls.client = TestClient(app)

    def setUp(self):
        self.wipe()
        self.otrera = FakeOtrera(self)

    def tearDown(self):
        self.wipe()

    def wipe(self):
        with core._connect() as conn:
            for table in ("lift_sets", "activities", "walks", "workout_pastes"):
                conn.execute(f"DELETE FROM {table}")

    def test_listing_is_newest_first(self):
        self.otrera.add("2020-01-05")
        self.otrera.add("2020-01-07", "Bike")
        body = self.client.get("/activities").json()
        self.assertEqual([(e["date"], e["activity"]) for e in body["entries"]],
                         [("2020-01-07", "Bike"), ("2020-01-05", "Work walk")])
        self.assertIsNone(body["error"])

    def test_naradi_cannot_add_change_or_delete(self):
        self.assertEqual(self.client.post("/activities", json={}).status_code, 405)
        self.assertIn(self.client.put("/activities/1", json={}).status_code, (404, 405))
        self.assertIn(self.client.delete("/activities/1").status_code, (404, 405))

    def test_the_old_table_is_not_counted(self):
        with core._connect() as conn:
            conn.execute("INSERT INTO activities (activity_date, activity, duration_seconds) VALUES ('2020-01-05', 'Old', 60)")
        self.assertEqual(self.client.get("/activities").json()["entries"], [])
        self.assertEqual(self.client.get("/workouts").json()["days"], [])

    def test_shows_in_workout_history(self):
        self.otrera.add("2020-01-05")
        [day] = self.client.get("/workouts").json()["days"]
        self.assertEqual([a["activity"] for a in day["activities"]], ["Work walk"])
        self.assertEqual((day["date"], day["sets"]), ("2020-01-05", []))

    def test_an_unreachable_otrera_leaves_the_lifting(self):
        self.client.post("/workouts", json={"text": "WORKOUT 2020-01-05\nlift | Squat | 100 lb | 5"})
        self.otrera.problem = "Activities can't be shown: Otrera couldn't be reached"
        body = self.client.get("/workouts").json()
        self.assertEqual((len(body["days"]), body["activities_error"]), (1, self.otrera.problem))
        self.assertEqual(self.client.get("/activities").json(), {"entries": [], "error": self.otrera.problem})

    def test_old_walks_copy_over_once(self):
        def old():
            with core._connect() as conn:
                return [r["activity"] for r in conn.execute("SELECT activity FROM activities").fetchall()]

        with core._connect() as conn:
            conn.execute("DROP TABLE activities")  # only ever the throwaway test database
            paste = conn.execute("INSERT INTO workout_pastes (raw_text) VALUES ('x') RETURNING id").fetchone()["id"]
            conn.execute(
                "INSERT INTO walks (paste_id, workout_date, position, activity, duration_seconds) "
                "VALUES (%s, '2020-01-01', 1, 'pad', 600)",
                (paste,),
            )
        core.init_planner_db()
        self.assertEqual(old(), ["pad"])
        with core._connect() as conn:
            conn.execute("DELETE FROM activities")
        core.init_planner_db()
        self.assertEqual(old(), [])


if __name__ == "__main__":
    unittest.main()
