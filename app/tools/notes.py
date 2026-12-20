"""Scratch notes (the app's own quick notes, not the vault)."""

from app.planner import notes as planner_notes


def _note_title(content: str) -> str:
    first_line = next((line.strip() for line in content.split("\n") if line.strip()), "")
    return first_line or "Untitled note"


def add_scratch_note(content: str, tags: list[str] | str | None = None) -> str:
    # The model sometimes sends one comma-separated string instead of a list.
    if isinstance(tags, str):
        tags = tags.split(",")
    note = planner_notes.create_note(content, tags)
    tagged = f" Tagged: {', '.join(note['tags'])}." if note["tags"] else ""
    return f"Saved note: \"{_note_title(content)}\".{tagged}"


def search_scratch_notes(query: str) -> str:
    matches = planner_notes.search_notes_content(query)
    if not matches:
        return "No matching notes found."
    return "\n".join(f"- {_note_title(m['content'])}" for m in matches)


def list_recent_scratch_notes() -> str:
    notes = planner_notes.list_recent_notes(limit=10)
    if not notes:
        return "No notes yet."
    return "\n".join(f"- {_note_title(n['content'])}" for n in notes)


def save_scratch_note_to_vault(query: str, folder: str | None = None) -> str:
    # Copies a Notes-page scratch note into the vault (see app/note_export.py).
    # Found by its text, like search_scratch_notes, because the model never
    # sees note ids; if the words match several notes, ask rather than guess.
    from app import note_export

    matches = planner_notes.search_notes_content(query)
    if not matches:
        return f"No scratch note matches \"{query}\"."
    if len(matches) > 1:
        options = "\n".join(f"- {_note_title(m['content'])}" for m in matches)
        return f"Several scratch notes match \"{query}\". Which one?\n{options}"
    try:
        result = note_export.export_note(matches[0]["id"], folder)
    except note_export.ExportRefused as exc:
        return f"Not saved: {exc}"
    title = _note_title(matches[0]["content"])
    if result["already"]:
        return f"\"{title}\" is already in the vault at {result['vault_path']}."
    return f"Copied \"{title}\" to the vault at {result['vault_path']}. The scratch note is still in Notes."


TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "add_scratch_note",
            "description": (
                "Save a quick freeform note to the user's Notes page (their sticky notes) — for "
                "when the user explicitly asks to jot something down, write that "
                "down, take or make a note, or add a sticky. This is a lightweight, unfiltered capture "
                "spot meant to be copied into Obsidian later, NOT the curated "
                "save_project_memory (which is specifically for durable VST/audio "
                "project decisions) — use whichever the user's request actually "
                "matches."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "content": {"type": "string", "description": "The note's text, exactly as the user wants it captured"},
                    "tags": {
                        "type": "array",
                        "items": {"type": "string"},
                        "description": "Tags the user asked for, e.g. 'tag it riff and 🔥'. Leave out unless they name tags; don't put them in the content.",
                    },
                },
                "required": ["content"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "search_scratch_notes",
            "description": "Search the user's Notes scratchpad by content. Use for 'did I write anything down about X' or similar.",
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {"type": "string", "description": "What to search for in the user's notes"}
                },
                "required": ["query"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "list_recent_scratch_notes",
            "description": "List the user's most recently edited notes from the Notes scratchpad, most recent first. Use for 'what have I jotted down lately'.",
            "parameters": {"type": "object", "properties": {}, "required": []},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "save_scratch_note_to_vault",
            "description": (
                "Copy one of the user's scratch notes (the quick-capture Notes page) into their "
                "Obsidian vault as a new note, e.g. 'put my CMake note in the vault' or 'move that "
                "scratch note to Obsidian'. It copies: the scratch note is kept. Not for saving "
                "something you wrote in conversation (use write_vault_note for that)."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {
                        "type": "string",
                        "description": "Words from the scratch note's text that identify it.",
                    },
                    "folder": {
                        "type": "string",
                        "description": "Vault folder to put it in. Leave out unless the user names one; the default is '01 Naradi/Imported'.",
                    },
                },
                "required": ["query"],
            },
        },
    },
]


HANDLERS = {
    "add_scratch_note": add_scratch_note,
    "search_scratch_notes": search_scratch_notes,
    "list_recent_scratch_notes": list_recent_scratch_notes,
    "save_scratch_note_to_vault": save_scratch_note_to_vault,
}


GROUPS: dict[str, list[str]] = {
    "scratch_notes": ["add_scratch_note", "search_scratch_notes", "list_recent_scratch_notes", "save_scratch_note_to_vault"],
}


KEYWORDS: dict[str, list[str]] = {
    "scratch_notes": [
        "scratch", "jot", "write down", "wrote down", "jotted", "sticky", "stickies",
        "take a note", "make a note", "new note", "add a note", "save a note", "note this", "note that", "note to self",
    ],
}
