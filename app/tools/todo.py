"""Todo lists."""

from app import due_dates
from app.planner import core
from app.planner import todo as planner_todo


_WEEKDAY_NAMES = {1: "Monday", 2: "Tuesday", 3: "Wednesday", 4: "Thursday", 5: "Friday", 6: "Saturday", 7: "Sunday"}


def add_todo_item(
    text: str,
    list_name: str | None = None,
    recurrence_days: int | None = None,
    recurrence_weekdays: str | None = None,
    due: str | None = None,
) -> str:
    due_date = None
    if due and str(due).strip():
        # Checked before anything is saved: an item the user dated must not land undated.
        try:
            due_date = due_dates.parse_due(due, core._today())
        except ValueError as exc:
            return f"NOT ADDED. Nothing was saved: {exc}. Ask the user which day they mean."
    todo_list = planner_todo.get_or_create_todo_list(list_name or "General")
    item = planner_todo.create_todo_item(
        todo_list["id"], text, recurrence_days=recurrence_days, recurrence_weekdays=recurrence_weekdays,
        due_date=due_date.isoformat() if due_date else None,
    )
    if recurrence_days:
        suffix = f" — repeats every {recurrence_days} days"
    elif recurrence_weekdays:
        names = [_WEEKDAY_NAMES[int(d)] for d in recurrence_weekdays.split(",") if d]
        suffix = f" — repeats every {', '.join(names)}"
    else:
        suffix = ""
    if due_date:
        suffix += f", due {due_date:%A %B %-d, %Y}"
    return f"Added \"{item['text']}\" to \"{todo_list['name']}\"{suffix}."


def _format_todo_item(item: dict, with_list: bool) -> str:
    due = f" (due {item['due_date']})" if item.get("due_date") else ""
    prefix = f"[{item['list_name']}] " if with_list else ""
    return f"{prefix}{item['text']}{due}"


def list_todo_items(list_name: str | None = None) -> str:
    if list_name:
        todo_list = planner_todo.find_todo_list_by_name(list_name)
        if not todo_list:
            return f"No todo list matching \"{list_name}\" found."
        items = [i for i in planner_todo.list_todo_items(todo_list["id"]) if not i["done"]]
        if not items:
            return f"Nothing open on \"{todo_list['name']}\"."
        lines = [_format_todo_item({**i, "list_name": todo_list["name"]}, with_list=False) for i in items]
        return f"\"{todo_list['name']}\":\n" + "\n".join(f"- {line}" for line in lines)

    items = planner_todo.list_all_open_todo_items()
    if not items:
        return "Nothing on any todo list."
    return "\n".join(f"- {_format_todo_item(i, with_list=True)}" for i in items)


def complete_todo_item(text: str, list_name: str | None = None) -> str:
    list_id = None
    if list_name:
        todo_list = planner_todo.find_todo_list_by_name(list_name)
        if not todo_list:
            return f"No todo list matching \"{list_name}\" found."
        list_id = todo_list["id"]

    matches = planner_todo.find_open_todo_items_by_text(text, list_id=list_id)
    if not matches:
        return f"No open item matching \"{text}\" found."
    if len(matches) > 1:
        options = "\n".join(f"- {m['text']} [{m['list_name']}]" for m in matches)
        return f"Multiple items match \"{text}\" — which one?\n{options}"
    updated = planner_todo.update_todo_item(matches[0]["id"], done=True)
    # A recurring item doesn't stay checked off — it's reset to open with
    # the next due date. Say so, rather than a flat "checked off" that
    # would misleadingly suggest it's gone from the list for good.
    if updated["recurrence_days"]:
        return f"Checked off \"{matches[0]['text']}\" — repeats every {updated['recurrence_days']} days, next due {updated['due_date']}."
    return f"Checked off \"{matches[0]['text']}\" on \"{matches[0]['list_name']}\"."


TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "add_todo_item",
            "description": (
                "Add an item to a plain everyday to-do list (groceries, errands, "
                "life stuff) — a different thing from add_task, which is for "
                "\"The Board\" (the music-production/dev task board). Use this "
                "one for casual 'add X to my list' requests that aren't project "
                "work. If the named list doesn't exist yet it's created; if the user doesn't "
                "name a list, it goes on \"General\". For something that repeats on a "
                "fixed interval ('remind me to take out the trash every 3 days', "
                "'water the plants weekly'), set recurrence_days. For something that "
                "repeats on specific days of the week ('every Monday and Thursday', "
                "'gym on weekdays'), set recurrence_weekdays instead. Only set one of "
                "the two. Either way, checking the item off resets it to open with the "
                "due date pushed to the next occurrence, instead of leaving it checked "
                "off for good. If they give a day it's due ('by Friday', 'due Dec 15', 'tomorrow', "
                "'in 3 days'), pass it as `due`, exactly as they said it."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "text": {"type": "string", "description": "The item to add"},
                    "list_name": {
                        "type": "string",
                        "description": "Which list, e.g. 'groceries' or 'errands' (fuzzy match; omit for the general list)",
                    },
                    "due": {
                        "type": "string",
                        "description": (
                            "The day it's due, as the user said it: 'tomorrow', 'friday', 'next friday', "
                            "'in 3 days', 'dec 15' or YYYY-MM-DD. Omit if they gave no day."
                        ),
                    },
                    "recurrence_days": {
                        "type": "integer",
                        "description": "Fixed-interval recurrence, in days (1 for daily, 7 for weekly, etc.) — omit for a normal one-off item, or if using recurrence_weekdays instead.",
                    },
                    "recurrence_weekdays": {
                        "type": "string",
                        "description": "Specific-weekday recurrence: comma-separated ISO weekday numbers, 1=Monday through 7=Sunday (e.g. '1,3,5' for Mon/Wed/Fri, '1,2,3,4,5' for weekdays). Omit for a normal one-off item, or if using recurrence_days instead.",
                    },
                },
                "required": ["text"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "list_todo_items",
            "description": (
                "List open (not checked off) items from the everyday to-do lists. "
                "Use for 'what's on my todo/grocery/errands list' — not for "
                "\"The Board\", use list_tasks for that. Omit list_name to see "
                "everything across all lists."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "list_name": {"type": "string", "description": "A specific list to check (fuzzy match), or omit for all"}
                },
                "required": [],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "complete_todo_item",
            "description": (
                "Check an item off an everyday to-do list, matched by its text "
                "(partial match is fine). Use when the user says they picked up, "
                "did, or finished something that sounds like a todo-list item, "
                "not \"The Board\" — use complete_task for that instead."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "text": {"type": "string", "description": "The item's text, or a fragment of it"},
                    "list_name": {"type": "string", "description": "Which list to look in (fuzzy match), if known — helps disambiguate"},
                },
                "required": ["text"],
            },
        },
    },
]


HANDLERS = {
    "add_todo_item": add_todo_item,
    "list_todo_items": list_todo_items,
    "complete_todo_item": complete_todo_item,
}


GROUPS: dict[str, list[str]] = {
    "todo": ["add_todo_item", "list_todo_items", "complete_todo_item"],
}


KEYWORDS: dict[str, list[str]] = {
    "todo": ["todo", "to-do", "to do", "grocery", "groceries", "errand", "remind me", "checklist"],
}
