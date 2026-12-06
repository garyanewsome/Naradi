"""Habits: log and check."""

from app import habit_chat


def log_habit(name: str, amount: float | None = None, unit: str | None = None, when: str | None = None) -> str:
    return habit_chat.log(name, amount, unit, when)


def habit_status(name: str | None = None) -> str:
    return habit_chat.status(name)


TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "log_habit",
            "description": (
                "Record that the user did a habit, with a number if they give one, e.g. 'meditated this "
                "morning', 'practiced bass for 45 minutes', 'played bass for an hour yesterday', 'read 20 pages', 'I weigh 182'. Use when they "
                "report something they track as a habit, never for a question. Call it for every report: "
                "nothing is saved unless you do."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "name": {"type": "string", "description": "The habit's name, e.g. 'meditate' or 'run'"},
                    "amount": {"type": "number", "description": "Only a number the user said"},
                    "unit": {"type": "string", "description": "The unit the user used, e.g. 'minutes' or 'hours'"},
                    "when": {
                        "type": "string",
                        "description": "Only if not today, as said: 'yesterday', 'saturday' or YYYY-MM-DD",
                    },
                },
                "required": ["name"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "habit_status",
            "description": (
                "Report habits: totals or latest value for ones that count something (e.g. 'how much did "
                "I practice this week?'), streaks and the last 7 days' actual logged/missed dates "
                "for habits being tracked — use this for anything about recent "
                "consistency or patterns (e.g. 'how did I do this week', 'did I "
                "miss meditating on Tuesday'), not just the current streak number. "
                "Omit `name` to list every tracked habit."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "name": {"type": "string", "description": "A specific habit to check, or omit for all"}
                },
                "required": [],
            },
        },
    },
]


HANDLERS = {
    "log_habit": log_habit,
    "habit_status": habit_status,
}


GROUPS: dict[str, list[str]] = {
    "habits": ["log_habit", "habit_status"],
}


KEYWORDS: dict[str, list[str]] = {
    "habits": ["habit", "streak", "meditat", "exercis", "practic", "i weigh"],
}
