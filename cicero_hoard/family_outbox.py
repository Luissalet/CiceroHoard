"""Send native presentation material through Atlas and keep the destination receipts."""

from __future__ import annotations

import base64
import tempfile
from pathlib import Path
from typing import Literal
from urllib.parse import quote, urlencode

from pydantic import BaseModel, ValidationError

from . import decks, family_delivery
from .errors import CiceroError
from .family_delivery import AtlasFileAddress, DeliveryProblem, Ref, Scope
from .figure_handoff import ChartExportBody, export_chart_changes
from .hoard_link import fam_open
from .hoard_link.atomic import write_bytes_atomic
from .hoard_link.text import fold
from .util import jdump, jload, sha256_hex, slugify


DESTINATIONS = {
    "archive": ("kafka", "archive_revision"),
    "campaign": ("mercator", "campaign_draft_from_asset"),
    "production": ("prospero", "production_from_board"),
}
CHUNK_BYTES = 192 * 1024


class SendBody(BaseModel):
    destination: Literal["archive", "campaign", "production"]
    project: Ref
    scope: Scope | None = None
    request_id: str | None = None
    flow_id: str | None = None
    dossier: Ref | None = None
    previous: Ref | None = None
    slide_id: str | None = None
    slide_ids: list[str] | None = None
    channel: str = "social"
    caption: str = ""
    frame_rate: float = 25
    duration_ms: int = 5000
    style: Ref | None = None


class ArchiveDossierBody(BaseModel):
    title: str


class ArchiveChartChangesBody(ChartExportBody):
    dossier: Ref


class RepeatSendBody(BaseModel):
    slide_ids: list[str] | None = None


def _proxy(svc, app, name, args, reason):
    answer = svc.family_call(app, name, {**args, "reason": reason}, timeout=45)
    result = answer.get("result")
    if not answer.get("ok") or not isinstance(result, dict):
        raise DeliveryProblem("atlas_unavailable" if app == "atlas" else "destination_unavailable", True)
    return result


def prepare_archive_dossier(svc, deck_id, title):
    deck = decks._deck_row(svc, deck_id)
    try:
        result = _proxy(svc, "kafka", "kafka_dossier_prepare", {"question": title, "lang": deck["language"]},
                        "Prepare the dossier from the presentation delivery form")
        reference = Ref.model_validate(result.get("reference"))
    except (DeliveryProblem, ValidationError) as error:
        raise CiceroError("Could not prepare the document dossier.", code="dossier_unavailable") from error
    return {"reference": reference.model_dump(exclude_none=True)}


def archive_chart_changes(svc, deck_id, slide_id, args: ArchiveChartChangesBody):
    target = fam_open.parse(args.dossier.uri)
    if not target or (target["app"], target["kind"]) != ("kafka", "dossier"):
        raise CiceroError("Choose a document dossier.", code="dossier_required")
    address = AtlasFileAddress(uri=args.uri, revision=args.revision, locator=args.locator)
    report = export_chart_changes(svc, deck_id, slide_id, args.block_index, address,
                                  slide_revision=args.slide_revision, series_index=args.series_index,
                                  row_number=args.row_number, lang=args.lang)
    slide_uri = f"hoard://cicero/slide/{slide_id}"
    if args.lang == "es":
        title = f"{report['title']} · Cambios del gráfico"
        origin = f"Diapositiva de origen {slide_uri} · Revisión {report['slide_revision']}"
    else:
        title = f"{report['title']} · Chart changes"
        origin = f"Source slide {slide_uri} · Revision {report['slide_revision']}"
    try:
        receipt = _proxy(svc, "kafka", "kafka_dossier_add_citation", {
            "dossier": target["id"], "title": title,
            "citation": {"source": report["source"], "excerpt": origin + "\n\n" + report["csv"]},
        }, "Keep the chart comparison and its exact source in the document dossier")
    except DeliveryProblem as error:
        raise CiceroError("Could not send chart changes to the archive.", code="destination_unavailable") from error
    destination = receipt.get("result") or {}
    if receipt.get("status") != "done" or not destination.get("uri") or not receipt.get("request_id"):
        raise CiceroError("The archive did not confirm the chart comparison.", code="destination_unavailable")
    saved_slide = family_delivery.slide_ref({"id": slide_id, "revision": report["slide_revision"]})
    comparison = {"title": report["title"], "source": report["source"], "row_count": report["row_count"]}
    options = {"destination": "chart_comparison", "dossier": args.dossier.model_dump(exclude_none=True),
               "slide_ids": [slide_id], "_slide_refs": [saved_slide], "comparison": comparison}
    envelope = {"origin": saved_slide, "payload": comparison}
    digest = family_delivery.fingerprint("chart-comparison", [deck_id, options, report["csv"]])
    svc.db.execute("INSERT OR IGNORE INTO family_outbox VALUES (?, ?, ?, ?, ?, ?, ?)",
                   (receipt["request_id"], deck_id, digest, jdump(options), jdump(envelope), "[]", jdump(receipt)))
    svc.refs_link(slide_uri, destination["uri"], "delivered_as")
    return receipt


