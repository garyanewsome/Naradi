"""The habit routes that used to live in main.py, and the one trackers router."""

import os
import unittest
from datetime import date, timedelta
from unittest import mock

TEST_DB_URL = os.environ.get("PLANNER_TEST_DB_URL")
if TEST_DB_URL:
    os.environ["PLANNER_DB_URL"] = TEST_DB_URL

from fastapi import FastAPI
from fastapi.testclient import TestClient

from app import planner_db
from app.planner import core, trackers
from app.planner.trackers import habits

TODAY = date(2026, 12, 9)


class PureTests(unittest.TestCase):
    def test_planner_db_still_offers_what_moved(self):
        for name in ("delete_habit", "get_or_create_habit", "habit_amounts_by_day", "habit_history", "habit_last_n_days",
                     "habit_streak", "list_habits_with_streaks", "log_habit", "set_habit_log", "set_habit_order"):
            self.assertIs(getattr(planner_db, name), getattr(habits, name), name)

    def test_one_router_serves_habits_amounts_and_tallies(self):
        app = FastAPI()
        app.include_router(trackers.router)
        paths = {(method.upper(), path) for path, ops in app.openapi()["paths"].items() for method in ops}
        for expected in (("GET", "/habits"), ("PUT", "/habits/order"), ("POST", "/habits"), ("PUT", "/habits/{habit_id}/amount"),
                         ("GET", "/tallies"), ("POST", "/tallies/{tally_id}/bump")):
            self.assertIn(expected, paths)


@unittest.skipUnless(TEST_DB_URL, "PLANNER_TEST_DB_URL not set")
class RouteTests(unittest.TestCase):
    def setUp(self):
        planner_db.init_planner_db()
        with core._connect() as conn:
            conn.execute("DELETE FROM habits")
        patcher = mock.patch.object(core, "_today", return_value=TODAY)
        patcher.start()
        self.addCleanup(patcher.stop)
        app = FastAPI()
        app.include_router(trackers.router)
        self.client = TestClient(app)

    def test_log_streak_toggle_history_and_delete(self):
        self.assertEqual(self.client.post("/habits/log", json={"name": "Floss"}).json(), {"streak": 1})
        listed = self.client.get("/habits").json()["habits"]
        self.assertEqual([h["name"] for h in listed], ["Floss"])
        habit = listed[0]
        self.assertEqual(len(habit["last_7_days"]), 7)
        self.assertTrue(habit["last_7_days"][-1]["logged"])

        yesterday = (TODAY - timedelta(days=1)).isoformat()
        self.client.patch(f"/habits/{habit['id']}/log", json={"date": yesterday, "logged": True})
        self.assertEqual(self.client.post("/habits/log", json={"name": "Floss"}).json(), {"streak": 2})
        history = self.client.get(f"/habits/{habit['id']}/history").json()
        self.assertEqual(history["dates"], [yesterday, TODAY.isoformat()])
        self.assertEqual(history["today"], TODAY.isoformat())

        self.client.patch(f"/habits/{habit['id']}/log", json={"date": yesterday, "logged": False})
        self.assertEqual(self.client.get(f"/habits/{habit['id']}/history").json()["dates"], [TODAY.isoformat()])

        self.assertEqual(self.client.delete(f"/habits/{habit['id']}").status_code, 200)
        self.assertEqual(self.client.get("/habits").json(), {"habits": []})
        self.assertEqual(self.client.get(f"/habits/{habit['id']}/history").status_code, 404)

    def test_order_route_and_validation(self):
        ids = {name: planner_db.get_or_create_habit(name)["id"] for name in ("A", "B", "C")}
        response = self.client.put("/habits/order", json={"ids": [ids["C"], ids["A"], ids["B"], ids["C"]]})  # repeat ignored
        self.assertEqual(response.status_code, 200)
        self.assertEqual([h["name"] for h in self.client.get("/habits").json()["habits"]], ["C", "A", "B"])
        self.assertEqual(self.client.put("/habits/order", json={"ids": list(range(201))}).status_code, 422)

    def test_tallies_still_answer_through_the_same_router(self):
        tid = self.client.post("/tallies", json={"name": "Coffee"}).json()["id"]
        self.assertEqual(self.client.post(f"/tallies/{tid}/bump", json={"delta": 1}).json(), {"count": 1})
        self.assertEqual(self.client.get("/tallies").json()["tallies"][0]["totals"]["today"], 1)


if __name__ == "__main__":
    unittest.main()
