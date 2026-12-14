import os
import unittest
from datetime import date, datetime, timedelta
from unittest import mock
from zoneinfo import ZoneInfo

TEST_DB_URL = os.environ.get("PLANNER_TEST_DB_URL")
if TEST_DB_URL:
    os.environ["PLANNER_DB_URL"] = TEST_DB_URL

from app.planner import core  # noqa: E402
from tests.fake_otrera import FakeOtrera  # noqa: E402

from app import recap

EASTERN = ZoneInfo("America/New_York")
SUNDAY = date(2026, 11, 15)  # recap weeks run Sunday to Saturday
TODAY = date(2026, 11, 26)
TABLES = ("recaps", "tasks", "todo_completions", "todo_lists", "habits", "chores", "lift_sets",
          "exercise_aliases")


def at(day, hour=12):
    return datetime(day.year, day.month, day.day, hour, tzinfo=EASTERN)


class ScheduleTests(unittest.TestCase):
    def test_due_week(self):
        for now, expected in (
            (at(date(2026, 11, 21), 23), date(2026, 11, 8)),  # Saturday evening, not yet
            (at(date(2026, 11, 22), 2), date(2026, 11, 8)),  # Sunday before 3am
            (at(date(2026, 11, 22), 3), SUNDAY),  # ready for Sunday morning
            (at(date(2026, 11, 22), 20), SUNDAY),
            (at(date(2026, 11, 23), 0), SUNDAY),
            (at(date(2026, 11, 28), 23), SUNDAY),  # Saturday
            (at(date(2026, 11, 29), 2), SUNDAY),
            (at(date(2026, 11, 29), 3), date(2026, 11, 22)),
        ):
            with self.subTest(now=now):
                self.assertEqual(recap.due_week(now), expected)


class SummaryCheckTests(unittest.TestCase):
    SOURCE = "2 gym days, 12,700 lb lifted. Stretch: 5 of 7 days. Walk: 1.5 mi"

    def test_keeps_numbers_from_the_facts(self):
        for text in ("You lifted 12700 lb over two gym days.", "Stretch 5 of seven; 1.5 miles walked.",
                     "A good week, and a big one."):
            with self.subTest(text=text):
                self.assertIsNotNone(recap.check_summary(text, self.SOURCE))

    def test_drops_invented_numbers_and_junk(self):
        for text in ("You lifted 13,000 lb.", "That's 71% of days.", "You went three times.", "", "# Heading",
                     "x" * 800):
            with self.subTest(text=text[:30]):
                self.assertIsNone(recap.check_summary(text, self.SOURCE))

    def test_strips_thinking(self):
        self.assertEqual(recap.check_summary("<think>99</think> Nice week.", self.SOURCE), "Nice week.")


