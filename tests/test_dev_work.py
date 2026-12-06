import unittest
from datetime import date
from unittest import mock

from app import dev_work

LOG = """### Naradi: Trackers, drag and drop

Worked with Claude. Everything below is merged.

- **Trackers page.** Habits renamed to [Trackers](http://x) (UI only).
- Second bullet.

### Second piece

- `Code` and [[Note|alias]].

**Still worth doing:** more.
"""


class ParseTests(unittest.TestCase):
    def test_titles_and_first_bullet(self):
        self.assertEqual(
            dev_work.parse(LOG),
            [
                {"title": "Naradi: Trackers, drag and drop", "detail": "Trackers page. Habits renamed to Trackers (UI only)."},
                {"title": "Second piece", "detail": "Code and alias."},
            ],
        )

    def test_long_detail_is_cut(self):
        item = dev_work.parse("### T\n- " + "word " * 100)[0]
        self.assertTrue(item["detail"].endswith("…"))
        self.assertLessEqual(len(item["detail"]), dev_work.DETAIL_CHARS)

    def test_no_headings(self):
        self.assertEqual(dev_work.parse("just text\n- a bullet"), [])


class FetchTests(unittest.TestCase):
    def reply(self, notes):
        response = mock.Mock()
        response.json.return_value = {"notes": notes}
        return mock.patch.object(dev_work.httpx, "post", return_value=response)

    def test_reads_both_folders_in_date_order(self):
        notes = {
            "10 Development/Overnight Reports/2026-11-16.md": "### Release\n- Built.",
            "10 Development/Work Logs/2026-11-16.md": "### Fitness\n- Tabs.",
            "10 Development/Work Logs/2026-11-15.md": "### Earlier\n",
        }
        with self.reply(notes) as post:
            found = dev_work.fetch(date(2026, 11, 15))
        self.assertEqual(len(post.call_args.kwargs["json"]["paths"]), 14)
        self.assertEqual(
            [(e["date"], e["kind"], e["title"]) for e in found],
            [("2026-11-15", "dev", "Earlier"), ("2026-11-16", "dev", "Fitness"), ("2026-11-16", "overnight", "Release")],
        )

    def test_unreachable_vault_gives_nothing(self):
        with mock.patch.object(dev_work.httpx, "post", side_effect=OSError("down")):
            self.assertEqual(dev_work.fetch(date(2026, 11, 15)), [])


if __name__ == "__main__":
    unittest.main()
