"""What got built that week, read from the vault's work logs.

Two folders hold one note per day: `Work Logs` (sessions with Claude) and
`Overnight Reports` (the unattended backlog worker). Each piece of work is a
`### Title` followed by bullets. The recap shows the title and the first
bullet. Reading goes through vault-keeper, the only thing that touches the
vault; if it can't be reached the recap simply has no dev section."""

import logging
import re
from datetime import date, timedelta

import httpx

from app.config import VAULT_KEEPER_URL, SERVICES_HEADERS

logger = logging.getLogger("naradi")

FOLDERS = (("dev", "10 Development/Work Logs"), ("overnight", "10 Development/Overnight Reports"))
MAX_ITEMS = 30
DETAIL_CHARS = 120


def _plain(text: str) -> str:
    """Bold, code marks and links reduced to their words."""
    text = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", text)
    text = re.sub(r"\[\[(?:[^\]|]*\|)?([^\]]*)\]\]", r"\1", text)
    return " ".join(text.replace("**", "").replace("`", "").split())


def parse(text: str) -> list[dict]:
    """Each `###` block as {"title", "detail"}; detail is its first bullet."""
    found: list[dict] = []
    for line in text.splitlines():
        stripped = line.strip()
        if stripped.startswith("### "):
            found.append({"title": _plain(stripped[4:]), "detail": ""})
        elif found and not found[-1]["detail"] and stripped.startswith(("- ", "* ")):
            detail = _plain(stripped[2:])
            found[-1]["detail"] = detail if len(detail) <= DETAIL_CHARS else detail[: DETAIL_CHARS - 1].rstrip() + "…"
    return [item for item in found if item["title"]]


def fetch(week_start: date) -> list[dict]:
    """The week's entries in date order, or [] if the vault can't be read."""
    days = [week_start + timedelta(days=n) for n in range(7)]
    paths = {f"{folder}/{day.isoformat()}.md": (day, kind) for day in days for kind, folder in FOLDERS}
    try:
        response = httpx.post(f"{VAULT_KEEPER_URL}/read_notes", headers=SERVICES_HEADERS, json={"paths": list(paths)}, timeout=30.0)
        response.raise_for_status()
        notes = response.json()["notes"]
    except Exception as exc:
        logger.warning("Couldn't read the work logs for the recap: %s", exc)
        return []
    entries = []
    for path, (day, kind) in sorted(paths.items(), key=lambda p: (p[1][0], p[1][1])):
        for item in parse(notes.get(path, "")):
            entries.append({"date": day.isoformat(), "kind": kind, **item})
    return entries[:MAX_ITEMS]