@unittest.skipUnless(TEST_DB_URL, "PLANNER_TEST_DB_URL not set")
class RecapTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from fastapi import FastAPI
        from fastapi.testclient import TestClient

        from app.planner import core

        assert core.PLANNER_DB_URL == TEST_DB_URL
        core.init_planner_db()
        app = FastAPI()
        app.include_router(recap.router)
        cls.client = TestClient(app)

    def setUp(self):
        self.wipe()
        for target, value in (
            (core, ("_today", TODAY)),
            (recap, ("summarize", "A steady week.")),
            (recap.dev_work, ("fetch", [])),
        ):
            patcher = mock.patch.object(target, value[0], return_value=value[1])
            patcher.start()
            self.addCleanup(patcher.stop)
        self.otrera = FakeOtrera(self)

    def tearDown(self):
        self.wipe()

    def wipe(self):
        with core._connect() as conn:
            for table in TABLES:
                conn.execute(f"DELETE FROM {table}")

    def sql(self, query, *params):
        with core._connect() as conn:
            cursor = conn.execute(query, params)
            return cursor.fetchone() if cursor.description else None

    def seed(self):
        done = "INSERT INTO tasks (title, quadrant, status, completed_at) VALUES (%s, 'do', 'done', %s)"
        self.sql(done, "Mix the single", at(date(2026, 11, 21), 23))
        self.sql(done, "Too late", at(date(2026, 11, 22), 1))
        self.sql("INSERT INTO tasks (title, quadrant, due_date) VALUES ('Invoice', 'do', '2026-11-20')")
        self.sql("INSERT INTO tasks (title, quadrant, due_date) VALUES ('Restring', 'next', '2026-11-25')")
        self.sql(
            "INSERT INTO todo_completions (item_id, item_text, list_name, completed_at) VALUES (1, 'Milk', 'Shop', %s)",
            at(SUNDAY),
        )
        habit = self.sql("INSERT INTO habits (name) VALUES ('Stretch') RETURNING id")["id"]
        slipped = self.sql("INSERT INTO habits (name) VALUES ('Guitar') RETURNING id")["id"]
        log = "INSERT INTO habit_logs (habit_id, logged_date) VALUES (%s, %s)"
        for offset in (0, 1, 2, -3):
            self.sql(log, habit, SUNDAY + timedelta(days=offset))
        self.sql(log, slipped, SUNDAY - timedelta(days=2))
        lift = ("INSERT INTO lift_sets (workout_date, position, exercise, weight, weight_unit, reps) "
                "VALUES (%s, %s, %s, %s, 'lb', %s)")
        self.sql(lift, SUNDAY - timedelta(days=7), 1, "Squat", 100, 5)
        self.sql(lift, SUNDAY - timedelta(days=7), 2, "Bench", 150, 5)
        self.sql(lift, SUNDAY, 1, "Squat", 110, 5)
        self.sql(lift, SUNDAY, 2, "Bench", 150, 5)  # a tie is not a new best
        self.sql(lift, SUNDAY, 3, "Curl", 30, 10)  # first time is not a record
        chore = self.sql("INSERT INTO chores (name, every_days) VALUES ('Air filter', 5) RETURNING id")["id"]
        self.sql("INSERT INTO chore_logs (chore_id, done_date) VALUES (%s, %s)", chore, SUNDAY)
        self.otrera.add(SUNDAY, "Walk", distance=1.5, seconds=1800)

    def test_facts(self):
        from app import recap_facts

        self.seed()
        facts = recap_facts.week_facts(SUNDAY)
        self.assertEqual(facts["tasks_done"], ["Mix the single"])
        self.assertEqual(facts["todos_done"], [{"text": "Milk", "list": "Shop"}])
        habits = {h["name"]: (h["days"], h["previous"]) for h in facts["habits"]}
        self.assertEqual(habits, {"Guitar": (0, 1), "Stretch": (3, 1)})
        self.assertEqual((facts["volume"], facts["previous_volume"]), (1600, 1250))
        self.assertEqual([b["exercise"] for b in facts["new_bests"]], ["Squat"])
        self.assertEqual(facts["activities"], [{"name": "Walk", "count": 1, "minutes": 30, "miles": 1.5}])
        self.assertEqual([t["title"] for t in facts["slipping"]["tasks"]], ["Invoice", "Restring"])
        self.assertEqual(facts["slipping"]["habits"], ["Guitar"])
        self.assertEqual(facts["slipping"]["chores"], ["Air filter"])
        self.assertEqual([u["title"] for u in facts["upcoming"]], ["Restring"])
        text = recap.render(facts, "A steady week.")
        for expected in ("Week of Sun Nov 15 to Sat Nov 21", "A steady week.", "1,600 lb lifted",
                         "New best, Squat: 110 lb × 5 (was 100 lb × 5)", "Stretch: 3 of 7 days"):
            self.assertIn(expected, text)

    def test_an_unreachable_otrera_is_said(self):
        from app import recap_facts

        self.seed()
        self.otrera.problem = "Activities can't be shown: Otrera couldn't be reached"
        facts = recap_facts.week_facts(SUNDAY)
        self.assertEqual((facts["activities"], facts["activities_error"]), ([], self.otrera.problem))
        self.assertIn(f"- {self.otrera.problem}.", recap.render(facts, None))

    def test_todos_are_grouped_by_list_and_folded(self):
        facts = {
            "tasks_done": [], "habits": [], "gym": [], "previous_volume": 0, "new_bests": [], "activities": [],
            "chores_done": [], "upcoming": [], "daily": None,
            "todos_done": [{"text": "Suit", "list": "Pack List"}, {"text": "Tie", "list": "Pack List"},
                           {"text": "Milk", "list": "Shop"}],
            "slipping": {"tasks": [], "chores": [], "habits": [],
                         "todos": [{"text": "Call", "list": "Work", "date": "2026-11-20"}]},
        }
        text = recap.body(facts)
        self.assertIn("> [!todo]- Pack List: 2 done\n> - Suit\n> - Tie", text)
        self.assertIn("> [!todo]- Shop: 1 done\n> - Milk", text)
        self.assertIn("> [!todo]- Work: 1 overdue\n> - Call (due", text)
        self.assertNotIn("- Todo: ", text)

    def test_built_section_and_order(self):
        facts = {
            "tasks_done": ["Ship it"], "habits": [], "gym": [], "previous_volume": 0, "new_bests": [],
            "activities": [], "chores_done": [], "upcoming": [], "daily": None,
            "todos_done": [{"text": "Milk", "list": "Shop"}],
            "slipping": {"tasks": [], "chores": [], "habits": [], "todos": [{"text": "Call", "list": "W", "date": "2026-11-20"}]},
            "dev_work": [
                {"date": "2026-11-16", "kind": "dev", "title": "Fitness page", "detail": "Three tabs."},
                {"date": "2026-11-17", "kind": "overnight", "title": "Plugin release", "detail": ""},
            ],
        }
        text = recap.body(facts)
        self.assertIn("- Mon Nov 16: Fitness page. Three tabs.", text)
        self.assertIn("- Tue Nov 17 (overnight): Plugin release", text)
        order = [text.index(f"## {name}") for name in ("Done", "Built", "Todos done", "Slipping")]
        self.assertEqual(order, sorted(order))

    def test_generate_keeps_the_dev_work_in_the_facts(self):
        entry = {"date": "2026-11-16", "kind": "dev", "title": "Fitness page", "detail": ""}
        with mock.patch.object(recap.dev_work, "fetch", return_value=[entry]):
            stored = recap.generate(SUNDAY)
        self.assertEqual(stored["facts"]["dev_work"], [entry])
        self.assertIn("Fitness page", stored["markdown"])

    def test_empty_week_renders(self):
        from app import recap_facts

        self.assertIn("0 board tasks and 0 todos finished.", recap.render(recap_facts.week_facts(SUNDAY), None))

    def vault(self, status=200, path="01 Naradi/Weekly Recaps/Week of 2026-11-15.md"):
        response = mock.Mock(status_code=status)
        response.json.return_value = {"note_path": path, "detail": "Daily write limit reached"}
        return mock.patch.object(recap.httpx, "post", return_value=response)

    def test_scheduled_run_writes_the_vault_once(self):
        with self.vault() as post:
            recap.run_scheduled(at(date(2026, 11, 22), 20))
            recap.run_scheduled(at(date(2026, 11, 23), 9))
        self.assertEqual(post.call_count, 1)
        self.assertEqual(post.call_args.kwargs["json"]["filename"], "Week of 2026-11-15.md")
        stored = self.client.get("/recaps/latest").json()["recap"]
        self.assertEqual((stored["week_start"], stored["vault_stale"]), ("2026-11-15", False))

    def test_failed_vault_write_is_retried(self):
        with self.vault(status=403):
            recap.run_scheduled(at(date(2026, 11, 23)))
        self.assertIn("limit", recap.latest()["vault_error"])
        with self.vault() as post:
            recap.run_scheduled(at(date(2026, 11, 23)))
        self.assertEqual(post.call_count, 1)
        self.assertIsNone(recap.latest()["vault_error"])

    def test_update_marks_the_vault_copy_stale(self):
        with self.vault() as post:
            recap.run_scheduled(at(date(2026, 11, 23)))
            self.seed()
            body = self.client.post("/recaps/2026-11-15").json()["recap"]
            self.assertEqual(post.call_count, 1)  # updating never writes by itself
        self.assertTrue(body["vault_stale"])
        self.assertIn("Mix the single", body["markdown"])
        with self.vault():
            saved = self.client.post("/recaps/2026-11-15/vault").json()["recap"]
        self.assertFalse(saved["vault_stale"])

    def test_bad_requests(self):
        self.assertEqual(self.client.post("/recaps/2026-11-17").status_code, 400)
        self.assertEqual(self.client.post("/recaps/2026-12-06").status_code, 400)
        self.assertEqual(self.client.post("/recaps/2026-11-08/vault").status_code, 404)
        self.assertIsNone(self.client.get("/recaps/latest").json()["recap"])


if __name__ == "__main__":
    unittest.main()
