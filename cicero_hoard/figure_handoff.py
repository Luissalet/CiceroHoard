"""Replace a saved visual with the exact bytes of its new family revision."""

from pydantic import BaseModel, ValidationError

from . import decks, family_delivery
from .family_delivery import Asset, AtlasFileAddress, DeliveryProblem, Envelope, Ref
from .hoard_link import fam_open
from .models import ChartBlock
from .util import jdump, jload


class FigureRevision(BaseModel):
    target: Ref
    figure: Asset | AtlasFileAddress
    block_id: str | None = None
    block_index: int | None = None


def _prepare(svc, envelope):
    figure = envelope.payload.figure
    asset = figure if isinstance(figure, Asset) else family_delivery.resolve_atlas_asset(svc, figure)
    return asset, family_delivery.download(svc, asset)


def _chart(old, data):
    try:
        updated = ChartBlock.model_validate_json(data)
        value = updated.model_dump(exclude_none=True)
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
    index = request.block_index
    if request.block_id:
        index = next((index for index, block in enumerate(blocks) if block.get("id") == request.block_id), None)
    if index is None or not 0 <= index < len(blocks):
        raise DeliveryProblem("figure_missing")
    old = blocks[index]
    asset, (data, filename) = file
    reference = asset.file.address()
    patch = {"expected_revision": slide["revision"], "blocks": blocks}
    if old["type"] == "chart":
        if asset.mime != "application/json":
            raise DeliveryProblem("chart_format")
        block = _chart(old, data)
        source = decks.add_source_text(svc, deck_id, filename, f"{reference}\n\n{jdump(block['series'])}")
        svc.db.execute("UPDATE sources SET origin_uri = ? WHERE id = ?", (reference, source["id"]))
        quote = {"source": asset.file.model_dump(exclude_none=True), "excerpt": jdump(block["series"])}
        svc.db.execute("INSERT INTO family_quotes VALUES (?, ?)", (source["id"], jdump(quote)))
        patch["sources"] = [*slide["sources"], source["id"]]
    elif old["type"] == "image":
        block = {**old, "asset_id": family_delivery.save_image(svc, deck_id, asset, data, filename, written)}
    else:
        raise DeliveryProblem("figure_missing")
    block_id = old.get("id") or decks.new_id()
    blocks[index] = {**block, "id": block_id}
    updated = decks.patch_slide(svc, deck_id, slide["id"], patch, reason="edited")
    svc.db.execute("INSERT OR REPLACE INTO family_figures VALUES (?, ?, ?)",
                   (slide["id"], block_id, jdump(asset.model_dump(exclude_none=True))))
    return family_delivery.slide_ref(updated), [], {
        "deck_id": deck_id, "block_id": block_id, "figure": asset.model_dump(exclude_none=True),
        "open_url": f"#/deck/{deck_id}/slides?slide={slide['id']}",
    }


def apply(svc, envelope: Envelope[FigureRevision]):
    with svc.data_link_lock:
        receipt = family_delivery.receive(svc, "replace_family_figure", envelope, _prepare, _write)
    if receipt["status"] == "done":
        svc.refs_link(receipt["result"]["uri"], receipt["details"]["figure"]["file"]["uri"], "derived_from")
    return receipt


def figures(svc, deck_id, slide_id):
    slide = decks.get_slide(svc, deck_id, slide_id)
    active = {block.get("id") for block in slide["blocks"]}
    rows = svc.db.query("SELECT block_id, asset FROM family_figures WHERE slide_id = ?", (slide_id,))
    source = svc.db.one("SELECT envelope FROM family_receipts WHERE json_extract(receipt, '$.details.deck_id') = ? "
                        "AND json_extract(receipt, '$.details.project') IS NOT NULL ORDER BY rowid DESC LIMIT 1", (deck_id,))
    context = jload(source["envelope"], {}) if source else {}
    return {"items": [{"block_id": row["block_id"], "asset": jload(row["asset"], {})} for row in rows
                      if row["block_id"] in active], "project": context.get("project"), "scope": context.get("scope")}
