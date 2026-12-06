"""Fitness numbers: daily weight and food, lifts, activities."""

from app import daily_chat, workout_chat


def daily_numbers(period: str | None = None) -> str:
    return daily_chat.numbers(period)


def lift_history(exercise: str | None = None) -> str:
    return workout_chat.lifts(exercise)


def activity_totals(activity: str | None = None, period: str | None = None) -> str:
    return workout_chat.activity_totals(activity, period)


TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "daily_numbers",
            "description": (
                "The user's body weight, weight trend, calories eaten and burned, deficit or surplus, and "
                "protein, carbs and fat from their Fitness log, e.g. 'what's my weight trend?', 'how was my "
                "protein last week?' or 'what did I eat yesterday?'. Body weight, not weights lifted. Use "
                "this, not the vault or habits. Read-only. Answer only with the numbers returned, don't work "
                "any out yourself, and say when a day's numbers are only 'so far'."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "period": {
                        "type": "string",
                        "description": (
                            "Only if the user names one: 'today', 'yesterday', a weekday, 'this week', "
                            "'last week', 'this month', 'last month', 'this year' or 'last N days'. Omit for "
                            "the overview with the weight trend."
                        ),
                    }
                },
                "required": [],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "lift_history",
            "description": (
                "The user's logged weight lifting at the gym: when they last did an exercise, what they lifted, "
                "and their personal best, e.g. 'when did I last bench?', 'what's my best leg press?' or 'what "
                "are my PRs?' (PR means personal record here). Use this, not the vault, for lifting. Omit "
                "`exercise` for the latest gym days and all personal bests. Read-only: it can't record "
                "anything. Answer with the dates and numbers returned; don't work any out yourself."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "exercise": {"type": "string", "description": "The exercise in the user's words, or omit"}
                },
                "required": [],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "activity_totals",
            "description": (
                "Totals for logged activities such as walks: times, minutes and miles, e.g. 'how far have "
                "I walked this week?' or 'when was my last walk?'. Read-only: chat can't record an "
                "activity, so if the user reports one, say to add it with the + button on the Fitness "
                "page. Answer with the totals returned; don't add them up yourself."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "activity": {"type": "string", "description": "e.g. 'walk'. Omit for every activity."},
                    "period": {
                        "type": "string",
                        "description": (
                            "Only if the user names one: 'today', 'yesterday', 'this week', 'last week', "
                            "'this month', 'last month', 'this year', 'all time' or 'last N days'"
                        ),
                    },
                },
                "required": [],
            },
        },
    },
]


HANDLERS = {
    "daily_numbers": daily_numbers,
    "lift_history": lift_history,
    "activity_totals": activity_totals,
}


GROUPS: dict[str, list[str]] = {
    "nutrition": ["daily_numbers"],
    "workouts": ["lift_history", "activity_totals"],
}


KEYWORDS: dict[str, list[str]] = {
    "nutrition": [
        "weigh", "weight", "calorie", "protein", "carb", "macro", "deficit", "surplus", "burned", "did i eat",
        "i ate",
    ],
    "workouts": [
        "workout", "work out", "worked out", "gym", "lift", "personal best", "personal record", "bench", "squat",
        "deadlift", "dead lift", "curl", "walk", "miles", "my activit", "training volume", "leg press",
        "pull up", "pullup", "push up", "shrug", "lateral raise", "extensions", "my max", "1rm",
    ],
}
