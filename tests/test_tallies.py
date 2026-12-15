import os
import unittest
import unittest.mock
from datetime import date, timedelta

TEST_DB_URL = os.environ.get("PLANNER_TEST_DB_URL")
if TEST_DB_URL:
    os.environ["PLANNER_DB_URL"] = TEST_DB_URL

from app.planner import core
from app.planner.trackers import tallies

TODAY = date(2026, 12, 9)  # a Wednesday


class PureTests(unittest.TestCase):
    def test_summary(self):
        counts = {TODAY: 3, TODAY - timedelta(days=1): 4, TODAY - timedelta(days=2): 2, TODAY - timedelta(days=3): 5}
        totals = tallies.summary(counts, TODAY)
        # Monday the 7th starts this week: 3 + 4 + 2 count, Sunday's 5 is last week.
        self.assertEqual((totals["today"], totals["this_week"], totals["last_week"], totals["all_time"]), (3, 9, 5, 14))
        self.assertEqual(totals["average_30"], 0.5)

    def test_series_fills_gaps_oldest_first(self):
        points = tallies.series({TODAY: 3, TODAY - timedelta(days=2): 4}, TODAY, 3)
        self.assertEqual([(p["date"], p["count"]) for p in points], [("2026-12-07", 4), ("2026-12-08", 0), ("2026-12-09", 3)])


@unittest.skipUnless(TEST_DB_URL, "needs PLANNER_TEST_DB_URL")
class DbTests(unittest.TestCase):
    def setUp(self):
        core.init_planner_db()
        with core._connect() as conn:
            conn.execute("DELETE FROM tallies")

    def tearDown(self):
        with core._connect() as conn:
            conn.execute("DELETE FROM tallies")

    def test_bump_floor_and_delete(self):
        tid = tallies.create("Coffee")
        self.assertEqual(tallies.bump(tid, 1), 1)
        self.assertEqual(tallies.bump(tid, 1), 2)
        self.assertEqual(tallies.bump(tid, -5), 0)
        self.assertEqual(tallies.bump(tid, -1), 0)
        with self.assertRaises(ValueError):
            tallies.bump(tid, 1, core._today() + timedelta(days=1))
        with self.assertRaises(ValueError):
            tallies.create("  coffee".replace("coffee", "Coffee"))
        self.assertIsNone(tallies.bump(tid + 999, 1))
        tallies.delete(tid)
        self.assertEqual(tallies.list_all(), [])

    def test_a_past_day_can_be_corrected(self):
        tid = tallies.create("Coffee")
        with unittest.mock.patch.object(core, "_today", return_value=TODAY):
            tallies.bump(tid, 1)
            two_days_ago = TODAY - timedelta(days=2)
            self.assertEqual(tallies.bump(tid, 1, two_days_ago), 1)
            self.assertEqual(tallies.bump(tid, 1, two_days_ago), 2)
            self.assertEqual(tallies.bump(tid, -1, two_days_ago), 1)  # a mistake taken back
            self.assertEqual(tallies.bump(tid, -3, two_days_ago), 0)  # never below zero
            [tally] = tallies.list_all()
            self.assertEqual(tally["totals"]["today"], 1)  # today untouched
            self.assertEqual([d["count"] for d in tally["last_7_days"]][-3:], [0, 0, 1])

    def test_groups(self):
        a = tallies.create("Tally A", "  Work   desk ")
        b = tallies.create("Tally B")
        groups = {t["name"]: t["group_name"] for t in tallies.list_all()}
        self.assertEqual(groups, {"Tally A": "Work desk", "Tally B": None})
        self.assertTrue(tallies.set_group(b, "Work desk"))
        self.assertTrue(tallies.set_group(a, "  "))
        groups = {t["name"]: t["group_name"] for t in tallies.list_all()}
        self.assertEqual(groups, {"Tally A": None, "Tally B": "Work desk"})
        self.assertFalse(tallies.set_group(b + 999, "x"))

    def test_patch_changes_only_what_is_sent(self):
        tid = tallies.create("Coffee", "Drinks")
        tallies.patch_tally(tid, tallies.TallyUpdateRequest(name="Espresso"))
        [t] = tallies.list_all()
        self.assertEqual((t["name"], t["group_name"]), ("Espresso", "Drinks"))
        tallies.patch_tally(tid, tallies.TallyUpdateRequest(group_name=None))
        [t] = tallies.list_all()
        self.assertEqual((t["name"], t["group_name"]), ("Espresso", None))


if __name__ == "__main__":
    unittest.main()
