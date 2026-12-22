"""/api/decks/{id}/export, /api/decks/{id}/exports and /api/exports/{id}/file."""

from __future__ import annotations

from fastapi import APIRouter, Request
from fastapi.responses import FileResponse

from .. import decks as store
from ..models import ArchiveTextBody, ExportBody, PdfBookletBody, PdfHandoutBody
from .deps import services, tool


router = APIRouter(prefix="/api")

MEDIA_TYPES = {
    "pptx": "application/vnd.openxmlformats-officedocument.presentationml.presentation",
    "pdf": "application/pdf",
    "html": "text/html; charset=utf-8",
    "md": "text/markdown; charset=utf-8",
    "designcraft": "application/vnd.designcraft+zip",
    "png": "image/png",
    "zip": "application/zip",
}


@router.post("/decks/{deck_id}/export", status_code=201)
def export_create(request: Request, deck_id: str, body: ExportBody):
    # A plain (threadpool) function: the PDF export drives a browser with a blocking API.
    return services(request).export(deck_id, body.format, slide_ids=body.slide_ids)


@router.post("/decks/{deck_id}/export/handout", status_code=201)
def export_handout(request: Request, deck_id: str, body: PdfHandoutBody):
    return tool(request, "deck_export_handout", deck_id=deck_id, **body.model_dump())


@router.post("/decks/{deck_id}/export/booklet/preview")
def preview_booklet(request: Request, deck_id: str, body: PdfBookletBody):
    return tool(request, "deck_booklet_preview", deck_id=deck_id, **body.model_dump())


@router.post("/decks/{deck_id}/export/booklet", status_code=201)
def export_booklet(request: Request, deck_id: str, body: PdfBookletBody):
    return tool(request, "deck_export_booklet", deck_id=deck_id, **body.model_dump())


@router.post("/decks/{deck_id}/archive-text", status_code=201)
def archive_text(request: Request, deck_id: str, body: ArchiveTextBody | None = None):
    return tool(request, "deck_archive_text", deck_id=deck_id, slide_ids=body.slide_ids if body else None)


@router.get("/decks/{deck_id}/exports")
def exports_list(request: Request, deck_id: str):
    return store.list_exports(services(request), deck_id)


@router.get("/exports/{export_id}/file")
def export_file(request: Request, export_id: str):
    path, view = store.export_file(services(request), export_id)
    headers = {"X-Content-Type-Options": "nosniff"}
    if view["format"] == "html":
        headers["Content-Security-Policy"] = "sandbox"  # a downloaded page opened in the browser must not reach the app's origin
    kind = "zip" if path.suffix == ".zip" else view["format"]
    if kind == "show":  # a talk in one page: handed over as a file, never opened inside the app
        kind = "html"
        headers["Content-Security-Policy"] = "sandbox"
    return FileResponse(path, media_type=MEDIA_TYPES.get(kind, "application/octet-stream"), filename=view["filename"], headers=headers)


@router.get("/animations/catalogue")
def animations_catalogue():
    from ..animations import catalogue
    return catalogue()


@router.get("/decks/{deck_id}/animations")
def animations_get(request: Request, deck_id: str):
    return services(request).animations_get(deck_id)


@router.put("/decks/{deck_id}/animations")
def animations_put(request: Request, deck_id: str, body: dict):
    return services(request).animations_set(deck_id, body)


@router.delete("/decks/{deck_id}/animations")
def animations_reset(request: Request, deck_id: str):
    return services(request).animations_reset(deck_id)


@router.get("/decks/{deck_id}/animations/preview")
def animations_preview(request: Request, deck_id: str):
    return services(request).animations_preview(deck_id)


@router.post("/decks/{deck_id}/visual-review")
def visual_review(request: Request, deck_id: str, body: dict | None = None):
    return services(request).visual_review(deck_id, fix=bool((body or {}).get("fix")))


@router.get("/decks/{deck_id}/visual-review/{name}")
def visual_review_png(request: Request, deck_id: str, name: str):
    import re
    from fastapi import HTTPException
    if not re.fullmatch(r"slide-\d{2,3}\.png", name):
        raise HTTPException(status_code=404, detail="not found")
    path = services(request).visual_review_dir(deck_id) / name
    if not path.is_file():
        raise HTTPException(status_code=404, detail="not found")
    return FileResponse(path, media_type="image/png")

