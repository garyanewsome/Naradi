"""Setting an item's options at creation. Needs a throwaway Postgres, never the
real one:

    PLANNER_TEST_DB_URL=postgresql://... python -m unittest discover tests
"""

import os
import unittest

TEST_DB_URL = os.environ.get("PLANNER_TEST_DB_URL")
if TEST_DB_URL:
    os.environ["PLANNER_DB_URL"] = TEST_DB_URL

from app.planner import todo as planner_todo  # noqa: E402

from app.planner import core  # noqa: E402


@unittest.skipUnless(TEST_DB_URL, "PLANNER_TEST_DB_URL not set")
class TodoCreateTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from app.planner import core
        from app.planner import todo as planner_todo
        from app.planner import todo

        # Guards against app.config having been imported with the real URL.
        assert core.PLANNER_DB_URL == TEST_DB_URL
        cls.todo = todo
        core.init_planner_db()

    def setUp(self):
        self.list_id = planner_todo.create_todo_list("create test")["id"]

    def tearDown(self):
        planner_todo.delete_todo_list(self.list_id)

    def post(self, **fields):
        request = self.todo.TodoItemRequest(text="water plants", **fields)
        return self.todo.post_todo_item(self.list_id, request)

    def test_text_only(self):
        item = self.post()
        self.assertIsNone(item["due_date"])
        self.assertIsNone(item["recurrence_days"])
        self.assertIsNone(item["recurrence_weekdays"])

    def test_due_date_and_interval(self):
        item = self.post(due_date="2030-01-15", recurrence_days=7)
        self.assertEqual(item["due_date"].isoformat(), "2030-01-15")
        self.assertEqual(item["recurrence_days"], 7)
        [saved] = planner_todo.list_todo_items(self.list_id)
        self.assertEqual(saved["due_date"].isoformat(), "2030-01-15")

    def test_weekdays(self):
        self.assertEqual(self.post(recurrence_weekdays="1,3")["recurrence_weekdays"], "1,3")

    def test_empty_due_date_means_none(self):
        self.assertIsNone(self.post(due_date="")["due_date"])


if __name__ == "__main__":
    unittest.main()
