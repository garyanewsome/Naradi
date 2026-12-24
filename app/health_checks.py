"""Checks that a service is *working*, not just *answering*.

system_status._probes() asks each service "are you up?", and that is not
enough: Hindsight reported `healthy` for nine days while every call that
needed its LLM returned 404, because its configured model had been removed
from Ollama. The checks here exercise the failing path itself:

- every model Naradi is configured to use is actually installed in Ollama;
- vault-keeper can reach the vault's git remote with its deploy key;
- Hindsight can run its own fact extraction end to end. This uses its
  dry-run-extract endpoint, which calls the LLM but stores nothing;
- on the host (through the status service): scheduled jobs are succeeding,
  nothing is down and no disk is nearly full;
- the data backup (scripts/backup-data.py) ran and succeeded.

The extraction check takes ~15s and loads a model, so it runs on a timer in
a background thread and callers read the last result.
"""

import json
import logging
import os
import threading
import time

import httpx

from app.config import (
    ALERT_URL,
    AUDIO_MODEL,
    CHAT_MODEL,
    DB_PATH,
    HEALTH_PING_URL,
    HINDSIGHT_BANK_ID,
    HINDSIGHT_URL,
    OLLAMA_HOST,
    SYSTEM_STATUS_URL,
    VAULT_KEEPER_URL,
)

logger = logging.getLogger("naradi")

INTERVAL_SECONDS = 30 * 60
EXTRACT_TIMEOUT = 120.0
VAULT_RETRY_DELAY = 30.0
DAY = 24 * 3600
# Every scheduled job here runs at least daily.
JOB_OVERDUE_SECONDS = DAY + 2 * 3600
# How long a job may take before "started but not succeeded" counts as failed.
JOB_GRACE_SECONDS = 15 * 60
BACKUP_STATUS_FILE = os.path.join(os.path.dirname(DB_PATH) or ".", "backup-status.json")
DISK_FULL_FRACTION = 0.9
# Wolf makes a throwaway container per game session; a stopped one just means it
# was closed. SystemView.jsx has the same rule.
WOLF_SESSION_PREFIXES = ("WolfLutris_", "Wolf-UI_")
CANARY_TEXT = "Gary decided on 2026-01-15 to use CMake for the build system."

_lock = threading.Lock()
_results: dict[str, dict] = {}
_started_at = time.time()


def _check_models() -> dict:
    try:
        resp = httpx.get(f"{OLLAMA_HOST}/api/tags", timeout=5.0)
        resp.raise_for_status()
        installed = {m["name"] for m in resp.json().get("models", [])}
    except Exception as exc:
        return {"ok": False, "text": f"Can't list Ollama's models ({type(exc).__name__})"}
    wanted = {"chat": CHAT_MODEL, "audio": AUDIO_MODEL}
    missing = sorted({m for m in wanted.values() if m not in installed})
    if missing:
        return {"ok": False, "text": f"Naradi is set to use {', '.join(missing)}, which Ollama doesn't have"}
    return {"ok": True, "text": "Configured models are installed"}


def _check_hindsight_extraction() -> dict:
    url = f"{HINDSIGHT_URL}/v1/default/banks/{HINDSIGHT_BANK_ID}/memories/dry-run-extract"
    try:
        resp = httpx.post(url, json={"content": CANARY_TEXT}, timeout=EXTRACT_TIMEOUT)
    except Exception as exc:
        return {"ok": False, "text": f"Hindsight memory extraction didn't respond ({type(exc).__name__})"}
    if resp.status_code != 200:
        detail = resp.text[:160].replace("\n", " ")
        return {"ok": False, "text": f"Hindsight can't extract memories (HTTP {resp.status_code}: {detail})"}
    if not resp.json().get("facts"):
        return {"ok": False, "text": "Hindsight's model returned no facts for a test sentence"}
    return {"ok": True, "text": "Hindsight extraction works"}


