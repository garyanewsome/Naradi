"""Every route the app answers, checked against a saved list.

The planner refactor (docs/refactor-plan.md) moves routes between files. This
fails if one is lost, renamed or added by accident. When a route change is
intended, regenerate the list and commit it with the change:

    UPDATE_ROUTE_SNAPSHOT=1 python -m unittest tests.test_routes
"""

import contextlib
import os
import tempfile
import unittest
from pathlib import Path

SNAPSHOT = Path(__file__).with_name("route_snapshot.txt")
METHODS = ("get", "post", "put", "patch", "delete")


@contextlib.contextmanager
def static_folder():
    """app.main mounts ./static, which only exists after a frontend build."""
    if Path("static").is_dir():
        yield
        return
    here = os.getcwd()
    with tempfile.TemporaryDirectory() as folder:
        os.makedirs(Path(folder) / "static")
        os.chdir(folder)
        try:
            yield
        finally:
            os.chdir(here)


def current_routes() -> list[str]:
    with static_folder():
        from app import main
    spec = main.app.openapi()
    return sorted(f"{method.upper()} {path}" for path, ops in spec["paths"].items() for method in ops if method in METHODS)


class RouteSnapshotTests(unittest.TestCase):
    def test_routes_match_the_snapshot(self):
        routes = current_routes()
        if os.environ.get("UPDATE_ROUTE_SNAPSHOT"):
            SNAPSHOT.write_text("\n".join(routes) + "\n")
        expected = SNAPSHOT.read_text().split()
        expected = [f"{method} {path}" for method, path in zip(expected[::2], expected[1::2])]
        self.assertEqual(
            routes,
            expected,
            "Routes changed. If that's intended, run with UPDATE_ROUTE_SNAPSHOT=1 and commit tests/route_snapshot.txt.",
        )

    def test_no_route_is_listed_twice(self):
        routes = current_routes()
        self.assertEqual(len(routes), len(set(routes)))


if __name__ == "__main__":
    unittest.main()
