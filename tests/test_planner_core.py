import os
import unittest
from datetime import date
from unittest import mock

TEST_DB_URL = os.environ.get("PLANNER_TEST_DB_URL")
if TEST_DB_URL:
    os.environ["PLANNER_DB_URL"] = TEST_DB_URL

from app.planner import core, notes, settings, sketches, tasks, todo, trackers


class PureTests(unittest.TestCase):
    def test_today_follows_core(self):
        with mock.patch.object(core, "_today", return_value=date(2026, 1, 2)):
            self.assertEqual(core._today(), date(2026, 1, 2))

    def test_the_old_facade_is_gone(self):
        import importlib.util

        self.assertIsNone(importlib.util.find_spec("app.planner_db"))

    def test_every_planner_module_reference_exists(self):
        # The scheduled recap once broke after a refactor moved core._TZ and
        # nothing noticed. Every `core.<name>`, `planner_notes.<name>` and so
        # on anywhere in the code or tests must be a real attribute.
        import ast
        import pathlib

        from app.planner.trackers import habits

        modules = {
            "core": core, "planner_settings": settings, "planner_notes": notes, "planner_sketches": sketches,
            "planner_tasks": tasks, "planner_todo": todo, "planner_habits": habits,
        }
        root = pathlib.Path(__file__).resolve().parent.parent
        missing = {}
        for path in [*root.glob("app/**/*.py"), *root.glob("tests/*.py")]:
            for node in ast.walk(ast.parse(path.read_text())):
                if isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name) and node.value.id in modules:
                    if not hasattr(modules[node.value.id], node.attr):
                        missing.setdefault(f"{node.value.id}.{node.attr}", set()).add(str(path.relative_to(root)))
        self.assertEqual(missing, {})

    def test_nothing_imports_the_old_facade(self):
        import pathlib

        root = pathlib.Path(__file__).resolve().parent.parent
        offenders = []
        for path in [*root.glob("app/**/*.py"), *root.glob("tests/*.py")]:
            if path.name == "test_planner_core.py":
                continue
            text = path.read_text()
            if "import planner_db" in text or "app.planner_db" in text:
                offenders.append(str(path.relative_to(root)))
        self.assertEqual(offenders, [])

    def test_today_is_a_date(self):
        self.assertIsInstance(core._today(), date)

    def test_connect_uses_the_url_in_core(self):
        with mock.patch.object(core, "PLANNER_DB_URL", "postgresql://elsewhere/db"), mock.patch.object(core.psycopg, "connect") as connect:
            with core._connect():
                pass
        self.assertEqual(connect.call_args.args[0], "postgresql://elsewhere/db")
        connect.return_value.commit.assert_called_once()
        connect.return_value.close.assert_called_once()

    def test_setup_steps_run_in_a_fixed_order(self):
        # Foreign keys decide the order: lift_sets and activities point at
        # workouts and workout_pastes, chore_logs at chores, note_vault_exports
        # at notes.
        from app import (
            activities, chores, daily_import, daily_log, entertainment, recap, vault_tasks, workout_import, workouts,
        )

        self.assertEqual(
            core.table_setup_steps(),
            [
                daily_log.init_tables, daily_import.init_tables, workout_import.init_tables, vault_tasks.init_tables,
                workouts.init_tables, activities.init_tables, chores.init_tables, recap.init_tables,
                entertainment.init_tables, settings.init_tables, notes.init_tables, sketches.init_tables,
                trackers.init_tables, tasks.init_tables, todo.init_tables,
            ],
        )


@unittest.skipUnless(TEST_DB_URL, "PLANNER_TEST_DB_URL not set")
class SettingsTests(unittest.TestCase):
    KEY = "test_planner_core_key"

    def setUp(self):
        core.init_planner_db()
        self.addCleanup(self.clear)
        self.clear()

    def clear(self):
        with core._connect() as conn:
            conn.execute("DELETE FROM app_settings WHERE key = %s", (self.KEY,))

    def test_missing_key_gives_the_default(self):
        self.assertIsNone(settings.get_setting(self.KEY))
        self.assertEqual(settings.get_setting(self.KEY, "fallback"), "fallback")

    def test_set_then_get_then_replace(self):
        settings.set_setting(self.KEY, {"a": [1, 2]})
        self.assertEqual(settings.get_setting(self.KEY), {"a": [1, 2]})
        settings.set_setting(self.KEY, False)
        self.assertIs(settings.get_setting(self.KEY, True), False)

    def test_init_is_safe_to_repeat(self):
        settings.set_setting(self.KEY, "kept")
        core.init_planner_db()
        self.assertEqual(settings.get_setting(self.KEY), "kept")


if __name__ == "__main__":
    unittest.main()
