#!/usr/bin/env python3
"""Nightly backup of the data the planner CronJobs don't cover: Naradi's own
SQLite database and uploads, and Hindsight's memory database.

Runs on the homelab host from the user crontab (no sudo):

    45 3 * * * /usr/bin/python3 $HOME/backup/backup-data.py

Writes under /mnt/storage, next to the Postgres dumps, and leaves a status file
in Naradi's data folder so the Today page can say when it stops working.
"""

import json
import os
import sqlite3
import subprocess
import sys
import tarfile
import time

STORAGE = os.environ.get("STORAGE_ROOT", "/mnt/storage")
DATA = f"{STORAGE}/naradi-data"
STATUS_FILE = f"{DATA}/backup-status.json"
KEEP = 7

# Hindsight's Postgres only listens inside its container; its own instance file
# holds the login.
HINDSIGHT_DUMP = """
import json, os
c = json.load(open("/home/hindsight/.pg0/instances/hindsight/instance.json"))
os.environ["PGPASSWORD"] = c["password"]
pg_dump = c["installation_dir"] + "/" + c["version"] + "/bin/pg_dump"
os.execv(pg_dump, [pg_dump, "-h", "localhost", "-p", str(c["port"]), "-U", c["username"], c["database"]])
"""


def prune(folder, prefix):
    names = sorted(n for n in os.listdir(folder) if n.startswith(prefix) and not n.endswith(".part"))
    for name in names[:-KEEP]:
        os.remove(os.path.join(folder, name))


def write(folder, prefix, suffix, stamp, make):
    """Built under a .part name first, so a failed run is never counted."""
    os.makedirs(folder, mode=0o700, exist_ok=True)
    final = f"{folder}/{prefix}{stamp}{suffix}"
    make(final + ".part")
    os.replace(final + ".part", final)
    prune(folder, prefix)


def naradi_db(path):
    source = sqlite3.connect(f"file:{DATA}/naradi.db?mode=ro", uri=True)
    target = sqlite3.connect(path)
    with target:
        source.backup(target)
    if target.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
        raise RuntimeError("integrity check failed")
    source.close()
    target.close()


def naradi_uploads(path):
    with tarfile.open(path, "w:gz") as tar:
        tar.add(f"{DATA}/uploads", arcname="uploads")


def hindsight(path):
    with open(path, "wb") as out:
        subprocess.run(["docker", "exec", "hindsight", "python3", "-c", HINDSIGHT_DUMP],
                       stdout=out, check=True, timeout=600)
    if os.path.getsize(path) == 0:
        raise RuntimeError("empty dump")


def main():
    os.umask(0o077)
    stamp = time.strftime("%Y%m%d-%H%M%S")
    jobs = {
        "Naradi database": (f"{STORAGE}/naradi-backups", "naradi-", ".db", naradi_db),
        "Naradi uploads": (f"{STORAGE}/naradi-backups", "uploads-", ".tar.gz", naradi_uploads),
        "Hindsight memory": (f"{STORAGE}/hindsight-backups", "hindsight-", ".sql", hindsight),
    }
    failed = []
    for name, (folder, prefix, suffix, make) in jobs.items():
        try:
            write(folder, prefix, suffix, stamp, make)
        except Exception as exc:  # one failure must not skip the others
            failed.append(name)
            print(f"{name}: {type(exc).__name__}: {exc}", file=sys.stderr)
    with open(STATUS_FILE + ".part", "w") as f:
        json.dump({"finished_at": int(time.time()), "failed": failed}, f)
    os.chmod(STATUS_FILE + ".part", 0o644)
    os.replace(STATUS_FILE + ".part", STATUS_FILE)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
