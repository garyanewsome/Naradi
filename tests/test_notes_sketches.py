import os
import unittest
from unittest import mock

TEST_DB_URL = os.environ.get("PLANNER_TEST_DB_URL")
if TEST_DB_URL:
    os.environ["PLANNER_DB_URL"] = TEST_DB_URL

from fastapi import FastAPI
from fastapi.testclient import TestClient

from app import note_export
from app.planner import core, notes, notes_routes, sketches
from app.tools import select_tools
from app.tools import notes as note_tools


class PureTests(unittest.TestCase):
    def test_sticky_wording_brings_the_note_tools(self):
        for said in ("make a sticky: fuzz first", "take a note", "make a note of this", "note to self, call Sam", "jot this down"):
            names = [t["function"]["name"] for t in select_tools([said], False)]
            self.assertIn("add_scratch_note", names, said)

    def test_export_route_turns_refusals_and_outages_into_errors(self):
        app = FastAPI()
        app.include_router(notes_routes.router)
        client = TestClient(app)
        with mock.patch.object(note_export, "export_note", side_effect=note_export.ExportRefused("That note is empty.")):
            response = client.post("/notes/1/to-vault", json={})
        self.assertEqual((response.status_code, response.json()["detail"]), (400, "That note is empty."))
        with mock.patch.object(note_export, "export_note", side_effect=RuntimeError("down")):
            self.assertEqual(client.post("/notes/1/to-vault", json={}).status_code, 502)
        with mock.patch.object(note_export, "export_note", return_value={"vault_path": "x.md", "already": False}) as export:
            self.assertEqual(client.post("/notes/7/to-vault", json={"folder": "F", "force": True}).json()["vault_path"], "x.md")
        export.assert_called_once_with(7, "F", True)


