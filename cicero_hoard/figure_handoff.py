"""Add or replace a slide visual from an exact family file revision."""

from pydantic import BaseModel, ValidationError

from . import decks, family_delivery, visual_provenance
from .family_delivery import Asset, AtlasFileAddress, DeliveryProblem, Envelope, Ref
from .hoard_link import fam_open
from .models import ChartBlock, MAX_BLOCKS


class FigureInput(BaseModel):
    target: Ref
    figure: Asset | AtlasFileAddress


class FigureAddition(Envelope[FigureInput]):
    project: Ref | None = None


class FigureRevision(FigureInput):
    block_id: str | None = None
    block_index: int | None = None


class FigureReplacement(Envelope[FigureRevision]):
    project: Ref | None = None


def _prepare(svc, envelope):
    figure = envelope.payload.figure
    asset = figure if isinstance(figure, Asset) else family_delivery.resolve_atlas_asset(svc, figure)
    return asset, family_delivery.download(svc, asset)


def _chart(old, data):
    try:
        value = family_delivery.chart_from_bytes(data)
        for previous, incoming in zip(old["series"], value["series"]):
            if previous.get("color"):
                incoming["color"] = previous["color"]
        result = {**old, **{key: value[key] for key in ("categories", "series")}}
        if "unit" in value:
            result["unit"] = value["unit"]
        ChartBlock.model_validate(result)
        return result
    except ValidationError as error:
        raise DeliveryProblem("chart_format") from error


def _replacement_index(blocks, request):
    index = request.block_index
    if request.block_id:
        index = next((index for index, block in enumerate(blocks) if block.get("id") == request.block_id), None)
    if index is None or not 0 <= index < len(blocks) or blocks[index]["type"] not in ("chart", "image"):
        raise DeliveryProblem("figure_missing")
    return index


def _write(svc, envelope, file, written):
    request = envelope.payload
    target = fam_open.parse(request.target.uri)
    if not target or (target["app"], target["kind"]) != ("cicero", "slide"):
        raise DeliveryProblem("revision_unavailable")
    row = svc.db.one("SELECT deck_id FROM slides WHERE id = ?", (target["id"],))
    if not row:
        raise DeliveryProblem("revision_unavailable", True)
    deck_id = row["deck_id"]
    slide = decks.get_slide(svc, deck_id, target["id"])
    if str(slide["revision"]) != request.target.revision:
        raise DeliveryProblem("revision_unavailable", True)
    blocks = slide["blocks"]
    index = _replacement_index(blocks, request) if isinstance(request, FigureRevision) else len(blocks)
    if index == len(blocks) and len(blocks) >= MAX_BLOCKS:
        raise DeliveryProblem("slide_blocks_full")
    old = blocks[index] if index < len(blocks) else None
    asset, (data, filename) = file
    kind = old["type"] if old else ("chart" if asset.mime == "application/json" else "image")
    patch = {"expected_revision": slide["revision"], "blocks": blocks}
    if kind == "chart":
        if asset.mime != "application/json":
            raise DeliveryProblem("chart_format")
        block = _chart(old, data) if old else family_delivery.chart_from_bytes(data)
        source_id = family_delivery.save_chart_source(svc, deck_id, asset, filename, block)
        patch["sources"] = [*slide["sources"], source_id]
    else:
        block = {**(old or {"type": "image"}),
                 "asset_id": family_delivery.save_image(svc, deck_id, asset, data, filename, written)}
    block["id"] = block.get("id") if old and block.get("id") else decks.new_id()
    blocks[index:index + 1] = [block]
    visual_provenance.remember(svc, slide["id"], block, asset.model_dump(exclude_none=True))
    updated = decks.patch_slide(svc, deck_id, slide["id"], patch, reason="edited")
    return family_delivery.slide_ref(updated), [], {
        "deck_id": deck_id, "block_id": block["id"], "figure": asset.model_dump(exclude_none=True),
        "open_url": f"#/deck/{deck_id}/slides?slide={slide['id']}",
        **(envelope.model_dump(include={"project", "scope"}, exclude_none=True) if isinstance(envelope, FigureAddition) else {}),
    }


def _apply(svc, envelope, operation):
    with svc.data_link_lock:
        receipt = family_delivery.receive(svc, operation, envelope, _prepare, _write)
    if receipt["status"] == "done":
        svc.refs_link(receipt["result"]["uri"], receipt["details"]["figure"]["file"]["uri"], "derived_from")
    return receipt


def apply(svc, envelope: FigureReplacement):
    return _apply(svc, envelope, "replace_family_figure")


def insert(svc, envelope: FigureAddition):
    return _apply(svc, envelope, "insert_family_figure")


def figures(svc, deck_id, slide_id):
    slide = decks.get_slide(svc, deck_id, slide_id)
    return {"items": visual_provenance.visible(svc, slide_id, slide["blocks"]),
            **family_delivery.project_context(svc, deck_id)}
