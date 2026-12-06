"""What each domain chat module (shows, habits, workouts, daily numbers, audio
jobs) does around a chat turn, so chat.py doesn't have to know about them.

A domain exposes a `HOOKS = Hooks(...)`; app/chat_domains.py lists them in the
order they run. All three parts are optional:

  begin_turn(said, latest)  set per-turn state. `said` is what the user typed
                            in their last few messages, `latest` the newest.
  retry()                   reset state before the one retry after a claimed
                            save that never happened.
  report_note(latest)       a sentence to add to the system prompt, or None.
"""

import logging
from collections.abc import Callable
from dataclasses import dataclass

logger = logging.getLogger("naradi")


@dataclass(frozen=True)
class Hooks:
    name: str
    begin_turn: Callable[[str, str], None] | None = None
    retry: Callable[[], None] | None = None
    report_note: Callable[[str], str | None] | None = None


def begin_turn(domains: list[Hooks], said: str, latest: str) -> None:
    for domain in domains:
        if domain.begin_turn:
            domain.begin_turn(said, latest)


def retry(domains: list[Hooks]) -> None:
    for domain in domains:
        if domain.retry:
            domain.retry()


def report_notes(domains: list[Hooks], latest: str) -> list[str]:
    """The notes for this message, in domain order. One that fails (the
    planner database is optional for chat) is logged and skipped."""
    notes = []
    for domain in domains:
        if not domain.report_note:
            continue
        try:
            note = domain.report_note(latest)
        except Exception:
            logger.exception("Couldn't check the message against %s", domain.name)
            continue
        if note:
            notes.append(note)
    return notes