def _ask_vault_keeper() -> dict:
    # /health only says vault-keeper is up. /health/deep asks the vault's git
    # remote with the same deploy key a write uses, so a revoked key or a
    # broken network shows here instead of as every note save failing.
    try:
        resp = httpx.get(f"{VAULT_KEEPER_URL}/health/deep", timeout=20.0)
    except Exception as exc:
        return {"ok": False, "text": f"vault-keeper didn't respond ({type(exc).__name__})"}
    if resp.status_code != 200:
        try:
            detail = resp.json().get("detail", "")
        except ValueError:
            detail = resp.text
        return {"ok": False, "text": f"vault-keeper can't reach the vault on GitHub (HTTP {resp.status_code}: {str(detail)[:160]})"}
    return {"ok": True, "text": "vault-keeper can reach the vault"}


def _check_vault_keeper() -> dict:
    # One slow trip to GitHub on a jittery network is not worth an alert that
    # stays up until the next run, so a failure has to happen twice.
    result = _ask_vault_keeper()
    if result["ok"]:
        return result
    logger.info("vault-keeper check failed, trying once more: %s", result["text"])
    time.sleep(VAULT_RETRY_DELAY)
    return _ask_vault_keeper()


def _job_problems(status: dict) -> list[str]:
    k3s = status.get("k3s") or {}
    if k3s.get("error"):
        return [f"can't read the cluster ({k3s['error']})"]
    if k3s.get("cronjobs_error"):
        return [f"can't read the scheduled jobs ({k3s['cronjobs_error']})"]
    problems = []
    for job in k3s.get("cronjobs", []):
        scheduled, succeeded = job.get("last_schedule_age_seconds"), job.get("last_success_age_seconds")
        if job.get("suspended") or scheduled is None:
            continue
        if scheduled > JOB_OVERDUE_SECONDS:
            problems.append(f"{job['name']} hasn't run for over a day")
        elif (scheduled > JOB_GRACE_SECONDS or not job.get("active")) and (
            succeeded is None or succeeded - scheduled > JOB_GRACE_SECONDS
        ):
            problems.append(f"{job['name']} failed on its last run")
    return problems


def _host_problems(status: dict) -> list[str]:
    problems = []
    # Failed pods are left over from past job runs; the jobs check covers those.
    for pod in (status.get("k3s") or {}).get("pods", []):
        if not pod["ok"] and pod["phase"] != "Failed":
            problems.append(f"pod {pod['name']} is {pod.get('reason') or pod['phase']}")
    # A section the status service couldn't read comes back as {"error": ...};
    # that is not the same as nothing being wrong.
    for section, what in (("services", "services"), ("docker", "containers"), ("disks", "disks")):
        value = status.get(section)
        if isinstance(value, dict) and value.get("error"):
            problems.append(f"can't check the {what} ({value['error']})")
    services = status.get("services")
    for unit in services if isinstance(services, list) else []:
        if unit.get("state") != "active":
            problems.append(f"service {unit['name']} is {unit.get('state')}")
    for c in (status.get("docker") or {}).get("containers", []):
        if c["state"] == "exited" and c["name"].startswith(WOLF_SESSION_PREFIXES):
            continue
        if c["state"] != "running" or c.get("unhealthy"):
            problems.append(f"container {c['name']} is {'unhealthy' if c.get('unhealthy') else c['state']}")
    warnings = status.get("smart_warnings")
    for warning in warnings if isinstance(warnings, list) else []:
        problems.append(f"drive warning: {warning}")
    disks = status.get("disks")
    for disk in disks if isinstance(disks, list) else []:
        if disk["used"] >= DISK_FULL_FRACTION * disk["total"]:
            problems.append(f"disk {disk['mount']} is over {round(DISK_FULL_FRACTION * 100)}% full")
    return problems


