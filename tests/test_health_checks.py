import json
import tempfile
import time
import unittest
from unittest import mock

import httpx

from app import health_checks


def _response(status: int, body: dict) -> httpx.Response:
    return httpx.Response(status, json=body)


class VaultKeeperCheckTest(unittest.TestCase):
    def run_check(self, *outcomes):
        with mock.patch.object(health_checks.httpx, "get", side_effect=list(outcomes)) as get, \
                mock.patch.object(health_checks.time, "sleep") as sleep:
            return health_checks._check_vault_keeper(), get, sleep

    def test_pass_asks_once(self):
        result, get, sleep = self.run_check(_response(200, {"status": "ok"}))
        self.assertTrue(result["ok"])
        self.assertEqual(get.call_count, 1)
        sleep.assert_not_called()

    def test_one_timeout_is_not_an_alert(self):
        result, get, sleep = self.run_check(httpx.ReadTimeout("slow"), _response(200, {"status": "ok"}))
        self.assertTrue(result["ok"])
        self.assertEqual(get.call_count, 2)
        sleep.assert_called_once_with(health_checks.VAULT_RETRY_DELAY)

    def test_two_timeouts_alert(self):
        result, get, _ = self.run_check(httpx.ReadTimeout("slow"), httpx.ReadTimeout("slow"))
        self.assertFalse(result["ok"])
        self.assertIn("ReadTimeout", result["text"])
        self.assertEqual(get.call_count, 2)

    def test_lasting_remote_error_alerts_with_its_reason(self):
        bad = {"detail": "Can't reach the vault remote: Permission denied"}
        result, get, _ = self.run_check(_response(502, bad), _response(502, bad))
        self.assertFalse(result["ok"])
        self.assertIn("Permission denied", result["text"])
        self.assertEqual(get.call_count, 2)


def _job(scheduled, succeeded, **extra):
    return {"name": "vault-sync", "suspended": False, "active": 0,
            "last_schedule_age_seconds": scheduled, "last_success_age_seconds": succeeded, **extra}


class HostCheckTest(unittest.TestCase):
    def run_check(self, status):
        with mock.patch.object(health_checks.httpx, "get") as get:
            get.return_value.json.return_value = status
            return health_checks._check_host()

    def test_healthy_host_is_quiet_about_old_failed_pods(self):
        status = {
            "k3s": {"cronjobs": [_job(600, 590)], "pods": [{"name": "old", "ok": False, "phase": "Failed"}]},
            "services": [{"name": "k3s", "state": "active"}],
            "docker": {"containers": [{"name": "kavita", "state": "running"}]},
            "disks": [{"mount": "/", "used": 1, "total": 10}],
        }
        self.assertTrue(self.run_check(status)["ok"])

    def test_lists_every_problem(self):
        status = {
            "k3s": {"cronjobs": [_job(3600, 7200)],
                    "pods": [{"name": "api", "ok": False, "phase": "Pending", "reason": "ErrImageNeverPull"}]},
            "services": [{"name": "ollama", "state": "failed"}],
            "docker": {"containers": [{"name": "kavita", "state": "exited"}]},
            "disks": [{"mount": "/mnt/storage", "used": 95, "total": 100}],
        }
        text = self.run_check(status)["text"]
        for part in ("vault-sync failed", "ErrImageNeverPull", "ollama is failed", "kavita is exited", "/mnt/storage"):
            self.assertIn(part, text)

    def test_closed_wolf_session_is_not_a_problem(self):
        status = {"docker": {"containers": [
            {"name": "WolfLutris_16aadd53", "state": "exited"},
            {"name": "Wolf-UI_5015", "state": "exited"},
        ]}}
        self.assertTrue(self.run_check(status)["ok"])

    def test_job_still_running_is_not_a_failure(self):
        self.assertEqual(health_checks._job_problems({"k3s": {"cronjobs": [_job(30, 3630, active=1)]}}), [])

    def test_job_that_stopped_being_scheduled(self):
        problems = health_checks._job_problems({"k3s": {"cronjobs": [_job(200000, 199990)]}})
        self.assertIn("hasn't run", problems[0])


class UnreadableSectionTest(unittest.TestCase):
    def test_a_section_that_could_not_be_read_is_a_problem(self):
        status = {"docker": {"error": "permission denied"}, "services": {"error": "boom"}}
        problems = "; ".join(health_checks._host_problems(status))
        self.assertIn("containers", problems)
        self.assertIn("services", problems)

    def test_drive_warnings_are_problems(self):
        problems = health_checks._host_problems({"smart_warnings": ["2026-12-24 /dev/nvme0: Health"]})
        self.assertIn("nvme0", problems[0])

    def test_unreadable_jobs_are_a_problem(self):
        status = {"k3s": {"pods": [], "cronjobs": [], "cronjobs_error": "no"}}
        self.assertIn("scheduled jobs", health_checks._job_problems(status)[0])


class AlertTest(unittest.TestCase):
    def test_sends_once_until_the_problem_changes(self):
        results = iter([{"ok": False, "text": "a"}, {"ok": False, "text": "a"}, {"ok": False, "text": "b"}])
        with mock.patch.object(health_checks, "CHECKS", {"x": lambda: next(results)}), \
                mock.patch.dict(health_checks._results, clear=True), \
                mock.patch.object(health_checks, "_send_alert") as send:
            for _ in range(3):
                health_checks.run_all()
        self.assertEqual([c.args[0] for c in send.call_args_list], ["a", "b"])


class DataBackupCheckTest(unittest.TestCase):
    def run_check(self, status):
        with tempfile.NamedTemporaryFile("w", suffix=".json") as f:
            json.dump(status, f)
            f.flush()
            with mock.patch.object(health_checks, "BACKUP_STATUS_FILE", f.name):
                return health_checks._check_data_backup()

    def test_recent_success(self):
        self.assertTrue(self.run_check({"finished_at": time.time(), "failed": []})["ok"])

    def test_failure_is_named(self):
        result = self.run_check({"finished_at": time.time(), "failed": ["Hindsight memory"]})
        self.assertIn("Hindsight memory", result["text"])

    def test_old_backup(self):
        self.assertFalse(self.run_check({"finished_at": time.time() - 200000, "failed": []})["ok"])

    def test_never_run(self):
        with mock.patch.object(health_checks, "BACKUP_STATUS_FILE", "/nonexistent/status.json"):
            self.assertIn("never run", health_checks._check_data_backup()["text"])


if __name__ == "__main__":
    unittest.main()
