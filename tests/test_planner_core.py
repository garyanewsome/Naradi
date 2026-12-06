import os
import unittest
from datetime import date
from unittest import mock

TEST_DB_URL = os.environ.get("PLANNER_TEST_DB_URL")
if TEST_DB_URL:
    os.environ["PLANNER_DB_URL"] = TEST_DB_URL

from app import planner_db
from app.planner import core, notes, settings, sketches, tasks, todo, trackers


class PureTests(unittest.TestCase):
    def test_planner_db_still_offers_what_moved(self):
        # Callers keep using planner_db.xxx while the split happens.
        self.assertIs(planner_db._connect, core._connect)
        self.assertIs(planner_db.init_planner_db, core.init_planner_db)
        self.assertIs(planner_db.get_setting, settings.get_setting)
        self.assertIs(planner_db.set_setting, settings.set_setting)

    def test_planner_db_today_follows_core(self):
        with mock.patch.object(core, "_today", return_value=date(2026, 1, 2)):
            self.assertEqual(planner_db._today(), date(2026, 1, 2))

    def test_everything_that_uses_planner_db_still_finds_it(self):
        # The scheduled recap broke after a refactor moved planner_db._TZ and
        # nothing noticed. Every `planner_db.<name>` anywhere must exist.
        import ast
        import pathlib

        root = pathlib.Path(__file__).resolve().parent.parent
        missing = {}
        for path in [*root.glob("app/**/*.py"), *root.glob("tests/*.py")]:
            for node in ast.walk(ast.parse(path.read_text())):
                if isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name) and node.value.id == "planner_db":
                    if not hasattr(planner_db, node.attr):
                        missing.setdefault(node.attr, set()).add(str(path.relative_to(root)))
        self.assertEqual(missing, {})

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
        # The not-yet-moved tables come first; moved features follow, and
        # note_vault_exports (in notes) points at notes, so each owns both.
        steps = core.table_setup_steps()
        self.assertEqual(
            steps,
            [planner_db._init_remaining_tables, settings.init_tables, notes.init_tables, sketches.init_tables, trackers.init_tables, tasks.init_tables, todo.init_tables],
        )


@unittest.skipUnless(TEST_DB_URL, "PLANNER_TEST_DB_URL not set")
class SettingsTests(unittest.TestCase):
    KEY = "test_planner_core_key"

    def setUp(self):
        planner_db.init_planner_db()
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
        self.assertIs(planner_db.get_setting(self.KEY, True), False)

    def test_init_is_safe_to_repeat(self):
        settings.set_setting(self.KEY, "kept")
        planner_db.init_planner_db()
        self.assertEqual(settings.get_setting(self.KEY), "kept")


if __name__ == "__main__":
    unittest.main()
