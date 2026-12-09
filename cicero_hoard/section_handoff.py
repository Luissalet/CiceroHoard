"""Turn a structured editorial handoff into a native editable presentation."""

from pydantic import BaseModel

from . import decks, family_delivery, visual_provenance
from .family_delivery import Asset, DeliveryProblem, Envelope, Quote
from .models import DeckCreate, MAX_BLOCKS, MAX_SLIDES, MAX_TEXT_CHARS
from .util import jdump


class Section(BaseModel):
    key: str
    heading: str
    body: str
    citations: list[Quote]
    figures: list[Asset]


class Sections(BaseModel):
    sections: list[Section]
    deck_title: str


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


def _write(svc, envelope, files, written):
    payload = envelope.payload
    draft = DeckCreate(title=payload.deck_title[:200], slide_count=max(3, min(len(payload.sections), MAX_SLIDES)))
    deck = decks.create_deck(svc, draft, announce=False)
    deck_id = deck["id"]
    saved = []
    sources = {}
    for section in payload.sections:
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
            slide = decks.add_slide(svc, deck_id, title=section.heading[:200 - len(suffix)] + suffix, blocks=group, sources=slide_sources)
            slide_ids.append(slide["id"])
            figure_blocks = [block for block in slide["blocks"] if block.get("id") in figures]
            for block in figure_blocks:
                visual_provenance.remember(svc, slide["id"], block, figures[block["id"]])
            if figure_blocks:
                decks._write_revision(svc, slide["id"], "edited")
        saved.append({"key": section.key, "slide_ids": slide_ids, "source_ids": list(dict.fromkeys([*citations, *chart_sources.values()]))})
    view = decks.deck_view(svc, deck_id)
    outputs = [family_delivery.slide_ref(slide) for slide in view["slides"]]
    return family_delivery.deck_ref(svc, deck_id, view), outputs, {
        "deck_id": deck_id, "sections": saved, "open_url": f"#/deck/{deck_id}/slides",
        "project": envelope.project.model_dump(exclude_none=True), "scope": envelope.scope.model_dump(exclude_none=True),
        "origin": envelope.origin.model_dump(exclude_none=True),
    }


def create(svc, envelope: Envelope[Sections]):
    receipt = family_delivery.receive(svc, "deck_from_sections", envelope, _prepare, _write)
    if receipt["status"] == "done":
        svc.refs_link(receipt["result"]["uri"], envelope.origin.uri, "derived_from")
    return receipt
