#!/usr/bin/env bash
# Runs the whole test suite against a throwaway local Postgres, so the tests
# that need a database run instead of skipping. Nothing is installed or left
# behind: the server lives in a temp folder and is stopped and deleted on exit.
#
#   scripts/test-db.sh                       # whole suite
#   scripts/test-db.sh tests.test_todo_create  # extra args go to unittest
#
# Needs Postgres's initdb and pg_ctl on PATH (brew install postgresql@16).
# PYTHON=/path/to/python overrides the interpreter (default: ./.venv, else python3).
set -euo pipefail

cd "$(dirname "$0")/.."

for tool in initdb pg_ctl psql; do
  command -v "$tool" >/dev/null || { echo "Missing $tool: install Postgres first (brew install postgresql@16)." >&2; exit 1; }
done

if [ -n "${PYTHON:-}" ]; then
  python_bin="$PYTHON"
elif [ -x .venv/bin/python ]; then
  python_bin=.venv/bin/python
else
  python_bin=python3
fi

# On macOS, Postgres refuses to start unless the locale is a valid one.
if locale -a 2>/dev/null | grep -qx "en_US.UTF-8"; then export LC_ALL=en_US.UTF-8; else export LC_ALL=C; fi

work="$(mktemp -d "${TMPDIR:-/tmp}/naradi-test-db.XXXXXX")"
log="$work/test-output.txt"
cleanup() {
  pg_ctl -D "$work/data" -m immediate stop >/dev/null 2>&1 || true
  rm -rf "$work"
}
trap cleanup EXIT

# A free port, so this never collides with another Postgres.
port="$("$python_bin" -c 'import socket; s = socket.socket(); s.bind(("127.0.0.1", 0)); print(s.getsockname()[1])')"

initdb -D "$work/data" -U naradi --auth=trust -E UTF8 >/dev/null
# No unix socket (a macOS temp path is too long for one), TCP only. fsync off:
# the data is thrown away anyway, and it makes the suite faster.
pg_ctl -D "$work/data" -w -s -l "$work/postgres.log" \
  -o "-p $port -c listen_addresses=127.0.0.1 -c unix_socket_directories= -c fsync=off" start || {
  echo "Postgres didn't start:" >&2
  cat "$work/postgres.log" >&2
  exit 1
}
psql -h 127.0.0.1 -p "$port" -U naradi -d postgres -q -c "CREATE DATABASE planner"

export PLANNER_TEST_DB_URL="postgresql://naradi@127.0.0.1:$port/planner"
echo "Test database on port $port (temporary)."

set +e
if [ "$#" -eq 0 ]; then set -- discover -v -s tests -t .; else set -- -v "$@"; fi
"$python_bin" -m unittest "$@" 2>&1 | tee "$log"
status=${PIPESTATUS[0]}
set -e

# A DB test that skipped anyway means this run proved less than it looks.
skipped="$(grep -c "PLANNER_TEST_DB_URL" "$log" || true)"
if [ "$status" -eq 0 ] && [ "$skipped" -gt 0 ]; then
  echo "FAILED: $skipped database test(s) were skipped even though a database was provided." >&2
  exit 1
fi
exit "$status"
