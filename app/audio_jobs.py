"""Stem splits and MIDI by chat, run by the audioforge job server on the homelab.

Naradi can't see files on anyone's computer, so a song comes from the storage
share's audio inbox. Code picks the file and the kind of job from what the user
typed; the model only passes the song's name along."""

import re
from contextvars import ContextVar

import httpx

from app import chat_hooks
from app.config import AUDIOFORGE_TOKEN, AUDIOFORGE_URL

# The user's last few messages, and the latest one (set per turn by app/chat.py).
said: ContextVar[str] = ContextVar("audio_said", default="")
latest: ContextVar[str] = ContextVar("audio_latest", default="")
# Filled when a job tool is run, so a failed save is described as the right thing.
tried: ContextVar[set] = ContextVar("audio_tried")

_FINISHED = ("done", "failed", "cancelled")
_NO_WATCHING = " Naradi can't watch jobs or message later, so don't say you will."
_ASKS = re.compile(r"\b(split|stems?|separate|isolate|midi|transcribe)\b", re.IGNORECASE)
_STOPS = re.compile(r"\b(cancel|stop|abort|kill)\b", re.IGNORECASE)
_SIX = re.compile(r"\bguitar stem|\bpiano stem|\b(?:6|six)[ -]?stems?\b|\bhtdemucs_6s\b", re.IGNORECASE)
# Words that say nothing about which song it is.
_FILLER = set(
    "a an and the my me of in on to for from into this that it its is please can could you song track file audio "
    "split stems stem separate isolate midi transcribe job make get run do wav mp3 flac m4a".split()
)


_TOPIC = re.compile(r"\bstems?\b|\bmidi\b|audio (?:job|inbox)|audioforge|demucs", re.IGNORECASE)
_FOLLOWS = re.compile(r"\b(cancel|stop|abort|kill|done|finished|ready|progress|status|job|split)\b", re.IGNORECASE)


def follow_up(typed: list[str]) -> bool:
    """"Cancel it" or "is it done?" a few messages after asking for a job, when
    nothing in the last exchange names stems or MIDI."""
    return bool(typed and _FOLLOWS.search(typed[-1]) and _TOPIC.search(" ".join(typed[-6:])))


# The model likes to promise it will report back, which nothing here can do.
_PROMISE = re.compile(
    r"(?:(?:,\s*)?\b(?:and|so)\s+)?\bI(?:'|\u2019| wi)ll\s+(?:be sure to\s+)?"
    r"(?:keep an eye|keep you|monitor|watch|notify|let you know (?:when|once|as soon|if anything)|"
    r"tell you (?:when|once|as soon))[^.!?\n]*",
    re.IGNORECASE,
)


def without_promises(reply: str) -> str:
    cleaned, found = _PROMISE.subn("", reply)
    if not found:
        return reply
    cleaned = re.sub(r"([.!?])[ \t]*[.!?]+", r"\1", cleaned)
    return re.sub(r"^[\s.!?,]+", "", cleaned).rstrip()


def _tried() -> None:
    marks = tried.get(None)
    if marks is not None:
        marks.add(True)


class Problem(Exception):
    """Something to tell the user, in plain words."""


def _request(method: str, path: str, **kwargs) -> dict:
    if not AUDIOFORGE_TOKEN:
        raise Problem("Audio jobs aren't set up on Naradi yet (docs/audio-jobs.md).")
    try:
        response = httpx.request(
            method, f"{AUDIOFORGE_URL}{path}", headers={"Authorization": f"Bearer {AUDIOFORGE_TOKEN}"},
            timeout=60.0, **kwargs,
        )
        if response.status_code == 401:
            raise Problem("The audio job server refused Naradi's token.")
        body = response.json()
        if response.status_code >= 400:
            raise Problem(str(body.get("error") or f"The audio job server answered {response.status_code}."))
    except (httpx.HTTPError, ValueError):
        raise Problem("The audio job server didn't answer. It may be down.")
    return body


def _words(text: str) -> list[str]:
    return re.findall(r"[a-z0-9]+", text.casefold().replace("'", "").replace("’", ""))


def _stem_name(file: str) -> str:
    return file.rsplit("/", 1)[-1].rsplit(".", 1)[0]


def matching(name: str, files: list[str]) -> list[str]:
    """An exact name wins; otherwise every telling word must be in the file's name."""
    key = " ".join(_words(name))
    exact = [f for f in files if key and key in (" ".join(_words(f)), " ".join(_words(_stem_name(f))))]
    if exact:
        return exact
    wanted = [w for w in _words(name) if w not in _FILLER]
    return [f for f in files if wanted and all(w in _words(_stem_name(f)) for w in wanted)]


def _named_by_user(files: list[str], text: str) -> list[str]:
    """Files whose whole name the user typed."""
    typed = f" {' '.join(_words(text))} "
    return [f for f in files if _words(_stem_name(f)) and f" {' '.join(_words(_stem_name(f)))} " in typed]


def _listing(files: list[str]) -> str:
    return "\n".join(f"- {f}" for f in files[:30])


def _what(job: dict) -> str:
    if job["command"] == "stems":
        return "Stem split"
    return "MIDI from stems" if job.get("split") else "MIDI"


