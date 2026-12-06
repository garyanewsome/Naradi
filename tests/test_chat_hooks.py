"""chat.py runs each domain's per-turn hooks from one list. These pin that the
list does what chat.py used to do inline."""

import contextvars
import unittest
from unittest import mock

from app import audio_jobs, chat_hooks, habit_chat, show_chat
from app.chat_domains import DOMAINS


class DomainListTests(unittest.TestCase):
    def setUp(self):
        # The hooks set context variables other tests read; keep them in a copy.
        context = contextvars.copy_context()
        self.run_in = context.run

    def test_order_is_the_order_notes_were_always_added(self):
        self.assertEqual([d.name for d in DOMAINS], [
            "the workout log", "the daily numbers", "the habits", "the watch list", "the audio jobs",
        ])

    def test_begin_turn_sets_the_same_state_as_before(self):
        def check():
            habit_chat.saved.set({"stale"})
            chat_hooks.begin_turn(DOMAINS, "one two three", "three")
            self.assertEqual((show_chat.said.get(), show_chat.latest.get()), ("one two three", "three"))
            self.assertEqual((habit_chat.latest.get(), habit_chat.saved.get()), ("three", set()))
            self.assertEqual((audio_jobs.said.get(), audio_jobs.latest.get(), audio_jobs.tried.get()),
                             ("one two three", "three", set()))
        self.run_in(check)

    def test_retry_only_clears_what_was_saved(self):
        def check():
            habit_chat.saved.set({"Stretch"})
            show_chat.latest.set("kept")
            chat_hooks.retry(DOMAINS)
            self.assertEqual(habit_chat.saved.get(), set())
            self.assertEqual(show_chat.latest.get(), "kept")
        self.run_in(check)


class NoteTests(unittest.TestCase):
    def hooks(self, *notes):
        def make(i, note):
            def report(text):
                if isinstance(note, Exception):
                    raise note
                return note
            return chat_hooks.Hooks(f"d{i}", report_note=report)
        return [make(i, n) for i, n in enumerate(notes)]

    def test_notes_come_in_domain_order_and_skip_empty(self):
        self.assertEqual(chat_hooks.report_notes(self.hooks("a", None, "c"), "x"), ["a", "c"])

    def test_a_failing_note_is_skipped_not_fatal(self):
        with self.assertLogs("naradi", "ERROR"):
            notes = chat_hooks.report_notes(self.hooks("a", RuntimeError("db down"), "c"), "x")
        self.assertEqual(notes, ["a", "c"])

    def test_hooks_without_parts_are_fine(self):
        bare = [chat_hooks.Hooks("bare")]
        chat_hooks.begin_turn(bare, "a", "b")
        chat_hooks.retry(bare)
        self.assertEqual(chat_hooks.report_notes(bare, "x"), [])

    def test_real_notes(self):
        with mock.patch.object(habit_chat, "mentions", return_value=False):
            notes = chat_hooks.report_notes(DOMAINS, "I weigh 180 today")
        self.assertTrue(any("can't save that from chat" in n for n in notes))


if __name__ == "__main__":
    unittest.main()
