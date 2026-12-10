"""The versioned family contract and Cicero's durable delivery receipts."""

from __future__ import annotations

import json
from mimetypes import guess_type
from pathlib import Path
from typing import Generic, Literal, TypeVar
from urllib.parse import quote, urljoin, urlsplit
from urllib.request import urlopen

from pydantic import BaseModel, ValidationError

from . import decks
from .errors import CiceroError
from .hoard_link import fam_open
from .hoard_link.text import fold
from .models import ChartBlock
from .util import jdump, jload, sha256_hex


class Ref(BaseModel):
    uri: str
    revision: str
    locator: str | None = None

    def address(self) -> str:
        root = self.uri.partition("#")[0]
        return root + "#" + quote(self.locator, safe=":-_.") if self.locator else self.uri


class Scope(BaseModel):
    sphere: str
    project: str | None = None
    world: str | None = None


class Asset(BaseModel):
    file: Ref
    mime: str
    sha256: str
    size_bytes: int


class AtlasFileAddress(BaseModel):
    uri: str
    revision: str | None = None
    locator: str | None = None


class Quote(BaseModel):
    source: Ref
    excerpt: str


Payload = TypeVar("Payload")


class Envelope(BaseModel, Generic[Payload]):
    v: Literal[1]
    request_id: str
    flow_id: str
    origin: Ref
    scope: Scope
    project: Ref
    payload: Payload


class DeliveryProblem(Exception):
    def __init__(self, code: str, retryable: bool = False):
        self.code = code
        self.retryable = retryable


def failed(request_id, code, retryable=False):
    return {"status": "failed", "request_id": request_id, "code": code, "retryable": retryable}


def received(svc, request_id):
    row = svc.db.one("SELECT receipt FROM family_receipts WHERE request_id = ?", (request_id,))
    return jload(row["receipt"], {}) if row else {"status": "missing", "request_id": request_id}


def _matching_receipts(svc, scope, parameters, terms, offset, limit):
    rows = svc.db.query(
        """SELECT family_receipts.rowid AS id, request_id, decks.title,
                  coalesce(json_extract(receipt, '$.details.origin.uri'),
                           json_extract(receipt, '$.details.figure.file.uri')) AS uri,
                  coalesce(json_extract(receipt, '$.details.origin.locator'),
                           json_extract(receipt, '$.details.figure.file.locator')) AS locator,
                  (SELECT group_concat(json_extract(section.value, '$.heading'), ' ')
                   FROM json_each(envelope, '$.payload.sections') AS section) AS headings
        """ + scope + " ORDER BY family_receipts.rowid DESC",
        parameters,
    )
    matches = []
    for row in rows:
        uri = row["uri"] or ""
        locator = row["locator"]
        address = uri.partition("#")[0] + "#" + quote(locator, safe=":-_.") if locator else uri
        text = fold(" ".join((row["request_id"], row["title"], row["headings"] or "", address, locator or "")), keep_length=False)
        if all(term in text for term in terms):
            matches.append(row["id"])
    return matches[offset:offset + limit]


def list_received(svc, deck_id=None, offset=0, query=""):
    page_size = 10
    offset = max(0, offset)
    target = f"hoard://cicero/deck/{deck_id}" if deck_id else None
    scope = """FROM family_receipts JOIN decks ON decks.id = json_extract(receipt, '$.details.deck_id')
               WHERE (? IS NULL OR decks.id = ? OR json_extract(receipt, '$.details.target.uri') = ?)"""
    parameters = (deck_id, deck_id, target)
    order = " ORDER BY family_receipts.rowid DESC"
    select = "SELECT receipt, envelope, decks.title "
    terms = fold(query, keep_length=False).split()
    if terms:
        ids = _matching_receipts(svc, scope, parameters, terms, offset, page_size + 1)
        if not ids:
            return {"items": [], "next_offset": None}
        placeholders = ",".join("?" for _ in ids)
        rows = svc.db.query(select + scope + f" AND family_receipts.rowid IN ({placeholders})" + order,
                            (*parameters, *ids))
    else:
        rows = svc.db.query(select + scope + order + " LIMIT ? OFFSET ?", (*parameters, page_size + 1, offset))
    items = []
    for row in rows[:page_size]:
        receipt = jload(row["receipt"], {})
        details = receipt["details"]
        origin = details.get("origin") or details["figure"]["file"]
        sections = details.get("sections", [])
        kind = "sections" if sections else "style" if "theme_id" in details else "figure"
        headings = jload(row["envelope"], {})["payload"].get("sections", [])
        items.append({
            **receipt, "kind": kind, "deck_title": row["title"], "origin": origin,
            "sections": [{**section, "heading": original["heading"]}
                         for section, original in zip(sections, headings)],
        })
    return {"items": items, "next_offset": offset + page_size if len(rows) > page_size else None}


