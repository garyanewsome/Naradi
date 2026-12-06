"""The todo routes (lists, items, agenda, skip) that used to live in main.py."""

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
from app.planner import core, todo

TODAY = date(2026, 12, 9)  # a Wednesday


def day(offset):
    return (TODAY + timedelta(days=offset)).isoformat()


class PureTests(unittest.TestCase):
    def test_planner_db_still_offers_what_moved(self):
        for name in ("list_todo_lists", "create_todo_list", "update_todo_list", "delete_todo_list", "find_todo_list_by_name",
                     "get_or_create_todo_list", "list_all_open_todo_items", "find_open_todo_items_by_text", "list_todo_items",
                     "create_todo_item", "update_todo_item", "list_agenda_items", "skip_todo_item", "delete_todo_item"):
            self.assertIs(getattr(planner_db, name), getattr(todo, name), name)

    def test_the_router_has_the_todo_routes(self):
        app = FastAPI()
        app.include_router(todo.router)
        paths = {(method.upper(), path) for path, ops in app.openapi()["paths"].items() for method in ops}
        self.assertEqual(
            paths,
            {("GET", "/todo-lists"), ("POST", "/todo-lists"), ("PATCH", "/todo-lists/{list_id}"), ("DELETE", "/todo-lists/{list_id}"),
             ("GET", "/todo-lists/{list_id}/items"), ("POST", "/todo-lists/{list_id}/items"), ("PATCH", "/todo-items/{item_id}"),
             ("GET", "/todo-items/agenda"), ("POST", "/todo-items/{item_id}/skip"), ("DELETE", "/todo-items/{item_id}")},
        )

    def test_no_route_handler_shares_a_name_with_another_function(self):
        # skip_todo_item once called itself forever after the move, because
        # its route handler had the same name as the function it calls.
        import ast
        import inspect

        tree = ast.parse(inspect.getsource(todo))
        names = [node.name for node in tree.body if isinstance(node, ast.FunctionDef)]
        self.assertEqual(len(names), len(set(names)), sorted(n for n in names if names.count(n) > 1))


@unittest.skipUnless(TEST_DB_URL, "PLANNER_TEST_DB_URL not set")
class RouteTests(unittest.TestCase):
    def setUp(self):
        planner_db.init_planner_db()
        with core._connect() as conn:
            conn.execute("DELETE FROM todo_lists")
            conn.execute("DELETE FROM todo_completions")
        patcher = mock.patch.object(core, "_today", return_value=TODAY)
        patcher.start()
        self.addCleanup(patcher.stop)
        app = FastAPI()
        app.include_router(todo.router)
        self.client = TestClient(app)

    def new_list(self, name="Errands"):
        return self.client.post("/todo-lists", json={"name": name}).json()

    def new_item(self, list_id, text, **fields):
        return self.client.post(f"/todo-lists/{list_id}/items", json={"text": text, **fields}).json()

    def test_list_lifecycle_and_counts(self):
        lst = self.new_list()
        self.assertEqual((lst["name"], lst["open_count"]), ("Errands", 0))
        self.new_item(lst["id"], "overdue thing", due_date=day(-1))
        self.new_item(lst["id"], "today thing", due_date=day(0))
        self.new_item(lst["id"], "no date")
        shown = self.client.get("/todo-lists").json()["lists"][0]
        self.assertEqual((shown["open_count"], shown["due_today_count"], shown["overdue_count"]), (3, 1, 1))
        self.client.patch(f"/todo-lists/{lst['id']}", json={"name": "Chores"})
        self.assertEqual(self.client.get("/todo-lists").json()["lists"][0]["name"], "Chores")
        self.assertEqual(self.client.delete(f"/todo-lists/{lst['id']}").json(), {"status": "ok"})
        self.assertEqual(self.client.get("/todo-lists").json(), {"lists": []})
        with core._connect() as conn:  # the items went with the list
            self.assertEqual(conn.execute("SELECT count(*) AS n FROM todo_items").fetchone()["n"], 0)

    def test_items_open_first_then_done(self):
        lst = self.new_list()
        first = self.new_item(lst["id"], "first")
        second = self.new_item(lst["id"], "second")
        self.client.patch(f"/todo-items/{first['id']}", json={"done": True})
        items = self.client.get(f"/todo-lists/{lst['id']}/items").json()["items"]
        self.assertEqual([(i["text"], i["done"]) for i in items], [("second", False), ("first", True)])
        self.client.patch(f"/todo-items/{first['id']}", json={"done": False})
        self.assertEqual(self.client.delete(f"/todo-items/{second['id']}").json(), {"status": "ok"})
        self.assertEqual([i["text"] for i in self.client.get(f"/todo-lists/{lst['id']}/items").json()["items"]], ["first"])

    def test_completing_a_repeating_item_resets_it_and_the_response_says_so(self):
        lst = self.new_list()
        item = self.new_item(lst["id"], "trash", recurrence_days=3)
        result = self.client.patch(f"/todo-items/{item['id']}", json={"done": True}).json()
        self.assertEqual((result["done"], result["due_date"]), (False, day(3)))
        weekly = self.new_item(lst["id"], "gym", recurrence_weekdays="1,5")
        result = self.client.patch(f"/todo-items/{weekly['id']}", json={"done": True}).json()
        self.assertEqual((result["done"], result["due_date"]), (False, day(2)))  # Friday the 11th

    def test_moving_an_item_to_another_list_and_to_a_missing_one(self):
        a, b = self.new_list("A"), self.new_list("B")
        item = self.new_item(a["id"], "move me")
        moved = self.client.patch(f"/todo-items/{item['id']}", json={"list_id": b["id"]}).json()
        self.assertEqual(moved["list_id"], b["id"])
        missing = self.client.patch(f"/todo-items/{item['id']}", json={"list_id": 999999})
        self.assertEqual(missing.status_code, 404)

    def test_agenda_buckets(self):
        lst = self.new_list()
        self.new_item(lst["id"], "late", due_date=day(-2))
        self.new_item(lst["id"], "now", due_date=day(0))
        self.new_item(lst["id"], "soon", due_date=day(1))
        self.new_item(lst["id"], "later", due_date=day(5))
        agenda = self.client.get("/todo-items/agenda").json()
        self.assertEqual(agenda["today"], day(0))
        self.assertEqual([i["text"] for i in agenda["overdue"]], ["late"])
        self.assertEqual([i["text"] for i in agenda["due_today"]], ["now"])
        self.assertEqual([i["text"] for i in agenda["tomorrow"]], ["soon"])
        self.assertEqual(agenda["overdue"][0]["list_name"], "Errands")

    def test_skip_route(self):
        lst = self.new_list()
        repeating = self.new_item(lst["id"], "water plants", recurrence_days=2, due_date=day(-5))
        skipped = self.client.post(f"/todo-items/{repeating['id']}/skip")
        self.assertEqual((skipped.status_code, skipped.json()["due_date"]), (200, day(2)))  # counted from today
        plain = self.new_item(lst["id"], "one-off")
        self.assertEqual(self.client.post(f"/todo-items/{plain['id']}/skip").status_code, 400)
        self.assertEqual(self.client.post("/todo-items/999999/skip").status_code, 404)


if __name__ == "__main__":
    unittest.main()
