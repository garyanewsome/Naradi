"""Chat tool registry. Each file in this package owns one kind of tool: its
definitions (`TOOLS`), the functions that run them (`HANDLERS`), the groups it
adds (`GROUPS`) and the words that bring those groups into a conversation
(`KEYWORDS`). This file puts them together and picks the tools for a turn.

`search_vault` (semantic) and `list_notes` (structural folder listing) are
deliberately separate tools, not one merged tool: they answer different
question shapes ("what do my notes say about X" vs. "what files exist under
folder X") and RAG can't reliably do the second one.

To add a tool: put its definition and handler in the file for its kind (or a
new file listed below), add its name to a group there, and add the name to
TOOL_ORDER. tests/test_tools_snapshot.py pins names, descriptions, parameters
and order, because the model is tuned to them."""

import logging
import re

from app import chore_chat, habit_chat, show_chat, workout_chat
from app.tools import (
    audio,
    audio_analysis,
    chores,
    habits,
    image,
    memory,
    notes,
    research,
    shows,
    tasks,
    todo,
    vault,
    web,
    workouts,
)

logger = logging.getLogger("naradi")

_MODULES = [vault, memory, image, tasks, habits, chores, workouts, audio, shows, todo, notes, research, audio_analysis, web]

# The order the tool schemas are sent to the model in. It is not grouped by
# file because it is the order the catalog grew in, and it is what the model
# was tuned against.
TOOL_ORDER = [
    "search_vault",
    "list_notes",
    "generate_image",
    "save_project_memory",
    "recall_project_memory",
    "add_task",
    "list_tasks",
    "complete_task",
    "log_habit",
    "habit_status",
    "log_chore",
    "chore_status",
    "add_chore",
    "daily_numbers",
    "lift_history",
    "activity_totals",
    "start_audio_job",
    "audio_job_status",
    "cancel_audio_job",
    "show_status",
    "update_show",
    "add_show",
    "add_todo_item",
    "list_todo_items",
    "complete_todo_item",
    "add_scratch_note",
    "search_scratch_notes",
    "list_recent_scratch_notes",
    "research_repo",
    "forget_repo",
    "write_vault_note",
    "save_scratch_note_to_vault",
    "log_to_daily_note",
    "add_to_backlog",
    "read_daily_note",
    "read_vault_note",
    "suggest_vault_edit",
    "read_attachment",
    "analyze_chords",
    "pod_go_models",
    "web_search",
    "read_webpage",
    "transcribe_melody",
    "suggest_pod_go_tone",
]

_DEFINITIONS = {t["function"]["name"]: t for m in _MODULES for t in m.TOOLS}
TOOLS = [_DEFINITIONS[name] for name in TOOL_ORDER]

_HANDLERS = {name: handler for m in _MODULES for name, handler in m.HANDLERS.items()}
TOOL_HANDLERS = {name: _HANDLERS[name] for name in TOOL_ORDER}

TOOL_GROUPS: dict[str, list[str]] = {group: names for m in _MODULES for group, names in m.GROUPS.items()}
GROUP_KEYWORDS: dict[str, list[str]] = {group: words for m in _MODULES for group, words in m.KEYWORDS.items()}

# --- Dynamic tool scoping -------------------------------------------------
# Every tool's JSON schema goes into the model's own prompt context on
# every single call — that's how OpenAI-style function calling works
# regardless of whether the tool is implemented here or fetched from an
# MCP server; moving tools to a server doesn't shrink what has to be
# described to the model. At the full 23-tool catalog, confirmed live:
# analyze_chords' short result answers fine, but suggest_pod_go_tone's
# chunkier one reliably broke gemma4:12b's ability to continue the
# conversation (it either fell back to a generic greeting or hallucinated
# a call to an unrelated tool). Cutting the *number of tool schemas
# actually sent on a given turn* is the fix that matters, not where the
# Python code implementing them lives.
#
# Keyword-matched against recent message text, not a second LLM call — a
# router model call would add latency and its own failure mode, ironically
# the same kind of unreliability this exists to work around. False
# negatives (a real request whose wording doesn't hit any keyword) just
# mean the model answers without that tool this turn, same as if the tool
# never existed at all — a much milder failure than the full-catalog
# hallucinated-tool-call behavior this replaces.


def with_audio_tools(chosen: list[dict], latest: str) -> list[dict]:
    """`chosen` plus the audio job tools (and cancel, if that's what is asked)."""
    wanted = {t["function"]["name"] for t in chosen} | set(TOOL_GROUPS["audio_jobs"])
    if re.search(r"\b(cancel|stop|abort|kill)\b", latest.lower()):
        wanted |= set(TOOL_GROUPS["audio_cancel"])
    return [t for t in TOOLS if t["function"]["name"] in wanted]


def select_tools(recent_texts: list[str], has_attachments: bool) -> list[dict]:
    """Picks the subset of TOOLS whose group matches recent conversation
    text, instead of always sending the full catalog. `recent_texts` is
    typically [previous assistant reply, current user message] — checking
    the prior turn too catches a short follow-up ("yes, add it") that has
    no keywords of its own but responds to something the assistant just
    proposed. `has_attachments` is checked separately (not keyword-based)
    since it's a hard fact about the conversation, not a guess."""
    haystack = " ".join(t.lower() for t in recent_texts if t)
    matched_groups = {group for group, keywords in GROUP_KEYWORDS.items() if any(kw in haystack for kw in keywords)}
    if has_attachments:
        matched_groups.add("attachments")
    # Words like "split" and "song" are too common to go on alone.
    if re.search(r"\bstems?\b|\bmidi\b|audio (job|inbox)|audioforge|demucs", haystack):
        matched_groups.add("audio_jobs")
        if re.search(r"\b(cancel|stop|abort|kill)\b", haystack):
            matched_groups.add("audio_cancel")
    # Chores are named by the user, so their own words are keywords too.
    if "chores" not in matched_groups:
        try:
            if chore_chat.mentions_a_chore(haystack):
                matched_groups.add("chores")
        except Exception:
            # The planner database is optional for chat.
            logger.exception("Couldn't check the message against the chore names")
    # Offered only when adding is actually being talked about. With it always
    # available the model added a chore nobody asked for after a failed log.
    if "chores" in matched_groups and re.search(r"\b(add|track)\b|new chore", haystack):
        matched_groups.add("chore_add")
    if "workouts" not in matched_groups:
        try:
            if re.search(r"\b(pr|prs|pb|pbs)\b", haystack) or workout_chat.mentions(haystack):
                matched_groups.add("workouts")
        except Exception:
            logger.exception("Couldn't check the message against the workout log")
    if "habits" not in matched_groups:
        try:
            if habit_chat.mentions(haystack):
                matched_groups.add("habits")
        except Exception:
            logger.exception("Couldn't check the message against the habit names")
    # Titles on the watch list are keywords too ("finished Dark Matter").
    if "shows" not in matched_groups:
        try:
            if show_chat.mentions_a_title(haystack):
                matched_groups.add("shows")
        except Exception:
            logger.exception("Couldn't check the message against the watch list")
    if "shows" in matched_groups and re.search(r"\b(add|put|recommend\w*|suggested)\b|\b(told|says|said)\b.{0,40}\bwatch\b", haystack):
        matched_groups.add("show_add")
    # "Add X to my list" could be either kind of list, so offer both.
    if "show_add" in matched_groups and "my list" in haystack:
        matched_groups.add("todo")
    matched_names = {name for group in matched_groups for name in TOOL_GROUPS[group]}
    return [t for t in TOOLS if t["function"]["name"] in matched_names]