def project_context(svc, deck_id):
    row = svc.db.one("SELECT envelope FROM family_receipts WHERE json_extract(receipt, '$.details.deck_id') = ? "
                     "AND json_extract(receipt, '$.details.project') IS NOT NULL ORDER BY rowid DESC LIMIT 1", (deck_id,))
    envelope = jload(row["envelope"], {}) if row else {}
    return {"project": envelope.get("project"), "scope": envelope.get("scope")}


def fingerprint(operation, args):
    return sha256_hex(json.dumps([operation, args], sort_keys=True, ensure_ascii=False, separators=(",", ":")))


def receive(svc, operation, envelope, prepare, write):
    request = envelope.request_id
    body = envelope.model_dump(mode="json", exclude_none=True)
    digest = fingerprint(operation, body)

    def existing():
        row = svc.db.one("SELECT fingerprint, receipt FROM family_receipts WHERE request_id = ?", (request,))
        if row:
            return jload(row["receipt"], {}) if row["fingerprint"] == digest else failed(request, "request_mismatch")
        return None

    receipt = existing()
    if receipt is not None:
        return receipt
    written = []
    try:
        # Remote files are read before opening a local database transaction.
        prepared = prepare(svc, envelope)
        with svc.db.transaction():
            receipt = existing()
            if receipt is not None:
                return receipt
            result, outputs, details = write(svc, envelope, prepared, written)
            receipt = {"status": "done", "request_id": request, "result": result, "outputs": outputs, "details": details}
            svc.db.execute("INSERT INTO family_receipts VALUES (?, ?, ?, ?)", (request, digest, jdump(body), jdump(receipt)))
    except (DeliveryProblem, CiceroError) as error:
        for path in written:
            path.unlink(missing_ok=True)
        return failed(request, error.code, getattr(error, "retryable", False))
    except Exception:
        for path in written:
            path.unlink(missing_ok=True)
        raise
    return receipt


def deck_ref(svc, deck_id, deck=None):
    if deck is None:
        deck = decks.deck_view(svc, deck_id)
    edition = {key: value for key, value in deck.items() if key not in ("created_at", "updated_at", "pinned", "template")}
    if deck.get("template"):
        edition["template"] = {key: value for key, value in deck["template"].items() if key != "path"}
    from .animations import AnimationStore

    edition["title_settings"] = svc.db.get_setting("titles:" + deck_id, {})
    edition["animation_settings"] = AnimationStore(svc.config.data_dir).get(deck_id)
    return {"uri": deck["ref"], "revision": fingerprint("deck", edition)}


def slide_ref(slide):
    return {"uri": f"hoard://cicero/slide/{slide['id']}", "revision": str(slide["revision"])}


def _atlas_revision(svc, address: AtlasFileAddress):
    parsed = fam_open.parse(address.uri)
    if not parsed or (parsed["app"], parsed["kind"]) != ("atlas", "file"):
        raise DeliveryProblem("file_address")
    arguments = {"file_id": parsed["id"], "reason": "Resolve the registered file revision for a slide"}
    if address.revision:
        arguments["revision"] = address.revision
    answer = svc.family_call("atlas", "atlas_file_revision", arguments)
    if not answer.get("ok"):
        raise DeliveryProblem("atlas_unavailable", True)
    return parsed, answer.get("result") or {}


def atlas_catalogue_files(svc, query, offset):
    offset = max(0, offset)
    answer = svc.family_call("atlas", "atlas_catalogue_search", {"query": query, "offset": offset})
    result = answer.get("result")
    if not answer.get("ok") or not isinstance(result, dict):
        raise CiceroError("Could not read the Atlas file catalogue.", code="atlas_unavailable")
    items = [{"uri": file["uri"], "title": file.get("title") or file["id"], "present": file.get("exists", True),
              "project_title": file.get("project")}
             for file in result.get("files", [])]
    return {"items": items, "next_offset": offset + len(items) if result.get("has_more") and items else None}


def atlas_project_files(svc, project, query, offset):
    parsed = fam_open.parse(project)
    if not parsed or (parsed["app"], parsed["kind"]) != ("atlas", "project"):
        raise CiceroError("Enter a registered Atlas project address.", code="atlas_project")
    offset = max(0, offset)
    limit = 12
    answer = svc.family_call("atlas", "atlas_files_search", {
        "project_id": parsed["id"], "query": query, "offset": offset, "limit": limit,
    })
    result = answer.get("result")
    if not answer.get("ok") or not isinstance(result, dict):
        raise CiceroError("Could not read the project's Atlas files.", code="atlas_unavailable")
    items = [{"uri": file["uri"], "title": file.get("title") or file["id"], "present": file.get("exists", True)}
             for file in result.get("files", [])]
    return {"items": items, "next_offset": offset + limit if result.get("has_more") else None}


def atlas_revision_history(svc, uri):
    try:
        _, descriptor = _atlas_revision(svc, AtlasFileAddress(uri=uri))
    except DeliveryProblem as error:
        raise CiceroError("Could not read the file's Atlas revision history.", code=error.code) from error
    return {"current": descriptor.get("current"), "items": descriptor.get("history") or []}