def _archive_dossier_status(svc, detail, **kwargs):
    try:
        return _proxy(svc, "kafka", "kafka_dossier_status", {"detail": detail, **kwargs},
                      "Look up a dossier for the presentation delivery")
    except DeliveryProblem as error:
        raise CiceroError("Could not read the archive dossiers.", code="dossier_unavailable") from error


def archive_dossiers(svc, query, offset):
    dossiers = _archive_dossier_status(svc, "index").get("dossiers", [])
    terms = fold(query, keep_length=False).split()
    matches = [{"id": item["id"], "title": item["question"]} for item in dossiers
               if all(term in fold(item["question"], keep_length=False) for term in terms)]
    offset = max(0, offset)
    end = offset + 12
    return {"items": matches[offset:end], "previous_offset": max(0, offset - 12) if offset else None,
            "next_offset": end if end < len(matches) else None}


def archive_dossier_ref(svc, dossier_id):
    status = _archive_dossier_status(svc, "state", dossier=dossier_id).get("status") or {}
    updated = status.get("updated_ts")
    if status.get("id") != dossier_id or updated is None:
        raise CiceroError("The dossier revision is unavailable.", code="dossier_unavailable")
    address = f"hoard://kafka/dossier/{quote(dossier_id, safe='')}"
    return {"reference": {"uri": address, "revision": str(updated)}, "title": status.get("question", "")}


def _rows(svc, deck_id):
    return svc.db.query("SELECT * FROM family_outbox WHERE deck_id = ? ORDER BY rowid DESC", (deck_id,))


def list_sent(svc, deck_id):
    decks._deck_row(svc, deck_id)
    context = family_delivery.project_context(svc, deck_id)
    items = []
    previews = {}
    for row in _rows(svc, deck_id):
        options = jload(row["options"], {})
        item = {"destination": options["destination"], "receipt": jload(row["receipt"], {})}
        if options.get("dossier") is not None:
            item["target"] = options["dossier"]
        if options.get("slide_ids") is not None:
            item["slide_ids"] = options["slide_ids"]
        if item["receipt"]["status"] == "done":
            destination_fields = {
                "archive": ("dossier",),
                "campaign": ("channel", "caption", "slide_id"),
                "production": ("duration_ms", "frame_rate", "style"),
            }.get(item["destination"])
            if destination_fields is not None:
                item["settings"] = {key: options[key] for key in ("project", "scope", *destination_fields) if key in options}
            if "comparison" in options:
                item["comparison"] = options["comparison"]
            sent = []
            for source in _sent_slides(row, options):
                key = (source["uri"], source.get("revision"))
                if key not in previews:
                    previews[key] = _sent_preview(svc, deck_id, source)
                if previews[key]:
                    sent.append(_receipt_preview(previews[key], item["receipt"]["request_id"]))
            item["sent_previews"] = sent
        items.append(item)
    return {**context, "items": items}


_PENDING_FILTER = (
    "json_extract(receipt, '$.status') = 'pending' OR "
    "(json_extract(receipt, '$.status') = 'failed' AND json_extract(receipt, '$.retryable') = 1)"
)


