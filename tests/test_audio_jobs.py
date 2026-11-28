import unittest
from unittest import mock

from app import audio_jobs, chat, save_guard
from app.tools import select_tools, with_audio_tools

FILES = ["Dreams.mp3", "bass take 2.wav", "bass take 3.wav"]
AUDIO = {"start_audio_job", "audio_job_status"}


class FakeServer:
    def __init__(self, files=FILES, jobs=()):
        self.files, self.jobs, self.posts = list(files), list(jobs), []

    def __call__(self, method, path, json=None):
        if path == "/inbox":
            return {"files": self.files, "share_path": "audio-inbox"}
        if method == "GET":
            return {"jobs": self.jobs}
        self.posts.append((path, json))
        if path.endswith("/cancel"):
            return {}
        return {"command": json["command"], "split": json.get("split", False), "input": json["inbox"],
                "status": "queued", "queue_position": 1, "detail": ""}


class AudioJobTests(unittest.TestCase):
    def run_with(self, typed, call, server=None):
        server = server or FakeServer()
        tokens = (audio_jobs.latest.set(typed[-1]), audio_jobs.said.set(" ".join(typed[-3:])))
        self.addCleanup(audio_jobs.latest.reset, tokens[0])
        with mock.patch.object(audio_jobs, "_request", server):
            return call(), server

    def test_split_a_named_song(self):
        result, server = self.run_with(["split dreams into stems"], lambda: audio_jobs.start("Dreams"))
        self.assertEqual(server.posts, [("/jobs", {"command": "stems", "inbox": "Dreams.mp3"})])
        self.assertTrue(result.startswith("Started."))
        self.assertIn("GPU", result)
        self.assertTrue(save_guard.saved("start_audio_job", result))

    def test_midi_with_and_without_a_split(self):
        _, server = self.run_with(["midi of bass take 3"], lambda: audio_jobs.start("bass take 3"))
        self.assertEqual(server.posts[0][1], {"command": "midi", "inbox": "bass take 3.wav"})
        _, server = self.run_with(["midi of each stem of Dreams"], lambda: audio_jobs.start("Dreams"))
        self.assertEqual(server.posts[0][1], {"command": "midi", "inbox": "Dreams.mp3", "split": True})

    def test_six_stems_only_when_asked(self):
        _, server = self.run_with(["split Dreams with a guitar stem"], lambda: audio_jobs.start("Dreams"))
        self.assertEqual(server.posts[0][1]["model"], "htdemucs_6s")

    def test_the_users_words_beat_the_models_pick(self):
        _, server = self.run_with(["split Dreams into stems"], lambda: audio_jobs.start("bass take 2"))
        self.assertEqual(server.posts[0][1]["inbox"], "Dreams.mp3")

    def test_asks_instead_of_guessing(self):
        for typed, song in (
            (["split the bass take"], "bass take"),
            (["split something into stems"], None),
            (["split Landslide into stems"], "Landslide"),
            (["split Landslide into stems"], "Dreams"),
        ):
            with self.subTest(typed=typed, song=song):
                result, server = self.run_with(typed, lambda: audio_jobs.start(song))
                self.assertEqual(server.posts, [])
                self.assertTrue(result.startswith("NOT STARTED"))
                self.assertFalse(save_guard.saved("start_audio_job", result))

    def test_a_name_the_user_never_typed_is_asked_for(self):
        result, server = self.run_with(["split the bass take", "the third one"], lambda: audio_jobs.start("bass take 3.wav"))
        self.assertEqual(server.posts, [])
        self.assertIn("hasn't typed", result)

    def test_promises_to_report_back_are_removed(self):
        for reply, kept in (
            ("It's running on the CPU, and I'll let you know as soon as it's finished!", "It's running on the CPU!"),
            ("It's running. I'll keep an eye on it, so ask me later.", "It's running."),
            ("Ask me later and I'll let you know the status.", "Ask me later and I'll let you know the status."),
            ("I\u2019ll notify you. It started.", "It started."),
        ):
            with self.subTest(reply=reply):
                self.assertEqual(audio_jobs.without_promises(reply), kept)

    def test_a_short_answer_continues_the_request(self):
        _, server = self.run_with(["midi of the bass take", "number 2"], lambda: audio_jobs.start("bass take 2"))
        self.assertEqual(server.posts[0][1], {"command": "midi", "inbox": "bass take 2.wav"})

    def test_the_only_song_needs_no_name(self):
        _, server = self.run_with(["split it into stems"], lambda: audio_jobs.start(None), FakeServer(["x.wav"]))
        self.assertEqual(server.posts[0][1]["inbox"], "x.wav")

    def test_nothing_starts_without_being_asked(self):
        result, server = self.run_with(["what is in the inbox"], lambda: audio_jobs.start("Dreams"))
        self.assertEqual(server.posts, [])
        self.assertTrue(result.startswith("NOT STARTED"))

    def test_no_second_copy_of_a_running_job(self):
        going = {"id": "a", "command": "stems", "split": False, "input": "Dreams.mp3", "status": "running"}
        result, server = self.run_with(["split Dreams"], lambda: audio_jobs.start("Dreams"), FakeServer(jobs=[going]))
        self.assertEqual(server.posts, [])
        self.assertIn("already going", result)

    def test_status_lists_jobs_and_inbox(self):
        done = {"id": "a", "command": "stems", "input": "Dreams.mp3", "status": "done",
                "share_path": "audio-jobs/stems/Dreams"}
        result, _ = self.run_with(["is my split done"], audio_jobs.status, FakeServer(jobs=[done]))
        self.assertIn("Stem split of Dreams.mp3: done", result)
        self.assertIn("audio-jobs/stems/Dreams", result)
        self.assertIn("bass take 2.wav", result)

    def test_cancel(self):
        jobs = [{"id": i, "command": "stems", "input": f"{n}.mp3", "status": "queued"}
                for i, n in (("a", "Dreams"), ("b", "Gold"))]
        result, server = self.run_with(["cancel it"], audio_jobs.cancel, FakeServer(jobs=jobs))
        self.assertEqual(server.posts, [])
        self.assertIn("Ask which one", result)
        result, server = self.run_with(["cancel the Gold job"], lambda: audio_jobs.cancel("Gold"),
                                       FakeServer(jobs=jobs))
        self.assertEqual(server.posts, [("/jobs/b/cancel", None)])
        result, server = self.run_with(["is Gold done"], lambda: audio_jobs.cancel("Gold"), FakeServer(jobs=jobs))
        self.assertEqual(server.posts, [])

    def test_without_a_token(self):
        with mock.patch.object(audio_jobs, "AUDIOFORGE_TOKEN", ""):
            self.assertIn("aren't set up", audio_jobs.status())

    def test_server_down(self):
        import httpx
        with mock.patch.object(audio_jobs, "AUDIOFORGE_TOKEN", "t" * 20), \
                mock.patch.object(httpx, "request", side_effect=httpx.ConnectError("no")):
            self.assertIn("didn't answer", audio_jobs.status())


