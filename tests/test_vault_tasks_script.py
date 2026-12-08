"""The cron job runs `python -m app.vault_tasks`, where anything defined below
the __main__ block doesn't exist yet when sync() is called. Importing the
module can't catch that, so run it the same way."""

import contextlib
import io
import runpy
import sys
import unittest
from unittest import mock

from app.planner import core


class RunsAsAScript(unittest.TestCase):
    def test_dry_run(self):
        response = mock.Mock()
        response.json.return_value = {"tasks": []}
        connect = mock.MagicMock()
        connect.return_value.__enter__.return_value.execute.return_value.fetchall.return_value = []
        out = io.StringIO()
        with mock.patch("httpx.get", return_value=response), mock.patch.object(core, "_connect", connect), \
                mock.patch.object(sys, "argv", ["vault_tasks", "--dry-run"]), \
                mock.patch.dict(sys.modules), contextlib.redirect_stdout(out):
            sys.modules.pop("app.vault_tasks", None)
            runpy.run_module("app.vault_tasks", run_name="__main__")
        self.assertIn("'scanned': 0", out.getvalue())