def pending_counts(svc):
    rows = svc.db.query(f"SELECT deck_id, COUNT(*) AS total FROM family_outbox WHERE {_PENDING_FILTER} GROUP BY deck_id")
    return {row["deck_id"]: row["total"] for row in rows}


def list_pending(svc, deck_id):
    decks._deck_row(svc, deck_id)
    rows = svc.db.query(
        f"SELECT * FROM family_outbox WHERE deck_id = ? AND ({_PENDING_FILTER}) ORDER BY rowid DESC", (deck_id,),
    )
    slides = {f"hoard://cicero/slide/{row['id']}": row for row in
              svc.db.query("SELECT id, title FROM slides WHERE deck_id = ?", (deck_id,))} if rows else {}
    items = []
    for row in rows:
        options = jload(row["options"], {})
        receipt = jload(row["receipt"], {})
        item = {"destination": options["destination"], "receipt": receipt}
        source = next((ref for ref in _sent_slides(row, options) if ref["uri"] in slides), None)
        if source:
            slide = slides[source["uri"]]
            item.update(title=slide["title"], source=source,
                        open_url=_editor_receipt_url(deck_id, slide["id"], receipt["request_id"]))
        items.append(item)
    return {"items": items}


def _sent_slides(row, options):
    if "_slide_refs" in options:
        return options["_slide_refs"]
    payload = jload(row["envelope"], {}).get("payload", {})
    if options["destination"] == "campaign":
        return [payload["creative"]] if payload.get("creative") else []
    if options["destination"] == "production":
        return [shot["source"] for shot in payload.get("shots", [])]
    return [{"uri": f"hoard://cicero/slide/{slide_id}"} for slide_id in options.get("slide_ids", [])]


def _sent_preview(svc, deck_id, source):
    slide = fam_open.parse(source["uri"])
    revision = str(source.get("revision") or "")
    if not slide or (slide["app"], slide["kind"]) != ("cicero", "slide") or not revision.isdecimal():
        return None
    slide_id = slide["id"]
    row = svc.db.one(
        "SELECT json_extract(r.snapshot, '$.title') AS title FROM revisions AS r "
        "JOIN slides AS s ON s.id = r.slide_id WHERE s.deck_id = ? AND s.id = ? AND r.revision = ?",
        (deck_id, slide_id, int(revision)),
    )
    if not row:
        return None
    base = f"/api/decks/{quote(deck_id, safe='')}/slides/{quote(slide_id, safe='')}"
    return {"title": row["title"], "source": source, "url": f"{base}/revisions/{revision}/preview.html"}


def _receipt_preview(preview, request_id):
    return {**preview, "url": preview["url"] + "?" + urlencode({"receipt": request_id})} if preview else None


def _editor_receipt_url(deck_id, slide_id, request_id):
    query = urlencode({"slide": slide_id, "receipt": request_id})
    return f"/#/deck/{quote(deck_id, safe='')}/slides?{query}"


def preview_receipt_url(svc, deck_id, slide_id, revision, request_id):
    row = svc.db.one("SELECT * FROM family_outbox WHERE deck_id = ? AND request_id = ?", (deck_id, request_id))
    if not row or jload(row["receipt"], {}).get("status") != "done":
        return None
    sources = _sent_slides(row, jload(row["options"], {}))
    slide_uri = f"hoard://cicero/slide/{slide_id}"
    if any(source["uri"] == slide_uri and str(source.get("revision")) == str(revision) for source in sources):
        return _editor_receipt_url(deck_id, slide_id, request_id)
    return None


def list_slide_sends(svc, deck_id, slide_id):
    decks._slide_row(svc, deck_id, slide_id)
    address = f"hoard://cicero/slide/{slide_id}"
    items = []
    for row in _rows(svc, deck_id):
        options = jload(row["options"], {})
        source = next((ref for ref in _sent_slides(row, options) if ref["uri"] == address), None)
        if source:
            receipt = jload(row["receipt"], {})
            item = {"source": source, "destination": options["destination"], "receipt": receipt}
            if "comparison" in options:
                item["comparison"] = options["comparison"]
            if receipt["status"] == "done":
                item["preview"] = _receipt_preview(_sent_preview(svc, deck_id, source), receipt["request_id"])
            items.append(item)
    return {"items": items}


