"""Turn a structured editorial handoff into a native editable presentation."""

from pydantic import BaseModel

from . import decks, family_delivery, visual_provenance
from .errors import NotFound
from .family_delivery import Asset, DeliveryProblem, Envelope, Quote
from .hoard_link import fam_open
from .models import DeckCreate, MAX_BLOCKS, MAX_SLIDES, MAX_TEXT_CHARS
from .util import jdump, jload


class Section(BaseModel):
    key: str
    heading: str
    body: str
    citations: list[Quote]
    figures: list[Asset]


class SectionBatch(BaseModel):
    sections: list[Section]


class Sections(SectionBatch):
    deck_title: str


class SectionDestination(BaseModel):
    uri: str
    revision: str | None = None


class SectionAppend(SectionBatch):
    target: SectionDestination
    after_slide_id: str | None = None


class ReceivedSectionChoice(BaseModel):
    deck_id: str
    section_index: int


def _prepare(svc, envelope):
    if not envelope.payload.sections:
        raise DeliveryProblem("sections_empty")
    files = {}
    for section in envelope.payload.sections:
        for asset in section.figures:
            key = asset.file.uri, asset.file.revision, asset.sha256
            if key not in files:
                files[key] = family_delivery.download(svc, asset)
    return files


def _write_sections(svc, deck_id, sections, files, written, after_id=None):
    saved = []
    outputs = []
    sources = {}
    for section in sections:
        citations = []
        for record in section.citations:
            metadata = jdump(record.model_dump(exclude_none=True))
            if metadata not in sources:
                sources[metadata] = family_delivery.save_quote(svc, deck_id, record, record.source.uri)
            citations.append(sources[metadata])
        blocks = [{"type": "text", "text": section.body[start:start + MAX_TEXT_CHARS]}
                  for start in range(0, len(section.body), MAX_TEXT_CHARS)]
        figures = {}
        chart_sources = {}
        for asset in section.figures:
            data, filename = files[asset.file.uri, asset.file.revision, asset.sha256]
            block_id = decks.new_id()
            if asset.mime == "application/json":
                block = family_delivery.chart_from_bytes(data)
                chart_sources[block_id] = family_delivery.save_chart_source(svc, deck_id, asset, filename, block)
            else:
                asset_id = family_delivery.save_image(svc, deck_id, asset, data, filename, written)
                block = {"type": "image", "asset_id": asset_id}
            blocks.append({**block, "id": block_id})
            figures[block_id] = asset.model_dump(exclude_none=True)
        slide_ids = []
        for offset in range(0, max(1, len(blocks)), MAX_BLOCKS):
            group = blocks[offset:offset + MAX_BLOCKS]
            suffix = f" ({offset // MAX_BLOCKS + 1})" if offset else ""
            slide_sources = [*citations, *(chart_sources[block["id"]] for block in group if block.get("id") in chart_sources)]
            slide = decks.add_slide(svc, deck_id, after_id=after_id, title=section.heading[:200 - len(suffix)] + suffix,
                                    blocks=group, sources=slide_sources)
            after_id = slide["id"]
            slide_ids.append(after_id)
            outputs.append(family_delivery.slide_ref(slide))
            figure_blocks = [block for block in slide["blocks"] if block.get("id") in figures]
            for block in figure_blocks:
                visual_provenance.remember(svc, slide["id"], block, figures[block["id"]])
            if figure_blocks:
                decks._write_revision(svc, slide["id"], "edited")
        saved.append({"key": section.key, "slide_ids": slide_ids, "source_ids": list(dict.fromkeys([*citations, *chart_sources.values()]))})
    return saved, outputs


def _receipt(svc, deck_id, envelope, saved, outputs, open_url):
    return family_delivery.deck_ref(svc, deck_id), outputs, {
        "deck_id": deck_id, "sections": saved, "open_url": open_url,
        "project": envelope.project.model_dump(exclude_none=True), "scope": envelope.scope.model_dump(exclude_none=True),
        "origin": envelope.origin.model_dump(exclude_none=True),
    }


def _write_new(svc, envelope, files, written):
    payload = envelope.payload
    draft = DeckCreate(title=payload.deck_title[:200], slide_count=max(3, min(len(payload.sections), MAX_SLIDES)))
    deck_id = decks.create_deck(svc, draft, announce=False)["id"]
    saved, outputs = _write_sections(svc, deck_id, payload.sections, files, written)
    return _receipt(svc, deck_id, envelope, saved, outputs, f"#/deck/{deck_id}/slides")


def _write_append(svc, envelope, files, written):
    payload = envelope.payload
    target = fam_open.parse(payload.target.uri)
    if not target or (target["app"], target["kind"]) != ("cicero", "deck"):
        raise DeliveryProblem("revision_unavailable")
    deck_id = target["id"]
    try:
        deck = decks.deck_view(svc, deck_id)
        if payload.after_slide_id:
            decks.get_slide(svc, deck_id, payload.after_slide_id)
    except NotFound as error:
        raise DeliveryProblem("revision_unavailable") from error
    if payload.target.revision is not None and family_delivery.deck_ref(svc, deck_id, deck)["revision"] != payload.target.revision:
        raise DeliveryProblem("revision_unavailable")
    saved, outputs = _write_sections(svc, deck_id, payload.sections, files, written, after_id=payload.after_slide_id)
    first_id = saved[0]["slide_ids"][0]
    return _receipt(svc, deck_id, envelope, saved, outputs, f"#/deck/{deck_id}/slides?slide={first_id}")


def _receive(svc, operation, envelope, write):
    receipt = family_delivery.receive(svc, operation, envelope, _prepare, write)
    if receipt["status"] == "done":
        svc.refs_link(receipt["result"]["uri"], envelope.origin.uri, "derived_from")
    return receipt


def create(svc, envelope: Envelope[Sections]):
    return _receive(svc, "deck_from_sections", envelope, _write_new)


def append(svc, envelope: Envelope[SectionAppend]):
    return _receive(svc, "append_family_sections", envelope, _write_append)


def reuse_received_section(svc, request_id, args: ReceivedSectionChoice):
    stored = svc.db.one("SELECT envelope, receipt FROM family_receipts WHERE request_id = ?", (request_id,))
    if stored is None:
        raise NotFound("The delivery receipt is no longer available.")
    packet = jload(stored["envelope"], {})
    receipt = jload(stored["receipt"], {})
    sections = packet.get("payload", {}).get("sections", [])
    if receipt.get("status") != "done" or not 0 <= args.section_index < len(sections):
        raise NotFound("The received section is no longer available.")
    reuse_id = family_delivery.fingerprint("reuse-section", [request_id, args.deck_id, args.section_index])
    payload = {"target": {"uri": decks.deck_ref(args.deck_id)}, "sections": [sections[args.section_index]]}
    request = Envelope[SectionAppend].model_validate({**packet, "request_id": reuse_id, "payload": payload})
    return append(svc, request)
