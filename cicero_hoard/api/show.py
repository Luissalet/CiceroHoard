"""The live talk between the presenter's page, the audience's window and the phone: pushed state, pointer and remote."""

from __future__ import annotations

import asyncio
import json
from typing import Any, Optional

from fastapi import APIRouter, Request
from fastapi.responses import HTMLResponse, StreamingResponse
from pydantic import BaseModel, Field

from .. import presentation
from .decks import PREVIEW_HEADERS
from .deps import services, tool

router = APIRouter(prefix="/api")


@router.get("/decks/{deck_id}/versions")
def versions_get(request: Request, deck_id: str, minutes: Optional[float] = None):
    return tool(request, "deck_versions", deck_id=deck_id, minutes=minutes)


@router.post("/decks/{deck_id}/versions", status_code=201)
def versions_create(request: Request, deck_id: str, body: dict[str, Any]):
    return tool(request, "deck_version_create", **{**body, "deck_id": deck_id})


@router.post("/decks/{deck_id}/versions/update")
def versions_update(request: Request, deck_id: str, body: dict[str, Any]):
    return tool(request, "deck_version_update", **{**body, "deck_id": deck_id})


@router.get("/decks/{deck_id}/talk")
def talk_get(request: Request, deck_id: str):
    from ..talk import talk
    return talk(services(request), deck_id)


@router.get("/decks/{deck_id}/live/{session_id}/slides.html", response_class=HTMLResponse)
def live_slides(request: Request, deck_id: str, session_id: str):
    svc = services(request)
    presentation.validate_room(svc, deck_id, session_id)
    return HTMLResponse(svc.preview_html(deck_id), headers=PREVIEW_HEADERS)


@router.get("/decks/{deck_id}/live/{session_id}/events")
async def live_events(request: Request, deck_id: str, session_id: str):
    svc = services(request)
    loop = asyncio.get_running_loop()
    waiting: asyncio.Queue = asyncio.Queue()

    def put(message: dict[str, Any]) -> None:
        if waiting.qsize() < 300:
            loop.call_soon_threadsafe(waiting.put_nowait, message)

    first = presentation.validate_room(svc, deck_id, session_id)
    stop = svc.presentations.listen(deck_id, session_id, put)

    async def stream():
        try:
            message: Optional[dict[str, Any]] = {"type": "state", "state": first}
            while not await request.is_disconnected():
                yield ": \n\n" if message is None else f"data: {json.dumps(message, ensure_ascii=False)}\n\n"
                if message and message["type"] == "replaced":
                    return
                try:
                    message = await asyncio.wait_for(waiting.get(), 5)
                except asyncio.TimeoutError:
                    message = None
        finally:
            stop()

    return StreamingResponse(stream(), media_type="text/event-stream", headers={"Cache-Control": "no-store", "X-Accel-Buffering": "no"})


class Pointer(presentation.PointerArgs):
    from_: str = Field("", alias="from", max_length=40)


@router.post("/decks/{deck_id}/live/{session_id}/pointer")
def live_pointer(request: Request, deck_id: str, session_id: str, body: Pointer):
    presentation.point(services(request), deck_id, session_id, body, sender=body.from_)
    return {"ok": True}


@router.post("/decks/{deck_id}/live/{session_id}/media")
def live_media(request: Request, deck_id: str, session_id: str, body: dict):
    return tool(request, "deck_media_control", **{**body, "deck_id": deck_id})


@router.post("/decks/{deck_id}/live-adopt")
def live_adopt(request: Request, deck_id: str, body: presentation.AdoptBody):
    return presentation.adopt(services(request), deck_id, body)


class PhoneBody(BaseModel):
    address: str = Field("", max_length=60)


@router.get("/decks/{deck_id}/phone")
def phone_get(request: Request, deck_id: str):
    view = services(request).remote.view()
    return view if view.get("deck_id") == deck_id else {"on": False}


@router.post("/decks/{deck_id}/phone")
def phone_open(request: Request, deck_id: str, body: PhoneBody):
    return services(request).remote.open(deck_id, body.address)


@router.delete("/decks/{deck_id}/phone")
def phone_close(request: Request, deck_id: str):
    return services(request).remote.close()


@router.get("/decks/{deck_id}/short")
def short_get(request: Request, deck_id: str):
    return tool(request, "deck_short_version", deck_id=deck_id)


@router.post("/decks/{deck_id}/short")
def short_set(request: Request, deck_id: str, body: dict):
    return tool(request, "deck_short_version", **{**body, "deck_id": deck_id})


@router.post("/decks/{deck_id}/preflight")
def preflight_run(request: Request, deck_id: str, body: dict):
    # a plain function, so it runs in a thread: it drives a browser with a blocking API
    return tool(request, "deck_preflight", **{**body, "deck_id": deck_id})


@router.post("/decks/{deck_id}/package", status_code=201)
def package_make(request: Request, deck_id: str, body: dict):
    return tool(request, "deck_package", **{**body, "deck_id": deck_id})