def _cached_previous(svc, deck_id, dossier, slide_ids):
    for row in _rows(svc, deck_id):
        options, receipt = jload(row["options"], {}), jload(row["receipt"], {})
        saved = options.get("slide_ids")
        same_selection = saved is None if slide_ids is None else saved is not None and set(saved) == set(slide_ids)
        if (options["destination"] == "archive" and (options.get("dossier") or {}).get("uri") == dossier["uri"]
                and same_selection and receipt["status"] == "done"):
            return receipt["result"]
    return None


def _envelope(request_id, args, origin):
    project = args.project.model_dump(exclude_none=True)
    parsed = fam_open.parse(project["uri"])
    if not parsed or (parsed["app"], parsed["kind"]) != ("atlas", "project"):
        raise DeliveryProblem("project_address")
    scope = args.scope or Scope(sphere="work", project=parsed["id"])
    return {"v": 1, "request_id": request_id, "flow_id": args.flow_id or request_id,
            "origin": origin, "scope": scope.model_dump(exclude_none=True), "project": project}, parsed["id"]


def _artifact_dir(svc, request_id):
    return svc.config.data_dir / "family-deliveries" / sha256_hex(request_id)


def _pdf(svc, deck):
    from .advanced import static_deck
    from .export_pdf import build_pdf

    snapshot = static_deck(svc, deck)
    if snapshot.get("template"):
        folder, _ = svc._native_snapshot(snapshot)
        return (folder / "slides.pdf").read_bytes()
    return (svc._pdf_fn or build_pdf)(snapshot, assets=svc.assets_lookup())


def _pngs(svc, deck):
    from .advanced import hydrate
    from .visual_review import measure

    snapshot = hydrate(svc, deck)
    with tempfile.TemporaryDirectory(prefix="cicero-family-preview-") as tmp:
        folder = Path(tmp)
        rows = (svc._visual_measure_fn or measure)(snapshot, assets=svc.assets_lookup(), png_dir=folder,
                                                    **svc._review_scene(snapshot))
        return [Path(row["png"]).read_bytes() for row in rows]


def _prepare(svc, deck, args, stamp, request_id):
    if args.slide_ids is not None:
        deck = decks.deck_export_selection(deck, args.slide_ids)
    slides = deck["slides"]
    if not slides:
        raise DeliveryProblem("no_slides")
    source = stamp["origin"]
    name = slugify(deck["title"])
    items = []
    if args.destination == "archive":
        if args.dossier is None:
            raise DeliveryProblem("dossier_required")
        dossier = args.dossier.model_dump(exclude_none=True)
        sources = deck["sources"]
        if args.slide_ids is not None:
            by_id = {source["id"]: source for source in sources}
            cited = dict.fromkeys(source_id for slide in deck["slides"] for source_id in slide["sources"])
            sources = [by_id[source_id] for source_id in cited if source_id in by_id]
        else:
            sources = sorted(sources, key=lambda source: not bool(source.get("origin_quote")))
        citations = []
        # Other sources still have a precise local text snapshot when no original revision was recorded.
        for item in sources:
            if item.get("origin_quote"):
                citations.append(item["origin_quote"])
            else:
                row = svc.db.one("SELECT text, sha256 FROM sources WHERE id = ?", (item["id"],))
                citations.append({"source": {"uri": f"hoard://cicero/source/{item['id']}", "revision": row["sha256"]},
                                  "excerpt": row["text"][:1500]})
        payload = {"dossier": dossier, "citations": citations}
        previous = args.previous.model_dump(exclude_none=True) if args.previous else _cached_previous(
            svc, deck["id"], dossier, args.slide_ids,
        )
        if previous:
            payload["previous"] = previous
        items.append((name + ".pdf", "application/pdf", source, _pdf(svc, deck)))
    else:
        if args.destination == "campaign":
            slides = decks.ordered_selection(slides, [args.slide_id]) if args.slide_id else slides[:1]
        images = _pngs(svc, {**deck, "slides": slides})
        if len(images) != len(slides):
            raise DeliveryProblem("render_unavailable", True)
        for slide, data in zip(slides, images):
            items.append((f"{name}-{slide['position']}.png", "image/png", family_delivery.slide_ref(slide), data))
        if args.destination == "campaign":
            payload = {"creative": items[0][2], "channel": args.channel, "caption": args.caption or slides[0]["title"] or deck["title"]}
        else:
            payload = {"frame_rate": args.frame_rate, "shots": [
                {"key": slide["id"], "source": item[2], "caption": slide["title"], "duration_ms": args.duration_ms}
                for slide, item in zip(slides, items)
            ]}
            if args.style:
                payload["style"] = args.style.model_dump(exclude_none=True)

    folder = _artifact_dir(svc, request_id)
    folder.mkdir(parents=True, exist_ok=True)
    records = []
    for index, (filename, mime, origin, data) in enumerate(items):
        write_bytes_atomic(folder / str(index), data)
        records.append({"name": filename, "mime": mime, "origin": origin,
                        "sha256": sha256_hex(data), "size_bytes": len(data)})
    return {**stamp, "payload": payload}, records, [family_delivery.slide_ref(slide) for slide in slides]


