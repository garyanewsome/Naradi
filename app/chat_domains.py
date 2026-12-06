"""The domains chat.py runs around each turn, in order. The order matters only
for the notes added to the system prompt. A new domain is one line here."""

from app import audio_jobs, daily_chat, habit_chat, show_chat, workout_chat

DOMAINS = [
    workout_chat.HOOKS,
    daily_chat.HOOKS,
    habit_chat.HOOKS,
    show_chat.HOOKS,
    audio_jobs.HOOKS,
]
