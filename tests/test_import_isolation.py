"""The app has to start when heavy optional packages aren't installed. A
missing openpyxl or numpy may only break the feature that needs it."""

import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

BLOCKED = '''
import sys
for name in ("openpyxl", "numpy"):
    sys.modules[name] = None  # makes `import name` raise ImportError
{body}
'''


def run(body: str) -> subprocess.CompletedProcess:
    # app.main mounts ./static, which only exists after a frontend build.
    with tempfile.TemporaryDirectory() as folder:
        (Path(folder) / "static").mkdir()
        return subprocess.run(
            [sys.executable, "-c", BLOCKED.format(body=body)],
            cwd=folder, env={"PYTHONPATH": str(ROOT), "PATH": "/usr/bin:/bin"},
            capture_output=True, text=True, timeout=120,
        )


class MissingPackageTests(unittest.TestCase):
    def test_main_imports_without_openpyxl_or_numpy(self):
        result = run("import app.main\nprint('imported')")
        self.assertEqual(result.returncode, 0, result.stderr[-1500:])
        self.assertIn("imported", result.stdout)

    def test_reading_a_sheet_says_what_is_missing(self):
        result = run(
            "from datetime import date\n"
            "from app import workout_sheet\n"
            "try:\n"
            "    workout_sheet.parse(b'x', date(2026, 1, 1))\n"
            "except ImportError as exc:\n"
            "    print('ImportError', exc.name)\n"
        )
        self.assertEqual(result.returncode, 0, result.stderr[-1500:])
        self.assertIn("ImportError openpyxl", result.stdout)

    def test_analysing_a_tone_says_what_is_missing(self):
        result = run(
            "from app import tone_analysis\n"
        )
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("numpy", result.stderr)


if __name__ == "__main__":
    unittest.main()
