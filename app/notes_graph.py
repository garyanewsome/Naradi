"""The notes graph page's data: Athenaeum's map of the vault (each note joined
to the notes closest to it in meaning, and to the ones it links). Athenaeum
does the maths; this just fetches it and keeps it for a few minutes, since
it only changes when the vault syncs."""

import threading
import time

import httpx
from fastapi import APIRouter, HTTPException, Query

from app.config import ATHENAEUM_HOST_HEADER, ATHENAEUM_URL

router = APIRouter()

CACHE_SECONDS = 600
_lock = threading.Lock()
_cache: dict[tuple, tuple[float, dict]] = {}


def fetch(neighbours: int, min_similarity: float) -> dict:
    key = (neighbours, min_similarity)
    with _lock:
        hit = _cache.get(key)
        if hit and time.monotonic() - hit[0] < CACHE_SECONDS:
            return hit[1]
    response = httpx.get(
        f"{ATHENAEUM_URL}/graph",
        params={"neighbours": neighbours, "min_similarity": min_similarity},
        headers={"Host": ATHENAEUM_HOST_HEADER},
        timeout=60.0,
    )
    if response.status_code == 404:
        raise LookupError("Athenaeum needs updating before it can draw the graph")
    response.raise_for_status()
    graph = response.json()
    with _lock:
        _cache[key] = (time.monotonic(), graph)
    return graph


@router.get("/notes-graph")
def get_notes_graph(neighbours: int = Query(default=3, ge=1, le=10), min_similarity: float = Query(default=0.6, ge=0, le=1)):
    try:
        return fetch(neighbours, round(min_similarity, 2))
    except LookupError as exc:
        raise HTTPException(status_code=503, detail=str(exc))
    except httpx.HTTPError as exc:
        raise HTTPException(status_code=502, detail=f"Athenaeum couldn't be reached ({type(exc).__name__})")
