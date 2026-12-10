"""Use the stored title as the only input to a family related lookup."""

from ipaddress import ip_address
from urllib.parse import urlsplit

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse, Response

from ..hoard_link import fam_open, fam_related
from ..hoard_link.related_element import RELATED_JS
from .deps import services

router = APIRouter()
RELATED_SCOPE = {"sphere": "personal"}
RELATED_TIMEOUT = 4.0
NO_STORE = {"Cache-Control": "no-store"}


def _local_url(value: str, host: str | None) -> str:
    try:
        if not value or "\\" in value or any(char.isspace() for char in value):
            return ""
        url = urlsplit(value)
        name = url.hostname
        if url.scheme not in {"http", "https"} or url.username is not None or not name:
            return ""
        if url.port == 0:
            return ""
        if name in {host, "localhost"} or ip_address(name).is_loopback:
            return value
    except ValueError:
        pass
    return ""


def _item_title(request: Request, uri: str) -> str | None:
    item = fam_open.parse(uri)
    if not item or item["app"] != "cicero" or item["locator"]:
        return None
    item_id = item["id"]
    if item["kind"] == "deck":
        sql = "SELECT title FROM decks WHERE id = ?"
    elif item["kind"] == "source" and item_id.isascii() and item_id.isdecimal() and len(item_id) <= 19:
        sql = "SELECT title FROM sources WHERE id = ?"
    else:
        return None
    row = services(request).db.one(sql, (item_id,))
    return row["title"] if row else None


@router.get(fam_related.RELATED_PATH, include_in_schema=False)
def related(request: Request, uri: str = ""):
    title = _item_title(request, uri)
    if title is None:
        return JSONResponse(fam_related.declined(), headers=NO_STORE)
    result = fam_related.related(uri=uri, title=title, scope=RELATED_SCOPE, exclude_app="cicero",
                                 limit=6, timeout_s=RELATED_TIMEOUT)
    apps = [{**app, "url": _local_url(app["url"], request.url.hostname)} for app in result["apps"]]
    return JSONResponse({**result, "apps": apps}, headers=NO_STORE)


@router.get(fam_related.RELATED_PATH + fam_related.OPEN_SUFFIX, include_in_schema=False)
def related_open(request: Request, uri: str = "", locator: str = ""):
    result = fam_related.open_target(uri, locator or None, timeout_s=RELATED_TIMEOUT)
    if result.get("ok") and not _local_url(result.get("url") or "", request.url.hostname):
        result = {"ok": False, "reason": "unavailable"}
    return JSONResponse(result, headers=NO_STORE)


@router.get(fam_related.SCRIPT_PATH, include_in_schema=False)
def related_script():
    return Response(RELATED_JS, media_type="application/javascript", headers={"Cache-Control": "no-cache"})
