#!/usr/bin/env python3
"""Nightly backup of the data the planner CronJobs don't cover (Naradi's own
SQLite database and uploads, Hindsight's memory database, Kavita's database,
server settings and cluster secrets), then a copy of every backup folder to the
system drive.

Runs on the homelab host from the user crontab (no sudo):

    45 3 * * * /usr/bin/python3 $HOME/backup/backup-data.py

Writes under /mnt/storage, next to the Postgres dumps, and leaves a status file
in Naradi's data folder so the Today page can say when it stops working.
"""

import json
import os
import shutil
import sqlite3
import subprocess
import sys
import tarfile
import time

STORAGE = os.environ.get("STORAGE_ROOT", "/mnt/storage")
DATA = f"{STORAGE}/naradi-data"
STATUS_FILE = f"{DATA}/backup-status.json"
KEEP = 7
BACKUP_FOLDERS = ("naradi-backups", "planner-backups", "otrera-backups", "hindsight-backups", "host-backups")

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


def kavita_db(path):
    source = sqlite3.connect(f"file:{STORAGE}/kavita-data/kavita.db?mode=ro", uri=True)
    target = sqlite3.connect(path)
    with target:
        source.backup(target)
    source.close()
    target.close()


# What it takes to set the server up again, relative to the home folder.
# SSH keys are left out: make new ones and register them.
CONFIG_PATHS = (
    "hindsight/docker-compose.yaml", "searxng/docker-compose.yml", "searxng/settings.yml", "searxng/.env",
    "kavita/docker-compose.yml", "aws-study/docker-compose.yml", "aws-study/.env", "aws-study/data",
    ".config/atb", ".config/homelab",
)


def host_files(path):
    home = os.path.expanduser("~")
    with tarfile.open(path, "w:gz") as tar:
        for name in CONFIG_PATHS:
            if os.path.exists(f"{home}/{name}"):
                tar.add(f"{home}/{name}", arcname=name)
        audit = f"{STORAGE}/vault-keeper-data/vault-audit.jsonl"
        if os.path.exists(audit):
            tar.add(audit, arcname="vault-audit.jsonl")


def cluster_secrets(path):
    env = dict(os.environ, KUBECONFIG=os.path.expanduser("~/.kube/config"))
    with open(path, "wb") as out:
        subprocess.run(["/usr/local/bin/k3s", "kubectl", "get", "secrets", "-n", "default", "-o", "yaml"],
                       stdout=out, check=True, timeout=120, env=env)


def database_roles(path):
    """The dumps of each database grant to roles they don't create, so a restore
    onto a new server needs these first."""
    env = dict(os.environ, KUBECONFIG=os.path.expanduser("~/.kube/config"))
    with open(path, "wb") as out:
        subprocess.run(["/usr/local/bin/k3s", "kubectl", "exec", "deploy/planner-postgres", "--", "sh", "-c",
                        'exec pg_dumpall --roles-only -U "$POSTGRES_USER"'],
                       stdout=out, check=True, timeout=300, env=env)
    if os.path.getsize(path) == 0:
        raise RuntimeError("empty dump")


def mirror():
    """Copies the backup folders to the system drive, so losing the storage
    drive doesn't take the data and its backups together. Not an off-site copy."""
    target = os.environ.get("MIRROR_ROOT", os.path.expanduser("~/backup/mirror"))
    for name in BACKUP_FOLDERS:
        source = f"{STORAGE}/{name}"
        if not os.path.isdir(source):
            continue
        copy = f"{target}/{name}"
        os.makedirs(copy, mode=0o700, exist_ok=True)
        wanted = {n for n in os.listdir(source) if not n.endswith(".part") and os.path.isfile(f"{source}/{n}")}
        for n in wanted - set(os.listdir(copy)):
            shutil.copyfile(f"{source}/{n}", f"{copy}/{n}.part")
            os.replace(f"{copy}/{n}.part", f"{copy}/{n}")
        # Never empty the copy because the source came up empty.
        if wanted:
            for n in set(os.listdir(copy)) - wanted:
                os.remove(f"{copy}/{n}")


def main():
    os.umask(0o077)
    stamp = time.strftime("%Y%m%d-%H%M%S")
    jobs = {
        "Naradi database": (f"{STORAGE}/naradi-backups", "naradi-", ".db", naradi_db),
        "Naradi uploads": (f"{STORAGE}/naradi-backups", "uploads-", ".tar.gz", naradi_uploads),
        "Hindsight memory": (f"{STORAGE}/hindsight-backups", "hindsight-", ".sql", hindsight),
        "Kavita database": (f"{STORAGE}/host-backups", "kavita-", ".db", kavita_db),
        "Server settings": (f"{STORAGE}/host-backups", "config-", ".tar.gz", host_files),
        "Database roles": (f"{STORAGE}/host-backups", "roles-", ".sql", database_roles),
        "Cluster secrets": (f"{STORAGE}/host-backups", "secrets-", ".yaml", cluster_secrets),
    }
    failed = []
    for name, (folder, prefix, suffix, make) in jobs.items():
        try:
            write(folder, prefix, suffix, stamp, make)
        except Exception as exc:  # one failure must not skip the others
            failed.append(name)
            print(f"{name}: {type(exc).__name__}: {exc}", file=sys.stderr)
    try:
        mirror()
    except Exception as exc:
        failed.append("Second-drive copy")
        print(f"Second-drive copy: {type(exc).__name__}: {exc}", file=sys.stderr)
    with open(STATUS_FILE + ".part", "w") as f:
        json.dump({"finished_at": int(time.time()), "failed": failed}, f)
    os.chmod(STATUS_FILE + ".part", 0o644)
    os.replace(STATUS_FILE + ".part", STATUS_FILE)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
