import unittest
from datetime import datetime

from app import recap
from app.config import APP_TIMEZONE


class RecapClockTests(unittest.TestCase):
    def test_now_is_in_the_app_timezone(self):
        # The scheduler asks this every ten minutes; it crashed once after a refactor.
        now = recap._now()
        self.assertIsInstance(now, datetime)
        self.assertEqual(str(now.tzinfo), APP_TIMEZONE)


if __name__ == "__main__":
    unittest.main()
