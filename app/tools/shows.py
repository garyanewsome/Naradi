"""The entertainment watch list."""

from app import show_chat


def show_status(title: str | None = None) -> str:
    return show_chat.status(title)


def update_show(title: str | None = None, season: int | None = None, episode: int | None = None,
                status: str | None = None, finished_season: int | None = None, group: str | None = None) -> str:
    return show_chat.update(title, season, episode, status, finished_season, group)


def add_show(title: str, kind: str = "tv", status: str | None = None, season: int | None = None,
             episode: int | None = None, recommended_by: str | None = None, group: str | None = None) -> str:
    return show_chat.add(title, kind, status, season, episode, recommended_by, group)


TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "show_status",
            "description": (
                "The user's TV and movie list: what they're watching, where they are in it, what's coming "
                "back, what others recommended and what they want to watch, e.g. 'what was I watching?' or 'when is 3 Body Problem "
                "back?'. Omit `title` for the whole list. Answer only from what is returned."
            ),
            "parameters": {
                "type": "object",
                "properties": {"title": {"type": "string", "description": "One title, or omit for all"}},
                "required": [],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "update_show",
            "description": (
                "Save the user's progress in a TV show or movie, e.g. 'I'm on episode 4', 'finished Dark "
                "Matter', 'I started Silicon Valley', 'pausing Devs', 'watched another episode'. Call it every "
                "time they report watching something, even straight after an earlier update and even with no "
                "title: nothing is saved unless you call it. Also call it to move a title, e.g. 'add it to "
                "my want to watch list' for a recommended one. Never call it for a question."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "title": {
                        "type": "string",
                        "description": "The title as the user said it. Omit if they didn't name one; don't guess.",
                    },
                    "season": {"type": "integer", "description": "Only if the user says a season number"},
                    "episode": {"type": "integer", "description": "Only if the user says an episode number"},
                    "finished_season": {
                        "type": "integer",
                        "description": "The season they say they finished, when the show isn't over",
                    },
                    "status": {
                        "type": "string",
                        "enum": ["watching", "done", "paused", "want", "waiting", "recommended"],
                        "description": (
                            "'done' means finished the whole show or movie; for one season use "
                            "finished_season instead. Omit when they only give a season or episode."
                        ),
                    },
                    "group": {
                        "type": "string",
                        "description": "A group to put the title in, e.g. 'NCIS', only if the user names one",
                    },
                },
                "required": [],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "add_show",
            "description": (
                "Add a TV show or movie to the user's watch list. Only for things to watch, and only when "
                "they ask for it to be added or say someone recommended it to them (e.g. 'Sam recommended "
                "Severance' or 'my brother told me to watch Arrival': add those straight away as recommended, "
                "without asking first. Never add your own suggestions. Groceries and to-dos go on to-do lists."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "title": {"type": "string"},
                    "kind": {"type": "string", "enum": ["tv", "movie"]},
                    "status": {
                        "type": "string",
                        "enum": ["want", "watching", "recommended"],
                        "description": (
                            "'recommended' when someone else suggested it; 'watching' only if they say "
                            "they've started it; otherwise 'want'"
                        ),
                    },
                    "season": {"type": "integer", "description": "Only if the user said where they are"},
                    "episode": {"type": "integer", "description": "Only if the user said where they are"},
                    "recommended_by": {"type": "string", "description": "Who suggested it, only if the user says"},
                    "group": {
                        "type": "string",
                        "description": "A group to put it in, e.g. 'NCIS', only if the user names one",
                    },
                },
                "required": ["title", "kind"],
            },
        },
    },
]


HANDLERS = {
    "show_status": show_status,
    "update_show": update_show,
    "add_show": add_show,
}


GROUPS: dict[str, list[str]] = {
    "shows": ["show_status", "update_show"],
    "show_add": ["add_show"],
}


KEYWORDS: dict[str, list[str]] = {
    "shows": [
        "episode", "season", "watching", "watched", "to watch", "watch list", "watchlist", "movie", "tv show",
        "series", "entertainment", "my list", "recommend", "should watch",
    ],
}
