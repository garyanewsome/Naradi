"""Repo research through the codebase searcher."""

import time

import httpx

from app.config import (
    SERVICES_HEADERS,
    CODEBASE_SEARCHER_URL,
)


RESEARCH_MAX_WAIT_SECONDS = 90 * 60


RESEARCH_POLL_SECONDS = 2.0


def _research_result(repo: str, question: str | None, data: dict) -> str:
    lines = [f"Indexed {repo} at commit {data['commit'][:8]}."]
    hits = data.get("hits") or []
    is_overview = data.get("is_overview", not question)
    if hits:
        # Actual content, not just file paths — otherwise there's nothing
        # here for the model to summarize or answer from, and it can only
        # say "I found some files" instead of describing what's in them.
        # Confirmed live: without this, a no-question research_repo call
        # produced no summary at all, just "indexed, note written."
        label = "Representative snippets for a general overview:" if is_overview else f"Relevant snippets for \"{question}\":"
        lines.append(label)
        for hit in hits[:5]:
            content = hit["content"][:800]
            lines.append(f"\n--- {hit['file_path']} ---\n{content}")
    elif question:
        lines.append(f"No snippets matched \"{question}\".")
    if data.get("note_path") and data.get("note_reused"):
        # Same commit as an already-existing overview note — CodebaseSearcher
        # skipped writing a duplicate rather than creating another one.
        lines.append(f"\n(Already have an up-to-date overview of this repo in the vault at: {data['note_path']})")
    elif data.get("note_path"):
        lines.append(f"\nFindings written to the vault at: {data['note_path']}")
    elif data.get("note_error"):
        lines.append(f"\n(Couldn't write the findings note: {data['note_error']})")
    return "\n".join(lines)


def research_repo(repo: str, question: str | None = None, progress=None, **_ignored) -> str:
    """Clones/indexes the repo on the homelab and returns relevant snippets.

    A first look at a big repo takes far longer than one HTTP request should
    stay open, so this starts a background job on CodebaseSearcher and polls
    it, passing each progress message to `progress` (the chat shows it).
    Falls back to the old single blocking call if the service predates the
    job API, so the two can be deployed in either order."""
    start = httpx.post(
        f"{CODEBASE_SEARCHER_URL}/research/start", headers=SERVICES_HEADERS, json={"repo": repo, "question": question}, timeout=30.0
    )
    if start.status_code == 404:
        response = httpx.post(
            f"{CODEBASE_SEARCHER_URL}/research", headers=SERVICES_HEADERS, json={"repo": repo, "question": question}, timeout=300.0
        )
        response.raise_for_status()
        return _research_result(repo, question, response.json())
    start.raise_for_status()
    job = start.json()

    deadline = time.monotonic() + RESEARCH_MAX_WAIT_SECONDS
    last_message = None
    failures = 0
    while True:
        try:
            poll = httpx.get(f"{CODEBASE_SEARCHER_URL}/research/jobs/{job['id']}", headers=SERVICES_HEADERS, timeout=15.0)
            if poll.status_code == 404:
                raise RuntimeError("The analysis service restarted while this was running; ask again to start it over.")
            poll.raise_for_status()
            failures = 0
        except RuntimeError:
            raise
        except httpx.HTTPError as exc:
            # A blip while polling is not a failed analysis; the job keeps going.
            failures += 1
            if failures >= 5:
                raise RuntimeError(f"Lost contact with the analysis service: {exc}")
            time.sleep(RESEARCH_POLL_SECONDS)
            continue

        snap = poll.json()
        if snap["stage"] == "done":
            # Reloading the chat model after the GPU handoff takes a while;
            # say so instead of leaving the last progress line on screen.
            if progress:
                progress("Analysis finished. Writing up the results…")
            return _research_result(repo, question, snap["result"])
        if progress and snap.get("message") and snap["message"] != last_message:
            last_message = snap["message"]
            progress(last_message)
        if snap["stage"] == "error":
            raise RuntimeError(snap.get("error") or "The analysis failed.")
        if time.monotonic() > deadline:
            raise RuntimeError(
                "Still working after 90 minutes. The analysis keeps running on the server; ask again later and it will pick up the finished index."
            )
        time.sleep(RESEARCH_POLL_SECONDS)


def forget_repo(repo: str) -> str:
    response = httpx.post(f"{CODEBASE_SEARCHER_URL}/forget", headers=SERVICES_HEADERS, json={"repo": repo}, timeout=30.0)
    response.raise_for_status()
    return f"Deleted the local clone and index for \"{repo}\". Any findings notes already in the vault are untouched."


TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "research_repo",
            "description": (
                "Look at any GitHub repo on demand — the user's own, or anyone else's public "
                "repo: clones/updates it, semantically searches its code for `question` if "
                "given, and writes the findings as a note in the user's Obsidian vault. Use "
                "when the user says something like 'check out my X repo', 'look into how Y's "
                "repo handles Z', or pastes a GitHub URL — this is a one-shot look, not a "
                "standing index, so call it again if they ask about the same repo later (it "
                "only re-indexes if the repo actually changed since last time, so repeat "
                "calls are cheap)."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "repo": {
                        "type": "string",
                        "description": (
                            "Pass through exactly what the user gave you — do not shorten or "
                            "rewrite it. A full GitHub URL if they pasted one (e.g. "
                            "'https://github.com/someone/their-repo'), 'owner/repo' if they "
                            "named someone else's repo that way (e.g. 'someone/their-repo'), "
                            "or just the bare name (e.g. 'Naradi') only when it's the user's "
                            "own repo. Stripping a third-party URL down to a bare name is "
                            "wrong — it gets resolved as if it were the user's own repo of "
                            "that name, which will fail."
                        ),
                    },
                    "question": {
                        "type": "string",
                        "description": "What to look for in the repo's code, if the user asked something specific. Omit for a general first look.",
                    },
                },
                "required": ["repo"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "forget_repo",
            "description": (
                "Delete a previously-researched repo's local clone and search index — use "
                "when the user says a repo they had you check out wasn't useful/relevant "
                "and they want it cleaned up. Does not delete any findings note already "
                "written to the vault; only the disposable, regenerable cache."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "repo": {"type": "string", "description": "The repo's name, matching what was passed to research_repo"}
                },
                "required": ["repo"],
            },
        },
    },
]


HANDLERS = {
    "research_repo": research_repo,
    "forget_repo": forget_repo,
}


GROUPS: dict[str, list[str]] = {
    "repo_research": ["research_repo", "forget_repo"],
}


KEYWORDS: dict[str, list[str]] = {
    "repo_research": ["repo", "repository", "github", "codebase", "clone"],
}
