import os
import unittest

TEST_DB_URL = os.environ.get("PLANNER_TEST_DB_URL")
if TEST_DB_URL:
    os.environ["PLANNER_DB_URL"] = TEST_DB_URL

from app.planner import core
from app.planner.trackers import habits as planner_habits


@unittest.skipUnless(TEST_DB_URL, "PLANNER_TEST_DB_URL not set")
class HabitOrderTests(unittest.TestCase):
    def setUp(self):
        core.init_planner_db()
        with core._connect() as conn:
            conn.execute("DELETE FROM habits")

    def names(self):
        return [h["name"] for h in planner_habits.list_habits_with_streaks()]

    def test_never_ordered_habits_sort_by_name(self):
        for name in ("Walk", "Floss", "Read"):
            planner_habits.get_or_create_habit(name)
        self.assertEqual(self.names(), ["Floss", "Read", "Walk"])

    def test_saved_order_wins_and_new_habits_go_last(self):
        ids = {name: planner_habits.get_or_create_habit(name)["id"] for name in ("Walk", "Floss", "Read")}
        planner_habits.set_habit_order([ids["Walk"], ids["Read"], ids["Floss"]])
        self.assertEqual(self.names(), ["Walk", "Read", "Floss"])
        planner_habits.get_or_create_habit("Aardvark")
        self.assertEqual(self.names(), ["Walk", "Read", "Floss", "Aardvark"])

    def test_unknown_ids_are_ignored(self):
        habit = planner_habits.get_or_create_habit("Read")
        planner_habits.set_habit_order([99999, habit["id"]])
        self.assertEqual(self.names(), ["Read"])


if __name__ == "__main__":
    unittest.main()
