"""Vault tools: search, list, read, write and suggest edits to the user's Obsidian
notes, plus the daily note and the dev backlog (both are vault files)."""

from datetime import datetime
from zoneinfo import ZoneInfo

import httpx

from app.config import (
    SERVICES_HEADERS,
    APP_TIMEZONE,
    ATHENAEUM_HOST_HEADER,
    ATHENAEUM_URL,
    VAULT_KEEPER_URL,
)
from app import db


def _local_now() -> datetime:
    return datetime.now(ZoneInfo(APP_TIMEZONE))


def search_vault(query: str) -> str:
    response = httpx.post(
        f"{ATHENAEUM_URL}/search",
        json={"query": query, "top_k": 5},
        headers={"Host": ATHENAEUM_HOST_HEADER},
        timeout=30.0,
    )
    response.raise_for_status()
    matches = response.json()["matches"]
    if not matches:
        return "No relevant notes found."
    return "\n\n".join(f"[{m['source']}]\n{m['text']}" for m in matches)


def list_notes(folder: str) -> str:
    response = httpx.post(
        f"{ATHENAEUM_URL}/browse",
        json={"folder": folder},
        headers={"Host": ATHENAEUM_HOST_HEADER},
        timeout=30.0,
    )
    response.raise_for_status()
    data = response.json()

    if data.get("error"):
        return data["error"]

    matched = data.get("matched_folders", [])
    if not matched:
        top_level = ", ".join(data.get("top_level_folders", []))
        return (
            f"No folder matching '{folder}' found. "
            f"Top-level folders in the vault: {top_level}"
        )

    sections = []
    for match in matched:
        files = "\n".join(f"  - {f}" for f in match["files"]) or "  (no .md files)"
        sections.append(f"Folder: {match['folder']}\n{files}")
    return "\n\n".join(sections)


def write_vault_note(folder: str, filename: str, content: str | None = None, conversation_id: str | None = None) -> str:
    # General-purpose vault write, through vault-keeper (which owns the
    # clone, the write-scoped deploy key and the write limits).
    #
    # content is optional on purpose: the common case ("save that plan
    # you just wrote") would otherwise force the model to retype
    # something it already produced, verbatim, as a JSON tool-call
    # argument — slow (nothing streams to the user until the whole
    # argument is generated, confirmed live: a multi-KB plan blew past
    # the frontend's 45s stall timeout with zero bytes sent) and risky
    # (the same long-string retyping corruption already seen and fixed
    # for generate_image's image URLs, just for text instead of a URL).
    # Omitted content pulls the conversation's own last assistant reply
    # straight from storage instead — instant, and guaranteed byte-exact.
    if not content:
        if not conversation_id:
            raise ValueError("No content given, and no conversation to pull the last message from.")
        content = db.get_last_assistant_message(conversation_id)
        if not content:
            raise ValueError("No previous assistant message found in this conversation to save — pass content explicitly.")

    response = httpx.post(
        f"{VAULT_KEEPER_URL}/write_note", headers=SERVICES_HEADERS,
        json={"folder": folder, "filename": filename, "content": content},
        timeout=30.0,
    )
    # 403 is vault-keeper's policy refusing (wrong folder, too
    # big, daily cap). Its detail says what is allowed, so hand it to the
    # model as the result rather than raising: the model can then tell the
    # user, or retry under an allowed folder.
    if response.status_code == 403:
        return f"Not saved: {response.json().get('detail', 'refused by the vault write limits')}"
    response.raise_for_status()
    note_path = response.json()["note_path"]
    return f"Saved to the vault at: {note_path}"


def read_vault_note(path: str) -> str:
    # The note's whole current text. search_vault only returns snippets, so
    # this is what makes an accurate suggest_vault_edit possible.
    response = httpx.post(f"{VAULT_KEEPER_URL}/read_note", headers=SERVICES_HEADERS, json={"path": path}, timeout=30.0)
    if response.status_code in (403, 404):
        return f"Can't read it: {response.json().get('detail', 'not found')}"
    response.raise_for_status()
    return response.json()["content"]


def suggest_vault_edit(path: str, proposed_content: str, reason: str) -> str:
    # Existing vault notes are never edited directly. This files a suggestion
    # note (diff + full proposed text) under 01 Naradi/Suggestions/ for the
    # user to review in Obsidian. proposed_content is the note's *whole*
    # new text, since vault-keeper diffs it against the current file.
    response = httpx.post(
        f"{VAULT_KEEPER_URL}/suggest_edit", headers=SERVICES_HEADERS,
        json={"path": path, "proposed_content": proposed_content, "reason": reason},
        timeout=30.0,
    )
    if response.status_code == 403:
        return f"Not filed: {response.json().get('detail', 'refused by the vault write limits')}"
    response.raise_for_status()
    note_path = response.json()["note_path"]
    return (
        f"Filed a suggestion at {note_path}. The original note was not changed; "
        f"the user reviews and applies it in Obsidian."
    )


