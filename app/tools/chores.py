"""Chores: log, check and add."""

from app import chore_chat


def log_chore(name: str, when: str | None = None) -> str:
    return chore_chat.log(name, when)


def chore_status(name: str | None = None) -> str:
    return chore_chat.status(name)


def add_chore(name: str, every_days: int | None = None) -> str:
    return chore_chat.add(name, every_days)


TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "log_chore",
            "description": (
                "Record that the user did a household chore, e.g. 'I dusted the ceiling fans' or "
                "'descaled the coffee maker yesterday'. The chore stays on the list. Only call this "
                "when they say they did it, never for a question about it."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "name": {"type": "string", "description": "The chore, in the user's words or its exact name"},
                    "when": {
                        "type": "string",
                        "description": (
                            "The day it was done, as the user said it: 'today' (default), 'yesterday', "
                            "'saturday', 'last saturday', '3 days ago' or YYYY-MM-DD"
                        ),
                    },
                },
                "required": ["name"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "chore_status",
            "description": (
                "When a household chore was last done and which are due, e.g. 'when did I last descale "
                "the coffee maker?' or 'what chores are due?'. Omit `name` for all chores. Answer with "
                "the dates and day counts returned; don't work them out yourself."
            ),
            "parameters": {
                "type": "object",
                "properties": {"name": {"type": "string", "description": "One chore, or omit for all"}},
                "required": [],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "add_chore",
            "description": "Add a new chore to the chores list. Only when the user asks for it to be added.",
            "parameters": {
                "type": "object",
                "properties": {
                    "name": {"type": "string", "description": "Short chore name, e.g. 'Dust ceiling fans'"},
                    "every_days": {"type": "integer", "description": "How often, in days, only if the user says"},
                },
                "required": ["name"],
            },
        },
    },
]


HANDLERS = {
    "log_chore": log_chore,
    "chore_status": chore_status,
    "add_chore": add_chore,
}


GROUPS: dict[str, list[str]] = {
    "chores": ["log_chore", "chore_status"],
    "chore_add": ["add_chore"],
}


KEYWORDS: dict[str, list[str]] = {
    "chores": [
        "chore", "dusted", "dusting", "cleaned", "cleaning", "descale", "vacuum", "mopped", "mopping",
        "scrubbed", "washed the", "changed the filter", "replaced the filter", "when did i last", "last time i",
    ],
}
