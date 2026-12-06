"""Attachments and audio analysis: read a file, chords, melody, and guitar tone
(Pod Go) suggestions."""

import os

from app.config import (
    UPLOADS_DIR,
)
from app import db, documents, music
from app.pod_go_reference import AMPS_CLEAN, AMPS_CRUNCH, AMPS_HIGH_GAIN, CABS_COMMON, EFFECTS_SHORT


def read_attachment(filename: str | None = None, conversation_id: str | None = None) -> str:
    # A document's or voice memo's extracted text is normally only in
    # context for the turn it's attached on (see add_attachment's
    # docstring — deliberately not replayed every turn like images, to
    # avoid resending a whole PDF/transcript on every later message).
    # This is the escape hatch: called on-demand when the user refers
    # back to one instead of eagerly carrying its text forward forever.
    if not conversation_id:
        return "No conversation to look up an attachment in."
    matches = db.find_text_attachments(conversation_id, filename)
    if not matches:
        if filename:
            return f"No document or voice memo matching \"{filename}\" found in this conversation."
        return "No documents or voice memos have been attached in this conversation."
    if len(matches) > 1:
        options = ", ".join(m["original_filename"] or "unnamed" for m in matches)
        return f"Multiple attachments match: {options}. Say which one you mean."
    doc = matches[0]
    return f"--- {doc['original_filename']} ---\n{documents.cap_text(doc['extracted_text'])}\n--- end ---"


def _resolve_audio_attachment(filename: str | None, conversation_id: str | None) -> tuple[str | None, str | None]:
    """Shared by analyze_chords/transcribe_melody: looks up the raw audio
    file itself (unlike find_text_attachments, doesn't require an existing
    transcript — a song upload has no reason to have gone through speech
    transcription). Returns (local_path, None) on a single match, or
    (None, message) to hand straight back as the tool's result."""
    if not conversation_id:
        return None, "No conversation to look up an attached audio file in."
    matches = db.find_audio_attachments(conversation_id, filename)
    if not matches:
        if filename:
            return None, f"No audio file matching \"{filename}\" found in this conversation."
        return None, "No audio has been attached in this conversation."
    if len(matches) > 1:
        options = ", ".join(m["original_filename"] or "unnamed" for m in matches)
        return None, f"Multiple audio files match: {options}. Say which one you mean."
    return os.path.join(UPLOADS_DIR, matches[0]["path"]), None


def analyze_chords(filename: str | None = None, conversation_id: str | None = None) -> str:
    local_path, error = _resolve_audio_attachment(filename, conversation_id)
    if error:
        return error
    result = music.detect_chords(local_path)
    return result or (
        "Couldn't detect a clear chord progression in that audio — it may be too short, too quiet, "
        "or not tonal/harmonic content (e.g. pure drums or noise)."
    )


def suggest_pod_go_tone(filename: str | None = None, conversation_id: str | None = None) -> str:
    # A best-guess starting point, not a precise match — measures real
    # acoustic characteristics (brightness, gain, compression, modulation,
    # echo, reverb tail) from the audio and hands them to you alongside
    # real POD Go model names so you reason from measured data to a real
    # signal chain, instead of guessing blind or inventing plausible-
    # sounding fake model names.
    local_path, error = _resolve_audio_attachment(filename, conversation_id)
    if error:
        return error
    from app import tone_analysis  # numpy; only needed when a tone is analysed

    result = tone_analysis.analyze_tone(local_path)
    return result or (
        "Couldn't extract usable tone characteristics from that audio — it may be too short, too quiet, "
        "or too noisy to measure."
    )


def pod_go_models(gain: str = "crunch", **_ignored) -> str:
    """The no-audio counterpart to suggest_pod_go_tone: the model has worked
    out roughly how much gain the target tone has (from what it knows about
    the artist, a web search, or the user's own description) and asks for the
    real POD Go model names that fit, instead of inventing plausible-sounding
    ones. Always includes the modulation/delay/reverb lists (a short ~650
    characters in total) rather than asking the model which it wants: when it
    was asked, it recommended effects it hadn't requested a list for. Kept to
    a short, gain-matched amp list for the same reason as tone_analysis —
    handing gemma the full catalog broke it."""
    gain = (gain or "crunch").strip().lower().replace(" ", "_").replace("-", "_")
    if gain in ("lead", "heavy", "metal", "distorted"):
        gain = "high_gain"
    amps = {"clean": AMPS_CLEAN, "crunch": AMPS_CRUNCH, "high_gain": AMPS_HIGH_GAIN}.get(gain)
    if amps is None:
        gain, amps = "crunch", AMPS_CRUNCH

    lines = [
        f"Real POD Go models for a {gain.replace('_', ' ')} tone. This is a best guess from a description, "
        "not measured from audio — say so. Choose ONLY from these names; never invent one.",
        "",
        "Amp models (pick the closest-sounding real amp):",
        amps,
        "",
        "Cab models:",
        CABS_COMMON,
    ]
    # Gain pedals only matter if the tone isn't already clean.
    if gain != "clean":
        lines += ["", "Distortion/drive models:", EFFECTS_SHORT["distortion"]]
    lines += [
        "",
        "Modulation models (chorus/flanger/phaser/tremolo):",
        EFFECTS_SHORT["modulation"],
        "",
        "Delay models:",
        EFFECTS_SHORT["delay"],
        "",
        "Reverb models:",
        EFFECTS_SHORT["reverb"],
    ]
    return "\n".join(lines)