def _describe(job: dict) -> str:
    line = f"{_what(job)} of {job['input']}: {job['status'].replace('_', ' ')}"
    if job.get("queue_position"):
        line += f" (number {job['queue_position']} in the queue)"
    if job.get("detail"):
        line += f", {job['detail']}"
    if job["status"] == "done" and job.get("share_path"):
        line += f". Results on the storage share in {job['share_path']}"
    return line


def start(song: str | None = None) -> str:
    _tried()
    asked = latest.get()
    # A short answer ("the second one") carries on from the request before it.
    request = asked if _ASKS.search(asked) else said.get()
    if not _ASKS.search(request):
        return "NOT STARTED. The user didn't ask for stems or MIDI. Don't start a job."
    try:
        inbox = _request("GET", "/inbox")
        files, folder = inbox["files"], inbox.get("share_path") or "audio-inbox"
        if not files:
            return f"NOT STARTED. The inbox is empty. Tell the user to copy the song into {folder} on the storage share."

        # The user's own words come first; the model's `song` can't pick a file they never mentioned.
        found = _named_by_user(files, asked)
        if not found and song:
            typed = set(_words(said.get()))
            if all(w in typed for w in _words(song) if w not in _FILLER):
                found = matching(song, files)
        if not found:
            found = _named_by_user(files, said.get())
        if not found and len(files) == 1 and not [w for w in _words(song or "") if w not in _FILLER]:
            found = files
        if not found and song and matching(song, files):
            return (
                "NOT STARTED. The user hasn't typed that file's name. Don't call this again; ask them to type the "
                f"name of the one they want:\n{_listing(files)}"
            )
        if len(found) != 1:
            why = "Several files match" if found else "No file in the inbox matches"
            return (
                f"NOT STARTED. {why}. Don't call this again; ask the user which one, listing these names "
                f"exactly:\n{_listing(found or files)}\n(New songs go in {folder} on the storage share.)"
            )
        file = found[0]

        command = "midi" if re.search(r"\bmidi\b", request, re.IGNORECASE) else "stems"
        split = command == "midi" and bool(re.search(r"\b(split|stems?|separate|each|parts)\b", request, re.IGNORECASE))
        options = {"command": command, "inbox": file}
        if split:
            options["split"] = True
        if _SIX.search(request):
            options["model"] = "htdemucs_6s"

        for job in _request("GET", "/jobs")["jobs"]:
            if (job["status"] not in _FINISHED and job["input"] == file.rsplit("/", 1)[-1]
                    and job["command"] == command and bool(job.get("split")) == split):
                return f"NOT STARTED, it is already going. {_describe(job)}.{_NO_WATCHING}"
        job = _request("POST", "/jobs", json=options)
    except Problem as problem:
        return f"NOT STARTED. {problem}"

    result = f"Started. {_describe(job)}."
    if command == "stems" or split:
        # Chat keeps its own model on the GPU, and the job server lets it go first.
        result += (
            " Tell the user it begins once the chat model leaves the GPU, usually a few minutes after they stop "
            "chatting (after 10 minutes it runs on the CPU instead, which is slower)."
        )
    return result + _NO_WATCHING + " The user can ask how it's going."


def status(song: str | None = None) -> str:
    try:
        jobs = _request("GET", "/jobs")["jobs"]
        inbox = _request("GET", "/inbox")
    except Problem as problem:
        return str(problem)
    wanted = [w for w in _words(song or "") if w not in _FILLER]
    if wanted:
        jobs = [j for j in jobs if all(w in _words(j["input"]) for w in wanted)]
    parts = ["Audio jobs, newest first:" if jobs else "No audio jobs" + (" for that song." if wanted else " yet.")]
    parts += [f"- {_describe(j)}" for j in jobs[:8]]
    folder = inbox.get("share_path") or "audio-inbox"
    if inbox["files"]:
        parts.append(f"Songs ready in the inbox ({folder}):\n{_listing(inbox['files'])}")
    else:
        parts.append(f"The inbox ({folder} on the storage share) is empty.")
    return "\n".join(parts) + f"\n({_NO_WATCHING.strip()})"


def cancel(song: str | None = None) -> str:
    _tried()
    if not _STOPS.search(latest.get()):
        return "NOT CANCELLED. The user didn't ask to cancel anything."
    try:
        going = [j for j in _request("GET", "/jobs")["jobs"] if j["status"] not in _FINISHED]
        wanted = [w for w in _words(song or "") if w not in _FILLER | {"cancel", "stop", "abort", "kill"}]
        if wanted:
            going = [j for j in going if all(w in _words(j["input"]) for w in wanted)]
        if not going:
            return "NOT CANCELLED. No matching job is queued or running."
        if len(going) > 1:
            return "NOT CANCELLED. Ask which one:\n" + "\n".join(f"- {_describe(j)}" for j in going)
        _request("POST", f"/jobs/{going[0]['id']}/cancel")
    except Problem as problem:
        return f"NOT CANCELLED. {problem}"
    return f"Cancelled the {_what(going[0]).lower()} of {going[0]['input']}."


def _begin_turn(typed: str, newest: str) -> None:
    said.set(typed)
    latest.set(newest)
    tried.set(set())


HOOKS = chat_hooks.Hooks("the audio jobs", begin_turn=_begin_turn)
