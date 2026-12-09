"""/api/decks/{id}/sources: pasted text (JSON) or a document (multipart)."""

from __future__ import annotations

from fastapi import APIRouter, Request
from pydantic import BaseModel
from fastapi.concurrency import run_in_threadpool
from starlette.datastructures import UploadFile
from starlette.formparsers import MultiPartException, MultiPartParser
from starlette.requests import ClientDisconnect

from .. import decks as store
from ..errors import CiceroError, NotFound, UploadTooLarge
from ..models import FamilyPassage, SourceText
from .deps import services, tool

router = APIRouter(prefix="/api")


class SourceFamily(BaseModel):
    uri: str


class _MultipartTooLarge(MultiPartException):
    """Use the parser's error path so partially written files are closed."""


async def read_upload(request: Request, limit: int) -> tuple[bytes, str, dict]:
    """Bound the multipart stream and close all parts after reading the file."""
    body_limit = limit + 1024 * 1024  # framing and metadata fields
    language = request.headers.get("accept-language", "").split(",", 1)[0].split(";", 1)[0].strip().lower()
    spanish = language.split("-", 1)[0] == "es"
    declared = request.headers.get("content-length")
    if declared and declared.isdecimal() and int(declared) > body_limit:
        raise UploadTooLarge(limit, spanish=spanish)

    if request.headers.get("content-type", "").split(";", 1)[0].strip().lower() != "multipart/form-data":
        raise CiceroError("Send the document as a multipart field named 'file'.")

    async def bounded_stream():
        size = 0
        try:
            async for chunk in request.stream():
                size += len(chunk)
                if size > body_limit:
                    raise _MultipartTooLarge("Multipart body exceeds the upload limit.")
                yield chunk
        except ClientDisconnect as error:
            raise MultiPartException("The upload was interrupted.") from error

    try:
        form = await MultiPartParser(request.headers, bounded_stream()).parse()
    except _MultipartTooLarge as error:
        raise UploadTooLarge(limit, spanish=spanish) from error
    except MultiPartException as error:
        raise CiceroError(error.message) from error
    try:
        upload = form.get("file")
        if not isinstance(upload, UploadFile):
            raise CiceroError("Send the document as a multipart field named 'file'.")
        if upload.size is not None and upload.size > limit:
            raise UploadTooLarge(limit, spanish=spanish)
        data = await upload.read(limit + 1)
        if len(data) > limit:
            raise UploadTooLarge(limit, spanish=spanish)
        return data, upload.filename or "", {k: v for k, v in form.items() if isinstance(v, str)}
    finally:
        await form.close()


@router.post("/decks/{deck_id}/sources", status_code=201)
async def sources_add(request: Request, deck_id: str):
    svc = services(request)
    if request.headers.get("content-type", "").lower().startswith("multipart/"):
        data, filename, fields = await read_upload(request, svc.config.max_upload_bytes)
        source = await run_in_threadpool(store.add_source_file, svc, deck_id, data, filename)
        if fields.get("title", "").strip():  # a title typed in the form wins over the one found in the file
            svc.db.execute("UPDATE sources SET title = ? WHERE id = ?", (fields["title"].strip()[:300], source["id"]))
            source["title"] = fields["title"].strip()[:300]
        return source
    try:
        payload = await request.json()
    except ValueError as error:
        raise CiceroError("Send JSON {title, text} or a multipart file.") from error
    body = SourceText.model_validate(payload)
    return await run_in_threadpool(store.add_source_text, svc, deck_id, body.title or "Text", body.text, body.kind)


@router.post("/decks/{deck_id}/sources/family", status_code=201)
async def sources_add_family(request: Request, deck_id: str):
    body = SourceFamily.model_validate(await request.json())
    return await run_in_threadpool(tool, request, "source_add_family", deck_id=deck_id, uri=body.uri)


@router.get("/family/sources")
def search_family(request: Request, query: str):
    return tool(request, "source_search_family", query=query)


@router.post("/decks/{deck_id}/sources/family/passage", status_code=201)
def add_family_passage(request: Request, deck_id: str, body: FamilyPassage):
    return tool(request, "source_add_family_passage", deck_id=deck_id, **body.model_dump())


@router.get("/decks/{deck_id}/sources")
def sources_list(request: Request, deck_id: str):
    return tool(request, "source_list", deck_id=deck_id)


@router.get("/decks/{deck_id}/sources/{source_id}")
def sources_get(request: Request, deck_id: str, source_id: int, offset: int = 0, max_chars: int = 12000):
    return tool(request, "source_get", deck_id=deck_id, source_id=source_id, offset=offset, max_chars=max_chars)


@router.get("/sources/{source_id}/deck")
def source_deck(request: Request, source_id: int):
    """The deck a source belongs to: how hoard://cicero/source/<id> (which carries no deck) finds its page."""
    row = services(request).db.one("SELECT id, deck_id FROM sources WHERE id = ?", (source_id,))
    if row is None:
        raise NotFound(f"Source {source_id} not found.")
    return {"source_id": row["id"], "deck_id": row["deck_id"]}


@router.delete("/decks/{deck_id}/sources/{source_id}")
def sources_delete(request: Request, deck_id: str, source_id: int):
    return store.remove_source(services(request), deck_id, source_id)


@router.post("/import/pptx", status_code=201)
async def import_pptx(request: Request):
    """A new deck from an existing PPTX: multipart ``file`` (with optional ``title``, ``theme``, ``language`` fields) or JSON ``{path, ...}``."""
    from .. import pptx_import
    svc = services(request)
    if request.headers.get("content-type", "").lower().startswith("multipart/"):
        data, filename, fields = await read_upload(request, svc.config.max_upload_bytes)
        if not filename.lower().endswith(".pptx"):
            raise CiceroError("Choose a .pptx presentation.")
        res = await run_in_threadpool(pptx_import.import_bytes, svc, data, filename, title=fields.get("title") or None,
                                      theme=fields.get("theme") or None, language=fields.get("language") or None)
        deck = res.pop("deck")
        return {**res, "deck_id": deck["id"], "title": deck["title"], "deck": deck}
    try:
        body = await request.json()
    except ValueError as error:
        raise CiceroError("Send a multipart file or JSON {path}.") from error
    return await run_in_threadpool(tool, request, "deck_import_pptx", **(body or {}))
