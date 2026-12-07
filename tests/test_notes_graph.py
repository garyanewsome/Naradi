import unittest
from unittest import mock

import httpx
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app import notes_graph

GRAPH = {"nodes": [{"id": "a.md", "title": "a", "folder": "", "degree": 0}], "edges": []}


class NotesGraphTests(unittest.TestCase):
    def setUp(self):
        notes_graph._cache.clear()
        app = FastAPI()
        app.include_router(notes_graph.router)
        self.client = TestClient(app)

    def reply(self, status=200):
        response = mock.Mock(status_code=status)
        response.json.return_value = GRAPH
        response.raise_for_status.side_effect = None
        return response

    def test_fetches_once_then_serves_from_the_cache(self):
        with mock.patch.object(notes_graph.httpx, "get", return_value=self.reply()) as get:
            first = self.client.get("/notes-graph").json()
            self.client.get("/notes-graph")
        self.assertEqual(first, GRAPH)
        self.assertEqual(get.call_count, 1)
        self.assertEqual(get.call_args.kwargs["params"], {"neighbours": 3, "min_similarity": 0.6})

    def test_other_settings_are_fetched_separately(self):
        with mock.patch.object(notes_graph.httpx, "get", return_value=self.reply()) as get:
            self.client.get("/notes-graph")
            self.client.get("/notes-graph?neighbours=5")
        self.assertEqual(get.call_count, 2)

    def test_old_athenaeum_says_so(self):
        with mock.patch.object(notes_graph.httpx, "get", return_value=self.reply(404)):
            response = self.client.get("/notes-graph")
        self.assertEqual(response.status_code, 503)
        self.assertIn("needs updating", response.json()["detail"])

    def test_unreachable_athenaeum(self):
        with mock.patch.object(notes_graph.httpx, "get", side_effect=httpx.ConnectError("down")):
            response = self.client.get("/notes-graph")
        self.assertEqual(response.status_code, 502)


if __name__ == "__main__":
    unittest.main()
