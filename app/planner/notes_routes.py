"""The Notes page's routes. Separate from notes.py because copying a note into
the vault needs note_export, which itself reads notes.py."""

import logging

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from app import note_export
from app.planner import notes

logger = logging.getLogger("naradi")

router = APIRouter()


class NoteUpdateRequest(BaseModel):
    content: str


class NotesOrderRequest(BaseModel):
    ids: list[int]


class NoteToVaultRequest(BaseModel):
    folder: str | None = None
    force: bool = False


@router.get("/notes")
def get_notes():
    return {"notes": notes.list_notes()}


@router.post("/notes")
def post_note():
    return notes.create_note()


@router.put("/notes/order")
def put_notes_order(request: NotesOrderRequest):
    notes.reorder_notes(request.ids)
    return {"status": "ok"}


@router.patch("/notes/{note_id}")
def patch_note(note_id: int, request: NoteUpdateRequest):
    notes.update_note(note_id, request.content)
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