def _upload(svc, project_id, envelope, record, index):
    request = envelope["request_id"]
    upload_id = family_delivery.fingerprint("upload", [request, index])[:48]
    try:
        data = (_artifact_dir(svc, request) / str(index)).read_bytes()
    except OSError as error:
        raise DeliveryProblem("revision_unavailable", True) from error
    if sha256_hex(data) != record["sha256"]:
        raise DeliveryProblem("revision_unavailable", True)
    for offset in range(0, len(data), CHUNK_BYTES):
        _proxy(svc, "atlas", "atlas_file_upload", {
            "project_id": project_id, "upload_id": upload_id, "name": record["name"],
            "size": len(data), "offset": offset, "data": base64.b64encode(data[offset:offset + CHUNK_BYTES]).decode("ascii"),
        }, "Store the presentation rendition in its Atlas project")
    register = {key: envelope[key] for key in ("v", "flow_id", "scope", "project")}
    register.update(request_id=upload_id + "-file", origin=record["origin"], payload={
        "upload_id": upload_id, "label": record["name"],
        **{key: record[key] for key in ("mime", "sha256", "size_bytes")},
    })
    result = _proxy(svc, "atlas", "register_work_file", register, "Confirm the exact uploaded rendition")
    if result.get("status") != "done" or not result.get("result"):
        raise DeliveryProblem(result.get("code", "atlas_unavailable"), True)
    return {"file": result["result"], **{key: record[key] for key in ("mime", "sha256", "size_bytes")}}


def _send(svc, row, project_id):
    request = row["request_id"]
    args = jload(row["options"], {})
    app, operation = DESTINATIONS[args["destination"]]
    envelope = jload(row["envelope"], {})
    records = jload(row["artifacts"], [])
    receipt = jload(row["receipt"], {})
    if receipt["status"] == "done":
        return receipt
    if receipt["status"] == "failed" and not receipt.get("retryable"):
        return receipt
    try:
        if records:
            assets = [_upload(svc, project_id, envelope, record, index) for index, record in enumerate(records)]
            if args["destination"] == "archive":
                envelope["payload"]["rendered"] = assets[0]
            elif args["destination"] == "campaign":
                envelope["payload"]["asset"] = assets[0]
            else:
                for shot, asset in zip(envelope["payload"]["shots"], assets):
                    shot["image"] = asset
            svc.db.execute("UPDATE family_outbox SET envelope = ?, artifacts = '[]' WHERE request_id = ?", (jdump(envelope), request))
            folder = _artifact_dir(svc, request)
            for index in range(len(records)):
                (folder / str(index)).unlink(missing_ok=True)
            folder.rmdir()
        else:
            recovered = _proxy(svc, app, "family_delivery_get", {"request_id": request}, "Recover the prior presentation receipt")
            if recovered.get("request_id") == request and recovered.get("status") in ("done", "pending"):
                receipt = recovered
                return _save_receipt(svc, row, receipt)
        receipt = _proxy(svc, app, operation, envelope, "Send the current presentation revision to the chosen destination")
        if receipt.get("request_id") != request or receipt.get("status") not in ("done", "pending", "failed"):
            raise DeliveryProblem("destination_response", True)
    except DeliveryProblem as error:
        receipt = family_delivery.failed(request, error.code, error.retryable)
    return _save_receipt(svc, row, receipt)


