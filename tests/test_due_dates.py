"""Due dates as people say them, and the chat tool that saves them."""

import os
import unittest
from datetime import date
from unittest import mock

TEST_DB_URL = os.environ.get("PLANNER_TEST_DB_URL")
if TEST_DB_URL:
    os.environ["PLANNER_DB_URL"] = TEST_DB_URL

from app import due_dates  # noqa: E402

WEDNESDAY = date(2026, 12, 9)


class ParseTests(unittest.TestCase):
    def test_how_people_say_it(self):
        for said, expected in (
            ("today", "2026-12-09"),
            ("Tomorrow", "2026-12-10"),
            ("day after tomorrow", "2026-12-11"),
            ("friday", "2026-12-11"),
            ("by Friday", "2026-12-11"),
            ("wednesday", "2026-12-09"),
            ("next wednesday", "2026-12-16"),
            ("next friday", "2026-12-11"),
            ("monday", "2026-12-14"),
            ("in 3 days", "2026-12-12"),
            ("in 2 weeks", "2026-12-23"),
            ("in 2 months", "2027-02-09"),
            ("next week", "2026-12-16"),
            ("2027-01-05", "2027-01-05"),
            ("dec 15", "2026-12-15"),
            ("December 15th", "2026-12-15"),
            ("15th of december", "2026-12-15"),
            ("on Jan 3", "2027-01-03"),
            ("Dec 9", "2026-12-09"),
            ("dec 15, 2027", "2027-12-15"),
        ):
            with self.subTest(said=said):
                self.assertEqual(due_dates.parse_due(said, WEDNESDAY).isoformat(), expected)

    def test_month_ends_do_not_overflow(self):
        self.assertEqual(due_dates.parse_due("in 1 month", date(2026, 1, 31)).isoformat(), "2026-02-28")

    def test_what_it_refuses(self):
        for said in ("", None, "sometime", "soon", "feb 30", "2020-01-01", "dec 15 2025", "blursday"):
            with self.subTest(said=said):
                with self.assertRaises(ValueError):
                    due_dates.parse_due(said, WEDNESDAY)


@unittest.skipUnless(TEST_DB_URL, "PLANNER_TEST_DB_URL not set")
class ToolTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from app.planner import core

        assert core.PLANNER_DB_URL == TEST_DB_URL
        core.init_planner_db()

    def setUp(self):
        from app.planner import core
        from app.planner import todo as planner_todo

        patcher = mock.patch.object(core, "_today", return_value=WEDNESDAY)
        patcher.start()
        self.addCleanup(patcher.stop)
        self.list = planner_todo.create_todo_list("due test")
        self.addCleanup(planner_todo.delete_todo_list, self.list["id"])
        self.todo = planner_todo

    def items(self):
        return self.todo.list_todo_items(self.list["id"])

    def test_the_day_is_saved_and_said_back(self):
        from app.tools import todo as tool

        reply = tool.add_todo_item("Renew registration", "due test", due="friday")
        self.assertTrue(reply.startswith("Added"))
        self.assertIn("due Friday December 11, 2026", reply)
        self.assertEqual(self.items()[0]["due_date"].isoformat(), "2026-12-11")

    def test_a_day_that_cannot_be_read_saves_nothing(self):
        from app.tools import todo as tool

        reply = tool.add_todo_item("Renew registration", "due test", due="sometime")
        self.assertTrue(reply.startswith("NOT ADDED"))
        self.assertEqual(self.items(), [])

    def test_no_day_stays_undated(self):
        from app.tools import todo as tool

        tool.add_todo_item("Milk", "due test")
        self.assertIsNone(self.items()[0]["due_date"])
