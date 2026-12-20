"""Weigh-ins read from Otrera, with its answers made up."""

import unittest
from unittest import mock

import httpx

from app import otrera_weights


def item(on, home=None, pf=None, unit="lb"):
    weight = lambda value: None if value is None else {"value": value, "unit": unit}
    return {"date": on, "home": weight(home), "pf": weight(pf), "home_note": None, "pf_note": "n"}


class OtreraWeightTests(unittest.TestCase):
    def setUp(self):
        otrera_weights.reset()
        self.addCleanup(otrera_weights.reset)
        patcher = mock.patch.object(otrera_weights, "OTRERA_TOKEN", "secret")
        patcher.start()
        self.addCleanup(patcher.stop)

    def answers(self, *pages):
        responses = [mock.Mock(**{"json.return_value": page}) for page in pages]
        return mock.patch.object(otrera_weights.httpx, "get", side_effect=responses)

    def test_every_page_in_pounds(self):
        with self.answers(
            {"items": [item("2026-12-02", home=221.4)], "next_page": "2"},
            {"items": [item("2026-12-01", pf=100, unit="kg")], "next_page": None},
        ) as get:
            found, why = otrera_weights.read()
            self.assertEqual(otrera_weights.read(), (found, why))  # kept for a moment
        self.assertEqual(get.call_count, 2)
        self.assertIsNone(why)
        self.assertEqual(found["2026-12-02"]["weight"], 221.4)
        self.assertEqual(found["2026-12-01"], {"weight": None, "weight_pf": 220.46, "weight_note": None, "weight_pf_note": "n"})

    def test_says_why_it_cannot_be_read(self):
        with mock.patch.object(otrera_weights.httpx, "get", side_effect=httpx.ConnectError("x")):
            self.assertEqual(otrera_weights.read(), (None, "Otrera couldn't be reached"))
        with mock.patch.object(otrera_weights, "OTRERA_TOKEN", ""):
            self.assertIsNone(otrera_weights.read()[0])


if __name__ == "__main__":
    unittest.main()
