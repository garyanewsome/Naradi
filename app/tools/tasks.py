"""The quadrant task board."""

from app.planner import tasks as planner_tasks


QUADRANT_LABELS = {
    "do": "TODO",
    "schedule": "Schedule / plan",
    "next": "NEXT",
    "backlog": "Backlog",
}


def add_task(title: str, quadrant: str, due_date: str | None = None) -> str:
    task = planner_tasks.create_task(title, quadrant=quadrant, due_date=due_date)
    return f"Added task #{task['id']}: \"{task['title']}\" ({QUADRANT_LABELS[task['quadrant']]})."


def list_tasks(status: str = "open") -> str:
    tasks = planner_tasks.list_tasks(status=status)
    if not tasks:
        return f"No {status} tasks."
    lines = []
    for task in tasks:
        due = f" (due {task['due_date']})" if task["due_date"] else ""
        lines.append(f"#{task['id']} {task['title']} [{QUADRANT_LABELS[task['quadrant']]}]{due}")
    return "\n".join(lines)


def complete_task(title: str) -> str:
    matches = planner_tasks.find_open_tasks_by_title(title)
    if not matches:
        return f"No open task matching \"{title}\" found."
    if len(matches) > 1:
        options = "\n".join(f"#{m['id']} {m['title']}" for m in matches)
        return f"Multiple open tasks match \"{title}\" — which one?\n{options}"
    planner_tasks.complete_task(matches[0]["id"])
    return f"Marked \"{matches[0]['title']}\" done."


TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "add_task",
            "description": (
                "Add a to-do item to one of four quadrants. Use whenever the user "
                "asks to add/remember a task or to-do, picking the quadrant that "
                "best fits from context if the user doesn't say explicitly."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "title": {"type": "string", "description": "Short description of the task"},
                    "quadrant": {
                        "type": "string",
                        "enum": ["do", "schedule", "next", "backlog"],
                        "description": (
                            "'do' = do first, time-sensitive and matters now. "
                            "'schedule' = matters but isn't urgent, plan time for it. "
                            "'next' = urgent but low-stakes, a quick thing to knock out. "
                            "'backlog' = neither urgent nor important, someday/maybe."
                        ),
                    },
                    "due_date": {
                        "type": "string",
                        "description": "Due date in YYYY-MM-DD format, if the user gave one",
                    },
                },
                "required": ["title", "quadrant"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "list_tasks",
            "description": (
                "List to-do items, with which quadrant each is in. Use for 'what's "
                "on my plate', 'what do I need to do', or questions about the "
                "quadrant board. Defaults to open tasks only."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "status": {
                        "type": "string",
                        "enum": ["open", "done"],
                        "description": "Which tasks to list (default: open)",
                    }
                },
                "required": [],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "complete_task",
            "description": (
                "Mark a to-do item done, matched by title text (partial match is "
                "fine). Use when the user says they finished, did, or completed "
                "something that sounds like a tracked task."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "title": {"type": "string", "description": "The task's title, or a fragment of it"}
                },
                "required": ["title"],
            },
        },
    },
]


HANDLERS = {
    "add_task": add_task,
    "list_tasks": list_tasks,
    "complete_task": complete_task,
}


GROUPS: dict[str, list[str]] = {
    "board": ["add_task", "list_tasks", "complete_task"],
}


KEYWORDS: dict[str, list[str]] = {
    "board": ["board", "task", "quadrant", "backlog"],
}
