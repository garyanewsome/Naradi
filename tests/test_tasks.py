import os
import unittest
from datetime import date

TEST_DB_URL = os.environ.get("PLANNER_TEST_DB_URL")
if TEST_DB_URL:
    os.environ["PLANNER_DB_URL"] = TEST_DB_URL

from fastapi import FastAPI
from fastapi.testclient import TestClient

from app import planner_db
from app.planner import core, tasks


class PureTests(unittest.TestCase):
    def test_planner_db_still_offers_what_moved(self):
        for name in ("create_task", "list_tasks", "reopen_task", "find_open_tasks_by_title", "update_task",
                     "complete_task", "delete_task"):
            self.assertIs(getattr(planner_db, name), getattr(tasks, name), name)

    def test_the_router_has_the_five_task_routes(self):
        app = FastAPI()
        app.include_router(tasks.router)
        paths = {(method.upper(), path) for path, ops in app.openapi()["paths"].items() for method in ops}
        self.assertEqual(
            paths,
            {("GET", "/tasks"), ("POST", "/tasks"), ("PATCH", "/tasks/{task_id}"), ("PATCH", "/tasks/{task_id}/complete"),
             ("PATCH", "/tasks/{task_id}/reopen"), ("DELETE", "/tasks/{task_id}")},
        )


@unittest.skipUnless(TEST_DB_URL, "PLANNER_TEST_DB_URL not set")
class DbTests(unittest.TestCase):
    def setUp(self):
        planner_db.init_planner_db()
        with core._connect() as conn:
            conn.execute("DELETE FROM tasks")
        app = FastAPI()
        app.include_router(tasks.router)
        self.client = TestClient(app)

    def test_positions_count_up_within_each_quadrant(self):
        a = tasks.create_task("a", "do")
        b = tasks.create_task("b", "do")
        c = tasks.create_task("c", "next")
        self.assertEqual((a["position"], b["position"], c["position"]), (0, 1, 0))
        self.assertEqual([t["title"] for t in tasks.list_tasks()], ["a", "b", "c"])  # quadrant, then position

    def test_update_only_changes_what_was_sent_and_empty_due_date_clears(self):
        task = tasks.create_task("write", "do", due_date="2026-12-24", notes="draft")
        tasks.update_task(task["id"], title="write more")
        row = tasks.list_tasks()[0]
        self.assertEqual((row["title"], row["notes"], row["due_date"]), ("write more", "draft", date(2026, 12, 24)))
        tasks.update_task(task["id"], due_date="", notes="", quadrant="schedule", position=2.5)
        row = tasks.list_tasks()[0]
        self.assertEqual((row["due_date"], row["notes"], row["quadrant"], row["position"]), (None, "", "schedule", 2.5))
        tasks.update_task(task["id"])  # nothing to change is fine

    def test_complete_reopen_find_and_delete(self):
        task = tasks.create_task("Buy limes", "backlog")
        self.assertEqual([t["id"] for t in tasks.find_open_tasks_by_title("limes")], [task["id"]])
        tasks.complete_task(task["id"])
        self.assertEqual(tasks.list_tasks(), [])
        done = tasks.list_tasks(status="done")
        self.assertEqual((done[0]["status"], done[0]["completed_at"] is not None), ("done", True))
        self.assertEqual(tasks.find_open_tasks_by_title("limes"), [])
        tasks.reopen_task(task["id"])
        self.assertEqual(tasks.list_tasks()[0]["completed_at"], None)
        self.assertEqual(len(tasks.list_tasks(status=None)), 1)
        tasks.delete_task(task["id"])
        self.assertEqual(tasks.list_tasks(status=None), [])

    def test_done_tasks_list_newest_first(self):
        first, second = tasks.create_task("first", "do"), tasks.create_task("second", "do")
        tasks.complete_task(first["id"])
        tasks.complete_task(second["id"])
        self.assertEqual([t["title"] for t in tasks.list_tasks(status="done")], ["second", "first"])

    def test_routes(self):
        created = self.client.post("/tasks", json={"title": "ship it", "quadrant": "do", "due_date": "2026-12-31"}).json()
        self.assertEqual((created["title"], created["quadrant"], created["status"]), ("ship it", "do", "open"))
        self.assertEqual(self.client.patch(f"/tasks/{created['id']}", json={"title": "ship it now", "due_date": ""}).json(), {"status": "ok"})
        listed = self.client.get("/tasks").json()["tasks"]
        self.assertEqual((listed[0]["title"], listed[0]["due_date"]), ("ship it now", None))
        self.client.patch(f"/tasks/{created['id']}/complete")
        self.assertEqual(self.client.get("/tasks").json(), {"tasks": []})
        self.assertEqual(len(self.client.get("/tasks?status=done").json()["tasks"]), 1)
        self.client.patch(f"/tasks/{created['id']}/reopen")
        self.assertEqual(len(self.client.get("/tasks").json()["tasks"]), 1)
        self.assertEqual(self.client.delete(f"/tasks/{created['id']}").json(), {"status": "ok"})

    def test_a_bad_quadrant_is_refused(self):
        self.assertEqual(self.client.post("/tasks", json={"title": "x", "quadrant": "someday"}).status_code, 422)
        task = tasks.create_task("x", "do")
        self.assertEqual(self.client.patch(f"/tasks/{task['id']}", json={"quadrant": "someday"}).status_code, 422)


if __name__ == "__main__":
    unittest.main()