def _check_host() -> dict:
    try:
        resp = httpx.get(f"{SYSTEM_STATUS_URL}/status", timeout=20.0)
        resp.raise_for_status()
        status = resp.json()
    except Exception as exc:
        return {"ok": False, "text": f"Homelab status service didn't respond ({type(exc).__name__})"}
    problems = _job_problems(status) + _host_problems(status)
    if problems:
        return {"ok": False, "text": "Homelab: " + "; ".join(problems)}
    return {"ok": True, "text": "Jobs, services and disks are fine"}


def _check_data_backup() -> dict:
    try:
        with open(BACKUP_STATUS_FILE) as f:
            status = json.load(f)
        age = time.time() - status["finished_at"]
        failed = status["failed"]
    except FileNotFoundError:
        return {"ok": False, "text": "The Naradi and Hindsight backup has never run"}
    except (OSError, ValueError, KeyError, TypeError) as exc:
        return {"ok": False, "text": f"Can't read the backup status ({type(exc).__name__})"}
    if failed:
        return {"ok": False, "text": f"Last night's backup failed for: {', '.join(failed)}"}
    if age > JOB_OVERDUE_SECONDS:
        return {"ok": False, "text": "The Naradi and Hindsight backup hasn't run for over a day"}
    return {"ok": True, "text": "Data backup is current"}


CHECKS = {
    "models": _check_models,
    "vault_keeper": _check_vault_keeper,
    "hindsight_extraction": _check_hindsight_extraction,
    "host": _check_host,
    "data_backup": _check_data_backup,
}


def _send_alert(text: str) -> None:
    """Pushes a new problem out of the app, if ALERT_URL is set. The body is
    plain text, which ntfy and most webhook receivers accept."""
    if not ALERT_URL:
        return
    try:
        httpx.post(ALERT_URL, content=f"Naradi: {text}".encode(), timeout=10.0).raise_for_status()
    except Exception as exc:
        logger.warning("couldn't send an alert (%s)", type(exc).__name__)


def _ping() -> None:
    """Tells an outside watcher this machine is still running, if
    HEALTH_PING_URL is set. The watcher raises the alarm when pings stop."""
    if not HEALTH_PING_URL:
        return
    try:
        httpx.get(HEALTH_PING_URL, timeout=10.0).raise_for_status()
    except Exception as exc:
        logger.warning("health ping failed (%s)", type(exc).__name__)


def run_all() -> None:
    for name, fn in CHECKS.items():
        try:
            result = fn()
        except Exception as exc:  # a check must never kill the thread
            logger.exception("health check %s crashed", name)
            result = {"ok": False, "text": f"Check {name} crashed ({type(exc).__name__})"}
        result["checked_at"] = int(time.time())
        with _lock:
            previous = _results.get(name)
            _results[name] = result
        if not result["ok"]:
            logger.warning("health check %s failed: %s", name, result["text"])
            # Only when it starts failing or the reason changes, not every run.
            if previous is None or previous["ok"] or previous["text"] != result["text"]:
                _send_alert(result["text"])
    _ping()


def _loop() -> None:
    while True:
        run_all()
        time.sleep(INTERVAL_SECONDS)


def start_background() -> None:
    threading.Thread(target=_loop, name="health-checks", daemon=True).start()


def get_alerts() -> list[dict]:
    """Current problems, shaped for the UI: [{id, level, text}]. Empty means
    all clear. Checks that haven't finished their first run yet say nothing."""
    now = time.time()
    with _lock:
        results = dict(_results)
    alerts = []
    for name, r in results.items():
        if not r["ok"]:
            alerts.append({"id": name, "level": "bad", "text": r["text"]})
        elif now - r["checked_at"] > INTERVAL_SECONDS * 2.5:
            alerts.append({"id": f"{name}-stale", "level": "warn", "text": f"Health check '{name}' hasn't run since it last passed"})
    if not results and now - _started_at > INTERVAL_SECONDS:
        alerts.append({"id": "checks-never-ran", "level": "warn", "text": "Background health checks have not completed"})
    return alerts
