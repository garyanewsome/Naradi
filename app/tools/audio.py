"""Audio jobs (stem splitting and the like) run by audio-scripts."""

from app import audio_jobs


def start_audio_job(song: str | None = None) -> str:
    return audio_jobs.start(song)


def audio_job_status(song: str | None = None) -> str:
    return audio_jobs.status(song)


def cancel_audio_job(song: str | None = None) -> str:
    return audio_jobs.cancel(song)


TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "start_audio_job",
            "description": (
                "Split a song into stems, or make MIDI from it, on the homelab, e.g. 'split Dreams into "
                "stems' or 'MIDI of the bass take'. The song comes from the storage share's audio inbox. Call "
                "it when they ask, even if you don't know the file name; it will say what's there."
            ),
            "parameters": {
                "type": "object",
                "properties": {"song": {"type": "string", "description": "The song as the user named it. Omit if they didn't name one; don't guess."}},
                "required": [],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "audio_job_status",
            "description": (
                "Progress and results of stem split and MIDI jobs, and which songs are in the audio inbox, "
                "e.g. 'is my split done?' or 'what's in the audio inbox?'. Answer only from what is returned."
            ),
            "parameters": {
                "type": "object",
                "properties": {"song": {"type": "string", "description": "One song, or omit for all"}},
                "required": [],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "cancel_audio_job",
            "description": (
                "Cancel a queued or running stem split or MIDI job. Only when the user asks to cancel it."
            ),
            "parameters": {
                "type": "object",
                "properties": {"song": {"type": "string", "description": "Which song's job, if the user says"}},
                "required": [],
            },
        },
    },
]


HANDLERS = {
    "start_audio_job": start_audio_job,
    "audio_job_status": audio_job_status,
    "cancel_audio_job": cancel_audio_job,
}


GROUPS: dict[str, list[str]] = {
    "audio_jobs": ["start_audio_job", "audio_job_status"],
    "audio_cancel": ["cancel_audio_job"],
}


KEYWORDS: dict[str, list[str]] = {

}
