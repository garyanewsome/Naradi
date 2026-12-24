"""Nightly Obsidian -> Todo import: pulls open `- [ ]` tasks from
Athenaeum's /tasks (which scans the synced vault clone) and adds any it
hasn't imported before to a dedicated todo list. A task tagged `[dev]` goes
to the dev backlog board in the vault instead (see DEV_TAG); it must read
`[dev] Project: title`, and one without a project goes to the Inbox.

One-way and additive on purpose: it only ever creates items. Checking a
task off in Naradi does not write back to the vault (Athenaeum's deploy key
is read-only), and a task you complete or delete here is never re-imported
even though its checkbox is still open in Obsidian (see this file's
vault_task_imports table).

Run as a K8s CronJob (k8s/vault-tasks-cronjob.yaml), or by hand:
    python -m app.vault_tasks --dry-run
    python -m app.vault_tasks --also "00 System/Tasks/Tasks.md"   # one-off extra file
"""

import argparse
import hashlib
import re

import httpx

from app.planner import core
from app.planner import todo as planner_todo
from app.config import ATHENAEUM_HOST_HEADER, ATHENAEUM_URL, VAULT_KEEPER_URL, SERVICES_HEADERS

LIST_NAME = "Inbox"

# A task containing [dev] is a coding task for the dev backlog board in the
# vault (via vault-keeper), not a personal todo: it skips the Inbox. The
# original checkbox stays open in the daily note (vault-keeper can't edit it);
# the import key below stops it being sent twice.
DEV_TAG = re.compile(r"\s*\[dev\]\s*", re.IGNORECASE)

# get_or_create_todo_list matches list names fuzzily (ILIKE %name%), so if
# you already have a list with "inbox" in its name, tasks land there rather
# than in a second one.


def _task_key(text: str) -> str:
    return hashlib.sha1(" ".join(text.lower().split()).encode("utf-8")).hexdigest()


def fetch_vault_tasks(extra_files: list[str]) -> list[dict]:
    response = httpx.get(
        f"{ATHENAEUM_URL}/tasks",
        params={"extra": extra_files},
        headers={"Host": ATHENAEUM_HOST_HEADER},
        timeout=60.0,
    )
    response.raise_for_status()
    data = response.json()
    if data.get("error"):
        raise RuntimeError(data["error"])
    return data["tasks"]


def add_to_backlog(text: str) -> bool:
    """True if the backlog now has this card (added, or already there)."""
    response = httpx.post(f"{VAULT_KEEPER_URL}/backlog/add", headers=SERVICES_HEADERS, json={"text": text, "source": "naradi"}, timeout=60.0)
    response.raise_for_status()
    return True


def sync(dry_run: bool = False, extra_files: list[str] | None = None) -> dict:
    tasks = fetch_vault_tasks(extra_files or [])
    already = get_imported_vault_task_keys()
    new_all = [t for t in tasks if _task_key(t["text"]) not in already]
    dev = [t for t in new_all if DEV_TAG.search(t["text"])]
    new = [t for t in new_all if not DEV_TAG.search(t["text"])]

    if dry_run:
        return {
            "scanned": len(tasks),
            "new": len(new),
            "new_dev": len(dev),
            "added": 0,
            "sample": [t["text"] for t in new[:10]],
            "dev_sample": [t["text"] for t in dev[:10]],
        }

    # Per-task: one failure (vault-keeper down, backlog note not pushed yet)
    # leaves that task unrecorded so tomorrow's run retries it, and does not
    # stop the others.
    dev_added, dev_errors = 0, []
    for task in dev:
        card = DEV_TAG.sub(" ", task["text"]).strip()
        try:
            add_to_backlog(card)
        except httpx.HTTPStatusError as exc:
            if exc.response.status_code == 403:
                # Refused by policy, in practice a card with no "project:"
                # prefix. Retrying tomorrow would fail the same way, so it
                # goes to the Inbox as a normal task instead of being lost.
                new.append({**task, "text": f"[dev] needs a project, e.g. 'MyProject: ...' -- {card}"})
                dev_errors.append(f"{card[:60]}: no project prefix, sent to Inbox")
                record_vault_task_import(_task_key(task["text"]), None)
                continue
            dev_errors.append(f"{card[:60]}: {exc}")
            continue
        except httpx.HTTPError as exc:
            dev_errors.append(f"{card[:60]}: {exc}")
            continue
        record_vault_task_import(_task_key(task["text"]), None)
        dev_added += 1

    todo_list = planner_todo.get_or_create_todo_list(LIST_NAME) if new else None
    for task in new:
        item = planner_todo.create_todo_item(todo_list["id"], task["text"])
        if task.get("due"):
            planner_todo.update_todo_item(item["id"], due_date=task["due"])
        record_vault_task_import(_task_key(task["text"]), item["id"])
    return {
        "scanned": len(tasks),
        "new": len(new),
        "added": len(new),
        "list": todo_list["name"] if todo_list else None,
        "dev_added": dev_added,
        "dev_errors": dev_errors,
    }


def get_imported_vault_task_keys() -> set[str]:
    with core._connect() as conn:
        rows = conn.execute("SELECT task_key FROM vault_task_imports").fetchall()
    return {row["task_key"] for row in rows}


def record_vault_task_import(task_key: str, todo_item_id: int | None) -> None:
    with core._connect() as conn:
        conn.execute(
            "INSERT INTO vault_task_imports (task_key, todo_item_id) VALUES (%s, %s) ON CONFLICT DO NOTHING",
            (task_key, todo_item_id),
        )


def init_tables(conn) -> None:
    """Creates this feature's tables (see core.table_setup_steps; never drop or
    recreate one, only add)."""
    # Every Obsidian task the nightly import (app/vault_tasks.py) has
    # ever brought in, keyed by a hash of its normalized text. Kept
    # separately from todo_items on purpose: a task you complete OR
    # delete in Naradi must never get re-imported the next night just
    # because it's still an open checkbox in the vault, so "already
    # imported" can't be inferred from whether the item still exists.
    # todo_item_id is informational only — no FK, so deleting the item
    # (or its whole list) doesn't take the tombstone with it.
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS vault_task_imports (
            task_key TEXT PRIMARY KEY,
            todo_item_id INTEGER,
            imported_at TIMESTAMPTZ NOT NULL DEFAULT now()
        )
        """
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument(
        "--also", action="append", default=[], metavar="PATH",
        help="also scan this vault-relative .md file, for a one-off import (repeatable)",
    )
    args = parser.parse_args()
    print(sync(dry_run=args.dry_run, extra_files=args.also))