@unittest.skipUnless(TEST_DB_URL, "PLANNER_TEST_DB_URL not set")
class DbTests(unittest.TestCase):
    def setUp(self):
        core.init_planner_db()
        with core._connect() as conn:
            conn.execute("DELETE FROM notes")
            conn.execute("DELETE FROM note_tags")
            conn.execute("DELETE FROM sketches")
        app = FastAPI()
        app.include_router(notes_routes.router)
        app.include_router(sketches.router)
        self.client = TestClient(app)

    def test_notes_new_ones_go_on_top_and_reorder_sticks(self):
        first = notes.create_note("first note")
        second = notes.create_note()
        third = notes.create_note("third note")
        self.assertEqual([n["id"] for n in notes.list_notes()], [third["id"], second["id"], first["id"]])
        notes.reorder_notes([first["id"], third["id"], second["id"]])
        self.assertEqual([n["id"] for n in notes.list_notes()], [first["id"], third["id"], second["id"]])

    def test_notes_edit_search_and_delete(self):
        note = notes.create_note()
        notes.update_note(note["id"], "buy limes\nand salt")
        self.assertEqual(notes.get_note(note["id"])["content"], "buy limes\nand salt")
        self.assertEqual([n["id"] for n in notes.search_notes_content("LIMES")], [note["id"]])
        self.assertEqual(notes.search_notes_content("nothing like this"), [])
        self.assertEqual(notes.list_recent_notes(limit=1)[0]["id"], note["id"])
        notes.delete_note(note["id"])
        self.assertIsNone(notes.get_note(note["id"]))

    def test_export_record_shows_on_the_note_and_goes_with_it(self):
        note = notes.create_note("keep me")
        self.assertIsNone(notes.get_note(note["id"])["vault_path"])
        notes.record_note_export(note["id"], "01 Naradi/Imported/keep me.md")
        notes.record_note_export(note["id"], "01 Naradi/Imported/again.md")
        self.assertEqual(notes.list_notes()[0]["vault_path"], "01 Naradi/Imported/again.md")
        notes.delete_note(note["id"])
        with core._connect() as conn:
            self.assertEqual(conn.execute("SELECT count(*) AS n FROM note_vault_exports WHERE note_id = %s", (note["id"],)).fetchone()["n"], 0)

    def test_notes_routes(self):
        note = self.client.post("/notes").json()
        self.assertEqual(self.client.patch(f"/notes/{note['id']}", json={"content": "hello"}).json(), {"status": "ok"})
        self.assertEqual(self.client.get("/notes").json()["notes"][0]["content"], "hello")
        self.assertEqual(self.client.put("/notes/order", json={"ids": [note["id"]]}).json(), {"status": "ok"})
        self.assertEqual(self.client.delete(f"/notes/{note['id']}").json(), {"status": "ok"})
        self.assertEqual(self.client.get("/notes").json(), {"notes": [], "tags": []})

    def test_tags_are_tidied_colored_and_kept(self):
        note = self.client.post("/notes", json={"content": "a riff", "tags": ["#Riff", "drop D", "riff", " "]}).json()
        self.assertEqual(note["tags"], ["riff", "drop-d"])
        tags = self.client.get("/notes").json()["tags"]
        self.assertEqual([t["name"] for t in tags], ["drop-d", "riff"])
        self.assertNotEqual(tags[0]["color"], tags[1]["color"])

        # Changing only the tags leaves the text and its edited time alone.
        self.client.patch(f"/notes/{note['id']}", json={"tags": ["riff", "idea"]})
        saved = self.client.get("/notes").json()["notes"][0]
        self.assertEqual((saved["content"], saved["tags"]), ("a riff", ["riff", "idea"]))
        self.assertEqual(saved["updated_at"], note["updated_at"])

        # A chosen color sticks, even after the tag's last note goes.
        self.assertEqual(self.client.put("/notes/tag-color", json={"name": "riff", "color": "pink"}).status_code, 200)
        self.assertEqual(self.client.put("/notes/tag-color", json={"name": "riff", "color": "beige"}).status_code, 422)
        self.client.delete(f"/notes/{note['id']}")
        self.assertEqual(self.client.get("/notes").json()["tags"], [])
        self.client.post("/notes", json={"content": "again", "tags": ["riff"]})
        self.assertEqual(self.client.get("/notes").json()["tags"], [{"name": "riff", "color": "pink"}])

    def test_a_color_picked_before_the_note_is_saved_sticks(self):
        self.client.put("/notes/tag-color", json={"name": "Fresh Tag", "color": "teal"})
        self.assertEqual(self.client.get("/notes").json()["tags"], [])
        self.client.post("/notes", json={"content": "x", "tags": ["fresh tag"]})
        self.assertEqual(self.client.get("/notes").json()["tags"], [{"name": "fresh-tag", "color": "teal"}])

    def test_chat_can_tag_a_note(self):
        self.assertEqual(note_tools.add_scratch_note("fuzz first", ["Riff", "🔥"]), 'Saved note: "fuzz first". Tagged: riff, 🔥.')
        self.assertEqual(note_tools.add_scratch_note("two", "gig, studio"), 'Saved note: "two". Tagged: gig, studio.')
        self.assertEqual(note_tools.add_scratch_note("plain"), 'Saved note: "plain".')
        self.assertEqual([n["tags"] for n in notes.list_notes()], [[], ["gig", "studio"], ["riff", "🔥"]])

    def test_emoji_work_as_tags(self):
        self.assertEqual(notes.clean_tags(["🔥", "❤️", "👍🏽", "🎸 riff", "!!!"]), ["🔥", "❤️", "👍🏽", "🎸-riff"])

    def test_export_carries_tags_into_the_vault(self):
        note = notes.create_note("hook idea", ["riff", "idea"])
        response = mock.Mock(status_code=200)
        response.json.return_value = {"note_path": "x.md"}
        with mock.patch.object(note_export.httpx, "post", return_value=response) as post:
            note_export.export_note(note["id"])
        self.assertEqual(post.call_args.kwargs["json"]["content"], "hook idea\n\n#riff #idea\n")

    def test_sketches_crud_and_routes(self):
        sketch = self.client.post("/sketches", json={"width": 800, "height": 600}).json()
        self.assertEqual((sketch["width"], sketch["height"], sketch["strokes"], sketch["title"]), (800, 600, [], None))
        strokes = [{"tool": "pen", "color": "#fff", "width": 2, "points": [{"x": 1, "y": 2, "pressure": 0.5}]}]
        self.client.patch(f"/sketches/{sketch['id']}", json={"strokes": strokes, "title": "Doodle"})
        saved = self.client.get("/sketches").json()["sketches"][0]
        self.assertEqual((saved["strokes"], saved["title"]), (strokes, "Doodle"))
        self.client.patch(f"/sketches/{sketch['id']}", json={"title": ""})  # empty clears the title
        self.assertIsNone(self.client.get("/sketches").json()["sketches"][0]["title"])
        self.assertEqual(self.client.patch(f"/sketches/{sketch['id']}", json={}).json(), {"status": "ok"})  # nothing to change
        self.client.delete(f"/sketches/{sketch['id']}")
        self.assertEqual(self.client.get("/sketches").json(), {"sketches": []})


if __name__ == "__main__":
    unittest.main()