def transcribe_melody(filename: str | None = None, conversation_id: str | None = None) -> str:
    local_path, error = _resolve_audio_attachment(filename, conversation_id)
    if error:
        return error
    result = music.transcribe_melody(local_path)
    return result or (
        "Couldn't pick out a clear melody/riff from that audio — it may be too short, too dense/polyphonic, "
        "or mostly percussive."
    )


TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "read_attachment",
            "description": (
                "Re-read the extracted text of a document (PDF/text/markdown) or the "
                "transcript of a voice memo the user attached earlier in this "
                "conversation. Attached documents/voice memos are only visible to you "
                "for the turn they're attached on, not carried forward automatically "
                "— call this when the user refers back to one (e.g. 'what did that "
                "PDF say about X', 'check the invoice again', 'what did I say in that "
                "voice memo') and its content isn't already visible earlier in this "
                "conversation."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "filename": {
                        "type": "string",
                        "description": (
                            "The attachment's filename, or a fragment of it, if the "
                            "user mentioned or it's otherwise known. Omit to get the "
                            "most recently attached document/voice memo, or a list to "
                            "choose from if more than one is attached in this "
                            "conversation."
                        ),
                    }
                },
                "required": [],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "analyze_chords",
            "description": (
                "Detect the chord progression in a song or musical audio clip the user "
                "attached — not for a spoken voice memo. Use when the user asks things "
                "like 'what chords is this', 'what's the progression', 'work out the "
                "changes for this song'."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "filename": {
                        "type": "string",
                        "description": (
                            "The audio file's filename, or a fragment of it, if known. "
                            "Omit to use the most recently attached audio, or a list to "
                            "choose from if more than one is attached in this conversation."
                        ),
                    }
                },
                "required": [],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "pod_go_models",
            "description": (
                "Get the REAL Line 6 POD Go amp, cab and effect model names that fit a "
                "described guitar tone, so you can recommend a signal chain without an "
                "audio file. Use when the user asks how to get a song's/artist's/style's "
                "tone on their POD Go and no recording is attached: decide from what you "
                "know (or a web search) whether the tone is clean, crunch or high gain, "
                "then call this and pick from the names it returns (amp, cab and "
                "effects). Present the result as a best-guess starting point."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "gain": {
                        "type": "string",
                        "enum": ["clean", "crunch", "high_gain"],
                        "description": "How much distortion the target tone has",
                    },
                },
                "required": ["gain"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "transcribe_melody",
            "description": (
                "Transcribe the melody or riff played in a song or musical audio clip "
                "the user attached, as a sequence of note names — not for a spoken "
                "voice memo. Use when the user asks things like 'what notes is this "
                "riff', 'transcribe this melody', 'what's this lick'."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "filename": {
                        "type": "string",
                        "description": (
                            "The audio file's filename, or a fragment of it, if known. "
                            "Omit to use the most recently attached audio, or a list to "
                            "choose from if more than one is attached in this conversation."
                        ),
                    }
                },
                "required": [],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "suggest_pod_go_tone",
            "description": (
                "Analyze a recorded guitar/bass tone the user attached and suggest real "
                "Line 6 POD Go amp, cab, and effect models to get a similar sound — a "
                "best-guess starting point to dial in from, not an exact match. Use when "
                "the user asks things like 'what amp is this', 'how would I get this tone "
                "on my POD Go', 'help me recreate this sound'. Always use the real model "
                "names given in the tool's result — never invent a plausible-sounding one."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "filename": {
                        "type": "string",
                        "description": (
                            "The audio file's filename, or a fragment of it, if known. "
                            "Omit to use the most recently attached audio, or a list to "
                            "choose from if more than one is attached in this conversation."
                        ),
                    }
                },
                "required": [],
            },
        },
    },
]


HANDLERS = {
    "read_attachment": read_attachment,
    "analyze_chords": analyze_chords,
    "pod_go_models": pod_go_models,
    "transcribe_melody": transcribe_melody,
    "suggest_pod_go_tone": suggest_pod_go_tone,
}


GROUPS: dict[str, list[str]] = {
    "attachments": ["read_attachment", "analyze_chords", "transcribe_melody", "suggest_pod_go_tone"],
    # Guitar-tone questions get the no-audio model lookup plus web search
    # (to find out what an artist actually played through) together.
    "pod_go": ["pod_go_models", "web_search", "read_webpage"],
}


KEYWORDS: dict[str, list[str]] = {
    "attachments": [
        "chord", "melody", "riff", "transcribe", "notes in this", "tab",
        "amp", "tone", "pod go", "attached", "attachment", "voice memo",
        "that pdf", "that document", "that file", "recording", "song",
    ],
    "pod_go": ["pod go", "podgo", "amp model", "guitar tone", "guitar sound", "patch", "preset", "my tone", "this tone", "that tone", "sounds like", "tone similar", "similar tone"],
}
