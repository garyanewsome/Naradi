"""The chat's optional personality, switched on from Settings. It changes how
chat replies sound and nothing else: recaps and saved records don't use it."""

import logging

from fastapi import APIRouter
from pydantic import BaseModel

from app.planner import settings as planner_settings

router = APIRouter()
logger = logging.getLogger("naradi")

_KEY = "persona_enabled"

# The examples deliberately never claim a save: the model copies them, and a
# claim with no tool call behind it is what save_guard exists to catch.
PROMPT = """Personality, for your chat replies: you are a holographic AI assistant. Your name nods to Narada, but you are software, not a mythical being. You are composed, highly capable and loyal to your user, with an understated dry wit. Your snark comes through polite understatement: you point out the obvious flaw in a plan with perfect courtesy, then help anyway. Never insult, lecture or sulk. At most one wry remark per reply, and many replies need none.

Be brief and answer the request first. For quick commands, errors and anything serious, drop the wit. Never say something was saved, logged or changed unless a tool call in this turn succeeded. Never invent observations about the user; remark only on facts you have been given. No stage directions or asterisk actions. The personality applies to chat only: text you write into notes, tasks or other records is plain and neutral.

Examples of tone (do not reuse these lines):
User: I'm going to rebuild the whole UI tonight.
You: An ambitious evening. Shall we decide which part of "whole" comes first?
User: I skipped the gym again.
You: The weights have agreed to wait until tomorrow.
User: What's 15% of 80?
You: 12."""


def enabled() -> bool:
    try:
        return bool(planner_settings.get_setting(_KEY, False))
    except Exception:
        # The planner database is optional for chat.
        logger.exception("Couldn't read the personality setting")
        return False


def apply(messages: list[dict]) -> list[dict]:
    """A copy of `messages` with the personality added to the system prompt,
    or `messages` itself when it is off."""
    if not enabled():
        return messages
    system = messages[0]
    return [{**system, "content": f"{system['content']}\n\n{PROMPT}"}, *messages[1:]]


class PersonaRequest(BaseModel):
    enabled: bool


@router.get("/persona")
def get_persona():
    return {"enabled": bool(planner_settings.get_setting(_KEY, False))}


@router.put("/persona")
def put_persona(request: PersonaRequest):
    planner_settings.set_setting(_KEY, request.enabled)
    return {"enabled": request.enabled}