def log_to_daily_note(text: str) -> str:
    # One line under the "Naradi" section of today's daily note. Append-only
    # and today-only by construction: vault-keeper enforces that, this just
    # supplies the user's local date and time (it only knows UTC).
    now = _local_now()
    response = httpx.post(
        f"{VAULT_KEEPER_URL}/daily/append", headers=SERVICES_HEADERS,
        json={"text": text, "date": now.date().isoformat(), "time": now.strftime("%H:%M")},
        timeout=60.0,
    )
    if response.status_code == 403:
        return f"Not logged: {response.json().get('detail', 'refused by the vault write limits')}"
    response.raise_for_status()
    data = response.json()
    if data["fallback"]:
        return (
            f"Logged \"{data['entry']}\" in {data['note_path']}. Today's daily note doesn't exist in the vault "
            f"yet (Obsidian creates it when it's opened), so it went to a log note for the day instead."
        )
    return f"Logged to today's daily note: {data['entry']}"


def add_to_backlog(text: str, column: str = "Ideas") -> str:
    # One card on the dev backlog board in the vault (vault-keeper's
    # /backlog/add: add-only, Ideas, Backlog, Ready or Bugs, no duplicates). Moving or
    # finishing cards is not possible from here by design.
    response = httpx.post(
        f"{VAULT_KEEPER_URL}/backlog/add", headers=SERVICES_HEADERS,
        json={"text": text, "column": column or None},
        timeout=60.0,
    )
    if response.status_code in (403, 404, 409):
        return f"Not added: {response.json().get('detail', 'refused by the vault write limits')}"
    response.raise_for_status()
    data = response.json()
    if not data["added"]:
        return f"That card is already on the backlog: {data['card']}"
    return f"Added to the {data['column']} column of the dev backlog: {data['card']}"


def read_daily_note() -> str:
    # Today's whole daily note, so the model can answer from it or avoid
    # logging something that is already there.
    response = httpx.post(
        f"{VAULT_KEEPER_URL}/daily/read", headers=SERVICES_HEADERS, json={"date": _local_now().date().isoformat()}, timeout=30.0
    )
    response.raise_for_status()
    data = response.json()
    if not data["exists"]:
        return "There is no daily note for today in the vault yet (Obsidian creates it when it's opened)."
    return f"--- {data['path']} ---\n{data['content']}\n--- end ---"


TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "search_vault",
            "description": (
                "Semantic search over the user's Obsidian notes — use for questions "
                "about what notes say or contain, e.g. 'what do my notes say about X'. "
                "Not for listing files in a folder — use list_notes for that."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {
                        "type": "string",
                        "description": "What to search for in the user's notes",
                    }
                },
                "required": ["query"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "list_notes",
            "description": (
                "List the actual note files that exist under a folder in the user's "
                "Obsidian vault, by folder name (fuzzy/partial match is fine, e.g. "
                "'Burn St Productions'). Use this for 'what files/notes are in folder X' "
                "questions — NOT for questions about note content, use search_vault "
                "for that instead."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "folder": {
                        "type": "string",
                        "description": "The folder name to look for (partial match is fine)",
                    }
                },
                "required": ["folder"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "write_vault_note",
            "description": (
                "Save a note in the user's Obsidian vault, at whatever folder they specify — "
                "e.g. 'write this up as a note', 'save that plan to my vault', or pasting a "
                "path like '10 Development/Tech Plans'. Not for codebase research findings — "
                "research_repo already writes those itself. Always creates a new file; never "
                "overwrites an existing one (auto-suffixes on a name collision instead). "
                "Notes can go in any vault folder except hidden ones (starting with '.'), "
                "and only as .md files. Changing an existing note is a different "
                "tool: suggest_vault_edit. "
                "Omit `content` whenever you're saving something you (the assistant) already "
                "wrote earlier in this conversation — it saves your actual last message "
                "byte-for-byte, which is faster and safer than retyping it."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "folder": {
                        "type": "string",
                        "description": (
                            "Folder path within the vault, e.g. '10 Development/Tech Plans'. "
                            "If the user gave one combined path with the filename at the end "
                            "(e.g. '10 Development/Tech Plans/Audio Analyzer.md'), split it: "
                            "everything before the last '/' is the folder."
                        ),
                    },
                    "filename": {
                        "type": "string",
                        "description": (
                            "Filename including extension, e.g. 'audio-analyzer-plan.md'. If "
                            "the user gave a combined path, use just the last segment (e.g. "
                            "'Audio Analyzer.md'). Pick something short and descriptive if "
                            "they didn't specify a name at all."
                        ),
                    },
                    "content": {
                        "type": "string",
                        "description": (
                            "Only set this when writing NEW content the user is dictating or "
                            "you're composing fresh right now. Leave it out entirely when "
                            "saving something you already said earlier in this conversation "
                            "(e.g. 'write that plan to the vault') — omitting it saves your "
                            "actual last message directly, instead of you having to retype a "
                            "long response as this argument, which is slow and risks "
                            "corrupting the text."
                        ),
                    },
                },
                "required": ["folder", "filename"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "read_vault_note",
            "description": (
                "Read the complete text of one note in the user's Obsidian vault. search_vault "
                "only returns short snippets; use this when you need the whole note, e.g. to "
                "summarise it, answer from all of it, or before proposing a change with "
                "suggest_vault_edit. Get the exact path from search_vault or list_notes first."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "path": {
                        "type": "string",
                        "description": "Vault-relative path of the .md note, e.g. '10 Development/Tech Plans/Audio Analyzer.md'.",
                    },
                },
                "required": ["path"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "suggest_vault_edit",
            "description": (
                "Propose a change to a note that already exists in the user's Obsidian vault. "
                "This never edits the note: it files a suggestion (a diff plus the full proposed "
                "text) for the user to review and apply themselves. Use it for 'fix the typo in "
                "my X note', 'add this to my plan', 'tidy that note up'. Use search_vault or "
                "list_notes to find the note's exact path, then read_vault_note to get its current "
                "text, because proposed_content must be the note's WHOLE text after your change, not "
                "just the changed part. To create a brand-new note use write_vault_note."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "path": {
                        "type": "string",
                        "description": "Vault-relative path of the existing note, e.g. '10 Development/Tech Plans/Audio Analyzer.md'.",
                    },
                    "proposed_content": {
                        "type": "string",
                        "description": "The complete text the note should have after the change.",
                    },
                    "reason": {
                        "type": "string",
                        "description": "One or two sentences on what changed and why, shown at the top of the suggestion.",
                    },
                },
                "required": ["path", "proposed_content", "reason"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "log_to_daily_note",
            "description": (
                "Add one short line to the 'Naradi' section of today's daily note in the user's "
                "Obsidian vault, stamped with the current time. Use it when the user asks to log, "
                "jot down or record something for today ('log that I shelved the burl Intel work', "
                "'note in my daily that the deploy went out'). It only ever adds a line to today's "
                "note; it cannot edit anything else or other days. For anything longer than a "
                "sentence use write_vault_note instead."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "text": {
                        "type": "string",
                        "description": "The line to log, one sentence, no leading bullet or timestamp (both are added).",
                    },
                },
                "required": ["text"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "add_to_backlog",
            "description": (
                "Add a card to the DEV backlog: the Kanban board in the user's Obsidian vault that "
                "holds coding and project work for the user's AI assistants (not the personal task "
                "board, habits or todo lists). Use it when the user says to add something to the dev "
                "or coding backlog, asks to queue a code task for later, or reports a bug in one of "
                "their projects. It only adds a card to the Ideas, Backlog, Ready or Bugs column; it cannot move, edit or delete cards, and it skips cards "
                "that already exist."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "text": {
                        "type": "string",
                        "description": (
                            "The card, one line, and it MUST start with the project (the repo folder name) and a colon, "
                            "like 'Misnomer: add a stereo width control'. If the user didn't say which project, ask "
                            "before calling this."
                        ),
                    },
                    "column": {
                        "type": "string",
                        "enum": ["Ideas", "Backlog", "Ready", "Bugs"],
                        "description": (
                            "Ideas (default) for rough thoughts that need refining, "
                            "Backlog for scoped work not yet queued, Bugs for something broken, "
                            "Ready only when the user says it is ready to be worked."
                        ),
                    },
                },
                "required": ["text"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "read_daily_note",
            "description": (
                "Read today's complete daily note from the user's Obsidian vault: tasks, notes, "
                "and anything already logged. Use it for 'what's in my daily note', 'what did I "
                "log today', or before log_to_daily_note to avoid repeating a line."
            ),
            "parameters": {"type": "object", "properties": {}},
        },
    },
]


HANDLERS = {
    "search_vault": search_vault,
    "list_notes": list_notes,
    "write_vault_note": write_vault_note,
    "read_vault_note": read_vault_note,
    "suggest_vault_edit": suggest_vault_edit,
    "log_to_daily_note": log_to_daily_note,
    "add_to_backlog": add_to_backlog,
    "read_daily_note": read_daily_note,
}


GROUPS: dict[str, list[str]] = {
    "vault": ["search_vault", "list_notes", "read_vault_note", "write_vault_note", "suggest_vault_edit", "save_scratch_note_to_vault"],
    "daily": ["log_to_daily_note", "read_daily_note"],
    "dev_backlog": ["add_to_backlog"],
}


KEYWORDS: dict[str, list[str]] = {
    "vault": ["note", "notes", "vault", "obsidian", "folder"],
    "daily": ["daily", "journal", "log this", "log that", "log it", "log to", "today's note", "todays note"],
    "dev_backlog": ["backlog", "dev task", "coding task", "code task", "bug"],
}