class MarkerTests(unittest.TestCase):
    def test_the_models_channel_marker_is_removed(self):
        self.assertEqual(chat._without_marker("thought\n<channel|>Which one?"), "Which one?")
        self.assertEqual(chat._without_marker("I thought so."), "I thought so.")


class OfferAndGuardTests(unittest.TestCase):
    def offered(self, *texts):
        return {t["function"]["name"] for t in select_tools(list(texts), False)}

    def test_when_the_tools_are_offered(self):
        self.assertTrue(AUDIO <= self.offered("split Dreams into stems"))
        self.assertTrue(AUDIO <= self.offered("what's in the audio inbox?"))
        self.assertNotIn("cancel_audio_job", self.offered("split Dreams into stems"))
        self.assertIn("cancel_audio_job", self.offered("cancel the stem split"))
        self.assertNotIn("start_audio_job", self.offered("split the bill three ways"))

    def test_later_follow_ups_still_get_the_tools(self):
        talk = ["split Dreams into stems", "is my split done", "cancel it"]
        self.assertTrue(audio_jobs.follow_up(talk))
        self.assertFalse(audio_jobs.follow_up(["add milk", "cancel it"]))
        self.assertFalse(audio_jobs.follow_up(["split Dreams into stems", "add milk"]))
        names = {t["function"]["name"] for t in with_audio_tools(select_tools(["add milk to my grocery list"], False), "cancel it")}
        self.assertTrue(AUDIO | {"cancel_audio_job", "add_todo_item"} <= names)

    def test_false_job_claims_are_caught(self):
        for reply in (
            "I've started the stem split for Dreams.",
            "I have queued it.",
            "I'm splitting Dreams now.",
            "Your stem split has been queued.",
            "Started! I'll let you know.",
        ):
            with self.subTest(reply=reply):
                self.assertTrue(save_guard.claims(reply, AUDIO))
        for reply in (
            "I haven't started anything.",
            "Which one do you want split?",
            "The split of Dreams.mp3 is running.",
            "No audio jobs yet.",
        ):
            with self.subTest(reply=reply):
                self.assertFalse(save_guard.claims(reply, AUDIO))

    def test_polite_requests_are_checked(self):
        self.assertTrue(save_guard.should_check("can you split Dreams into stems?", AUDIO))
        self.assertFalse(save_guard.should_check("is my split done?", AUDIO))
        self.assertEqual(save_guard.nothing_done(AUDIO, "split Dreams"), save_guard.NOTHING_STARTED)
        self.assertEqual(save_guard.nothing_done(AUDIO, "add milk"), save_guard.NOTHING_SAVED)
        self.assertEqual(save_guard.nothing_done(AUDIO, "the third one", True), save_guard.NOTHING_STARTED)


if __name__ == "__main__":
    unittest.main()
