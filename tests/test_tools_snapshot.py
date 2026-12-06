"""The chat model is tuned to the exact tool names, descriptions, parameters,
their order, and which tools each kind of message brings along. This pins all
of it, so reorganising the tools code can't change what the model sees.

If a change is deliberate, regenerate the file:
    python -m tests.test_tools_snapshot --write
"""

import json
import sys
import unittest
from pathlib import Path
from unittest import mock

from app import tools

SNAPSHOT = Path(__file__).with_name("tools_snapshot.json")

# One message per keyword group, plus the odd cases select_tools handles in code.
PROMPTS = [
    ("what do my notes say about reverb", False),
    ("log this to my journal", False),
    ("add a coding task to the backlog", False),
    ("save to project memory for the vst", False),
    ("add a task to the board", False),
    ("did I hit my streak", False),
    ("add milk to the grocery todo", False),
    ("I dusted the fans", False),
    ("add a chore to track", False),
    ("I'm watching episode 3", False),
    ("add Dark Matter to my list", False),
    ("what was my bench personal best at the gym", False),
    ("how many calories and protein yesterday", False),
    ("jot this down in scratch", False),
    ("clone the repo on github", False),
    ("draw me a picture", False),
    ("what chords are in that song", False),
    ("a guitar tone like this, pod go patch", False),
    ("search the web for the latest news", False),
    ("split the stems on this song", False),
    ("cancel the stems job", False),
    ("hello there", False),
    ("hello there", True),
]


def current() -> dict:
    with mock.patch.object(tools.chore_chat, "mentions_a_chore", return_value=False), \
         mock.patch.object(tools.workout_chat, "mentions", return_value=False), \
         mock.patch.object(tools.habit_chat, "mentions", return_value=False), \
         mock.patch.object(tools.show_chat, "mentions_a_title", return_value=False):
        selected = {f"{text} | attachments={has}": [t["function"]["name"] for t in tools.select_tools([text], has)]
                    for text, has in PROMPTS}
        with_audio = {
            text: [t["function"]["name"] for t in tools.with_audio_tools([], text)]
            for text in ("split this", "cancel it please")
        }
    return {
        "tools": tools.TOOLS,  # a list: the order is what the model sees
        "handlers": sorted(tools.TOOL_HANDLERS),
        "groups": tools.TOOL_GROUPS,
        "keywords": tools.GROUP_KEYWORDS,
        "selected": selected,
        "with_audio_tools": with_audio,
    }


class ToolSnapshotTests(unittest.TestCase):
    def test_matches_snapshot(self):
        saved = json.loads(SNAPSHOT.read_text())
        live = json.loads(json.dumps(current()))
        for key in saved:
            with self.subTest(part=key):
                self.assertEqual(live[key], saved[key])
        self.assertEqual(set(live), set(saved))

    def test_every_tool_has_a_handler_and_a_group(self):
        names = [t["function"]["name"] for t in tools.TOOLS]
        self.assertEqual(len(names), len(set(names)))
        self.assertEqual(sorted(names), sorted(tools.TOOL_HANDLERS))
        grouped = {name for members in tools.TOOL_GROUPS.values() for name in members}
        self.assertEqual(grouped - set(names), set())
        self.assertEqual(set(tools.GROUP_KEYWORDS) - set(tools.TOOL_GROUPS), set())


if __name__ == "__main__":
    if "--write" in sys.argv:
        SNAPSHOT.write_text(json.dumps(current(), indent=1, sort_keys=False) + "\n")
        print("wrote", SNAPSHOT)
    else:
        unittest.main()