def resolve_atlas_asset(svc, address: AtlasFileAddress) -> Asset:
    parsed, descriptor = _atlas_revision(svc, address)
    if descriptor.get("state") != "available":
        raise DeliveryProblem("revision_unavailable", True)
    ref = descriptor.get("ref") or {}
    revision = ref.get("revision") or ""
    digest = revision.removeprefix("sha256:")
    size = descriptor.get("size_bytes")
    if size is None:
        size = next((entry["size"] for entry in (descriptor.get("history") or [])
                     if entry.get("revision") == revision), None)
    if not ref.get("uri") or len(digest) != 64 or size is None:
        raise DeliveryProblem("atlas_unavailable", True)
    mime, _ = guess_type(descriptor.get("filename") or "")
    return Asset(file=Ref(uri=ref["uri"], revision=revision, locator=address.locator or parsed["locator"]),
                 mime=mime or "application/octet-stream", sha256=digest, size_bytes=size)


def download(svc, asset):
    ref = asset.file
    parsed = fam_open.parse(ref.uri)
    if not parsed or (parsed["app"], parsed["kind"]) != ("atlas", "file"):
        raise DeliveryProblem("revision_unavailable")
    answer = svc.family_call("atlas", "atlas_file_download", {
        "file_id": parsed["id"], "revision": ref.revision,
        "reason": "Read the exact source file for the presentation delivery",
    })
    if not answer.get("ok"):
        raise DeliveryProblem("atlas_unavailable", True)
    descriptor = answer.get("result") or {}
    path = descriptor.get("download_url", "")
    if descriptor.get("state") != "available" or not path:
        raise DeliveryProblem("revision_unavailable", True)
    atlas = fam_open.apps().get("atlas", {}).get("url")
    if not atlas:
        raise DeliveryProblem("atlas_unavailable", True)
    url = urljoin(atlas.rstrip("/") + "/", path)
    if urlsplit(url).netloc != urlsplit(atlas).netloc:
        raise DeliveryProblem("atlas_unavailable", True)
    try:
        with urlopen(url, timeout=30) as response:
            data = response.read(asset.size_bytes + 1)
    except OSError as error:
        raise DeliveryProblem("atlas_unavailable", True) from error
    if len(data) != asset.size_bytes or sha256_hex(data) != asset.sha256.lower():
        raise DeliveryProblem("revision_unavailable", True)
    return data, Path(descriptor.get("filename") or "figure").name


def chart_from_bytes(data):
    try:
        return ChartBlock.model_validate_json(data).model_dump(exclude_none=True)
    except ValidationError as error:
        raise DeliveryProblem("chart_format") from error


def read_atlas_chart(svc, address: AtlasFileAddress):
    asset = resolve_atlas_asset(svc, address)
    if asset.mime != "application/json":
        raise DeliveryProblem("chart_format")
    data, filename = download(svc, asset)
    return asset, chart_from_bytes(data), filename


def atlas_chart_preview(svc, address: AtlasFileAddress):
    try:
        return chart_sample(*read_atlas_chart(svc, address))
    except DeliveryProblem as error:
        raise CiceroError("Could not preview the Atlas chart data.", code=error.code) from error


CHART_DATA_FIELDS = ("values", "x_values", "lower", "upper", "sizes")


def chart_sample(asset, chart, filename):
    categories, series = chart["categories"], chart["series"]
    point_count = max([len(categories), *(len(item["values"]) for item in series)])
    sample_size = 5
    return {
        "source": asset.file.model_dump(exclude_none=True),
        "title": chart.get("title") or filename,
        "unit": chart.get("unit"),
        "point_count": point_count,
        "sample_count": min(point_count, sample_size),
        "categories": categories[:sample_size],
        "series": [{"name": item["name"], **{key: item[key][:sample_size] for key in CHART_DATA_FIELDS if key in item}}
                   for item in series],
    }


def save_quote(svc, deck_id, record: Quote, title):
    address = record.source.address()
    source = decks.add_source_text(svc, deck_id, title, f"{address}\n\n{record.excerpt}", "markdown")
    svc.db.execute("UPDATE sources SET origin_uri = ? WHERE id = ?", (address, source["id"]))
    svc.db.execute("INSERT INTO family_quotes VALUES (?, ?)", (source["id"], jdump(record.model_dump(exclude_none=True))))
    return source["id"]


def save_chart_source(svc, deck_id, asset: Asset, filename, block):
    excerpt = jdump({key: block[key] for key in ("categories", "series")})
    return save_quote(svc, deck_id, Quote(source=asset.file, excerpt=excerpt), filename)


def save_image(svc, deck_id, asset, data, filename, written):
    if asset.mime == "image/svg+xml":
        saved = decks.add_svg_asset(svc, deck_id, data, filename)
    else:
        saved = decks.add_asset(svc, deck_id, data, filename)
    asset_id = saved["asset_id"]
    if not saved.get("reused"):
        written.append(decks.asset_info(svc, asset_id)["path"])
    return asset_id
