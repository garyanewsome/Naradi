import unittest
from unittest import mock

from app import auth


class LoginLimitTest(unittest.TestCase):
    def setUp(self):
        auth.clear_failed_logins()
        self.addCleanup(auth.clear_failed_logins)

    def test_waits_after_too_many_wrong_passwords_then_opens_again(self):
        with mock.patch.object(auth.time, "monotonic", return_value=1000.0):
            for _ in range(auth.LOGIN_TRIES):
                self.assertEqual(auth.login_wait(), 0)
                auth.record_failed_login()
            self.assertGreater(auth.login_wait(), 0)
        with mock.patch.object(auth.time, "monotonic", return_value=1000.0 + auth.LOGIN_WINDOW_SECONDS + 1):
            self.assertEqual(auth.login_wait(), 0)
