"""The todo package keeps everything the old single todo.py offered, and the
small steps that update_todo_item is built from behave on their own."""

import unittest
from datetime import date
from unittest import mock

from app.planner import core, todo
from app.planner.todo import items, recurrence

# Everything callers, the planner_db facade and tests used from todo.py.
OLD_SURFACE = (
    "router init_tables TodoListRequest TodoListUpdateRequest TodoItemRequest TodoItemUpdateRequest "
    "list_todo_lists create_todo_list update_todo_list delete_todo_list find_todo_list_by_name "
    "get_or_create_todo_list list_all_open_todo_items find_open_todo_items_by_text list_todo_items "
    "create_todo_item update_todo_item list_agenda_items skip_todo_item delete_todo_item "
    "get_todo_lists post_todo_list patch_todo_list remove_todo_list get_todo_items post_todo_item "
    "patch_todo_item get_todo_agenda post_skip_todo_item remove_todo_item"
).split()


class SurfaceTests(unittest.TestCase):
    def test_old_names_still_importable(self):
        for name in OLD_SURFACE:
            with self.subTest(name=name):
                self.assertTrue(hasattr(todo, name))

    def test_handlers_are_not_the_data_functions(self):
        # skip_todo_item the handler once shadowed the data function and recursed.
        self.assertIsNot(todo.post_skip_todo_item, todo.skip_todo_item)
        self.assertIs(todo.skip_todo_item, recurrence.skip_todo_item)


class RecurrenceStepTests(unittest.TestCase):
    def test_setting_one_repeat_clears_the_other(self):
        self.assertEqual(items._exclusive_recurrence(3, None), (3, ""))
        self.assertEqual(items._exclusive_recurrence(None, "1,3"), (0, "1,3"))
        self.assertEqual(items._exclusive_recurrence(0, ""), (0, ""))  # clearing leaves both alone
        self.assertEqual(items._exclusive_recurrence(None, None), (None, None))

    def test_due_after_completion(self):
        with mock.patch.object(core, "_today", return_value=date(2026, 12, 7)):  # a Monday
            self.assertEqual(recurrence.due_after_completion(3, None), "2026-12-10")
            self.assertEqual(recurrence.due_after_completion(None, "1,3"), "2026-12-09")  # Mon/Wed -> Wed
            self.assertEqual(recurrence.due_after_completion(None, "1"), "2026-12-14")  # strictly after today
            self.assertIsNone(recurrence.due_after_completion(None, None))
            self.assertIsNone(recurrence.due_after_completion(0, ""))

    def test_changed_fields_follow_what_was_sent(self):
        fields, params = items._changed_fields("milk", None, "", 2.0, 0, None, None)
        self.assertEqual(fields, ["text = %s", "due_date = %s", "position = %s", "recurrence_days = %s"])
        self.assertEqual(params, ["milk", None, 2.0, None])
        self.assertEqual(items._changed_fields(None, None, None, None, None, None, None), ([], []))


if __name__ == "__main__":
    unittest.main()