def _save_receipt(svc, row, receipt):
    svc.db.execute("UPDATE family_outbox SET receipt = ? WHERE request_id = ?", (jdump(receipt), row["request_id"]))
    if receipt["status"] == "done" and receipt.get("result", {}).get("uri"):
        svc.refs_link(decks.deck_ref(row["deck_id"]), receipt["result"]["uri"], "delivered_as")
    return receipt


def send(svc, deck_id, args):
    options = args.model_dump(exclude_none=True)
    with svc.family_send_lock:
        row = svc.db.one("SELECT * FROM family_outbox WHERE request_id = ?", (args.request_id,)) if args.request_id else None
        if row is None:
            deck = decks.deck_view(svc, deck_id)
            source = family_delivery.deck_ref(svc, deck_id, deck)
            request = args.request_id or family_delivery.fingerprint("outbox", [source, options])
            row = svc.db.one("SELECT * FROM family_outbox WHERE request_id = ?", (request,))
        else:
            request = row["request_id"]
        digest = family_delivery.fingerprint("send", [deck_id, options])
        if row and row["fingerprint"] != digest:
            return family_delivery.failed(request, "request_mismatch")
        try:
            if row:
                envelope = jload(row["envelope"], {})
                project_id = fam_open.parse(envelope["project"]["uri"])["id"]
            else:
                stamp, project_id = _envelope(request, args, source)
                envelope, records, slide_refs = _prepare(svc, deck, args, stamp, request)
                local = family_delivery.failed(request, "not_sent", True)
                stored = {**options, "_slide_refs": slide_refs}
                svc.db.execute("INSERT INTO family_outbox VALUES (?, ?, ?, ?, ?, ?, ?)",
                               (request, deck_id, digest, jdump(stored), jdump(envelope), jdump(records), jdump(local)))
                row = svc.db.one("SELECT * FROM family_outbox WHERE request_id = ?", (request,))
            return _send(svc, row, project_id)
        except (DeliveryProblem, CiceroError) as error:
            return family_delivery.failed(request, error.code, getattr(error, "retryable", False))


def send_slide(svc, deck_id, slide_id, args: SendBody):
    creative = slide_id if args.destination == "campaign" else None
    return send(svc, deck_id, args.model_copy(update={"slide_ids": [slide_id], "slide_id": creative}))


def repeat(svc, deck_id, request_id, slide_ids=None):
    row = svc.db.one("SELECT options, receipt FROM family_outbox WHERE deck_id = ? AND request_id = ?", (deck_id, request_id))
    if not row or jload(row["receipt"], {}).get("status") != "done":
        return family_delivery.failed(request_id, "send_missing")
    options = jload(row["options"], {})
    if options["destination"] == "chart_comparison":
        return family_delivery.failed(request_id, "send_missing")
    for key in ("request_id", "flow_id", "previous", "_slide_refs"):
        options.pop(key, None)
    if options["destination"] == "campaign" and options.get("slide_id"):
        creative = options["slide_id"]
        available = svc.db.one("SELECT 1 FROM slides WHERE id = ? AND deck_id = ?", (creative, deck_id))
        if not available or (slide_ids is not None and creative not in slide_ids):
            options.pop("slide_id")
    return send(svc, deck_id, SendBody.model_validate({**options, "slide_ids": slide_ids}))


def retry(svc, deck_id, request_id):
    with svc.family_send_lock:
        row = svc.db.one("SELECT * FROM family_outbox WHERE deck_id = ? AND request_id = ?", (deck_id, request_id))
        if not row:
            return {"status": "missing", "request_id": request_id}
        receipt = jload(row["receipt"], {})
        if receipt["status"] == "done":
            return receipt
        envelope = jload(row["envelope"], {})
        return _send(svc, row, fam_open.parse(envelope["project"]["uri"])["id"])
