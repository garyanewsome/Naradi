"""The Notes page's routes. Separate from notes.py because copying a note into
the vault needs note_export, which itself reads notes.py."""

import logging

from typing import Literal

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from app import note_export
from app.planner import notes

logger = logging.getLogger("naradi")

router = APIRouter()


class NoteCreateRequest(BaseModel):
    content: str = ""
    tags: list[str] = []


class NoteUpdateRequest(BaseModel):
    content: str | None = None
    tags: list[str] | None = None


class TagColorRequest(BaseModel):
    name: str
    color: Literal[notes.TAG_COLORS]


class NotesOrderRequest(BaseModel):
    ids: list[int]


class NoteToVaultRequest(BaseModel):
    folder: str | None = None
    force: bool = False


@router.get("/notes")
def get_notes():
    return {"notes": notes.list_notes(), "tags": notes.list_tags()}


@router.post("/notes")
def post_note(request: NoteCreateRequest | None = None):
    request = request or NoteCreateRequest()
    return notes.create_note(request.content, request.tags)


@router.put("/notes/order")
def put_notes_order(request: NotesOrderRequest):
    notes.reorder_notes(request.ids)
    return {"status": "ok"}


@router.put("/notes/tag-color")
def put_tag_color(request: TagColorRequest):
    notes.set_tag_color(request.name, request.color)
    return {"status": "ok"}


@router.patch("/notes/{note_id}")
def patch_note(note_id: int, request: NoteUpdateRequest):
    notes.update_note(note_id, request.content, request.tags)
    return {"status": "ok"}


@router.post("/notes/{note_id}/to-vault")
def note_to_vault(note_id: int, request: NoteToVaultRequest):
    try:
        return note_export.export_note(note_id, request.folder, request.force)
    except note_export.ExportRefused as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    except Exception:
        logger.exception("Exporting note %s to the vault failed", note_id)
        raise HTTPException(status_code=502, detail="The vault service didn't respond. Try again in a moment.")


@router.delete("/notes/{note_id}")
def remove_note(note_id: int):
    notes.delete_note(note_id)
    return {"status": "ok"}
