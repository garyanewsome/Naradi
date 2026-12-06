import unittest
from unittest import mock

from app import persona, save_guard

MESSAGES = [{"role": "system", "content": "Base."}, {"role": "user", "content": "hi"}]


class PersonaTests(unittest.TestCase):
    def test_off_leaves_the_prompt_alone(self):
        with mock.patch.object(persona.planner_settings, "get_setting", return_value=False):
            self.assertIs(persona.apply(MESSAGES), MESSAGES)

    def test_on_adds_to_a_copy(self):
        with mock.patch.object(persona.planner_settings, "get_setting", return_value=True):
            result = persona.apply(MESSAGES)
        self.assertEqual(result[0]["content"], f"Base.\n\n{persona.PROMPT}")
        self.assertEqual(result[1:], MESSAGES[1:])
        self.assertEqual(MESSAGES[0]["content"], "Base.")

    def test_no_database_means_off(self):
        with mock.patch.object(persona.planner_settings, "get_setting", side_effect=RuntimeError):
            with self.assertLogs("naradi", "ERROR"):
                self.assertIs(persona.apply(MESSAGES), MESSAGES)

    def test_examples_claim_no_save(self):
        for line in persona.PROMPT.splitlines():
            if line.startswith("You: "):
                self.assertFalse(save_guard.claims(line[5:], {"add_task"}), line)


if __name__ == "__main__":
    unittest.main()
