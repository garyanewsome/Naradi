"""Searching todo items across every list. Needs a throwaway Postgres:

    scripts/test-db.sh tests.test_todo_search
"""

import os
import unittest

TEST_DB_URL = os.environ.get("PLANNER_TEST_DB_URL")
if TEST_DB_URL:
    os.environ["PLANNER_DB_URL"] = TEST_DB_URL

from app.planner import core  # noqa: E402
from app.planner import todo as planner_todo  # noqa: E402


@unittest.skipUnless(TEST_DB_URL, "PLANNER_TEST_DB_URL not set")
class TodoSearchTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        assert core.PLANNER_DB_URL == TEST_DB_URL
        core.init_planner_db()

    def setUp(self):
        self.pack = planner_todo.create_todo_list("search pack")["id"]
        self.work = planner_todo.create_todo_list("search work")["id"]
        self.addCleanup(planner_todo.delete_todo_list, self.pack)
        self.addCleanup(planner_todo.delete_todo_list, self.work)
        self.add(self.pack, "Pack the navy suit")
        self.add(self.pack, "Pack a blue tie")
        self.add(self.work, "Email the suit tailor")
        self.add(self.work, "100% done report_final")

    def add(self, list_id, text):
        return planner_todo.post_todo_item(list_id, planner_todo.TodoItemRequest(text=text))

    def texts(self, query):
        return [i["text"] for i in planner_todo.search_items(query)]

    def test_every_word_in_any_order_ignoring_case(self):
        self.assertEqual(sorted(self.texts("SUIT the")), ["Email the suit tailor", "Pack the navy suit"])
        self.assertEqual(self.texts("tie blue"), ["Pack a blue tie"])

    def test_results_say_which_list(self):
        found = {i["text"]: i["list_name"] for i in planner_todo.search_items("suit")}
        self.assertEqual(found, {"Pack the navy suit": "search pack", "Email the suit tailor": "search work"})

    def test_blank_finds_nothing_and_wildcards_are_text(self):
        self.assertEqual(self.texts("   "), [])
        self.assertEqual(self.texts("%"), ["100% done report_final"])
        self.assertEqual(self.texts("report_final"), ["100% done report_final"])
        self.assertEqual(self.texts("report_f_nal"), [])

    def test_open_items_come_before_done_ones(self):
        done = self.add(self.work, "Suit dry cleaning")["id"]
        planner_todo.patch_todo_item(done, planner_todo.TodoItemUpdateRequest(done=True))
        results = planner_todo.search_items("suit")
        self.assertEqual(results[-1]["text"], "Suit dry cleaning")
        self.assertTrue(results[-1]["done"])
