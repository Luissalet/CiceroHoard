"""Numeric matches, visual references and the origin of a received slide."""

from . import check, data_origin, decks, trends, visual_provenance
from .family_delivery import Ref
from .util import jload

MAX_CELLS = 4


def _dataset(svc, deck_id, row):
    """A table counts by its cells: each figure leads to its row and column, and the address opens the saved version."""
    place = data_origin.describe(svc, deck_id, row["id"])
    found = data_origin.cells(jload(row["text"], {}))
    return ({"source_id": row["id"], "title": row["title"], "origin": None, "address": place.get("address"), "excerpt": "",
             "table": place}, found)


def _source(svc, deck_id, row):
    if row["kind"] == "dataset":
        return _dataset(svc, deck_id, row)
    quote = jload(row["quote"], {})
    origin = quote.get("source")
    text = quote.get("excerpt", row["text"])
    if not quote and row["origin_uri"] and text.startswith(row["origin_uri"] + "\n"):
        text = text.partition("\n")[2]
    return ({
        "source_id": row["id"], "title": row["title"], "origin": origin,
        "address": Ref.model_validate(origin).address() if origin else row["origin_uri"],
        "excerpt": quote.get("excerpt", ""),
    }, check.all_number_values([text]))


def _section_origin(svc, deck_id, slide_id):
    row = svc.db.one(
        """SELECT delivery.request_id, json_extract(delivery.receipt, '$.details.origin') AS origin,
                  json_extract(section.value, '$.key') AS section_key
           FROM family_receipts AS delivery
           JOIN json_each(delivery.receipt, '$.details.sections') AS section
           JOIN json_each(section.value, '$.slide_ids') AS slide
           WHERE json_extract(delivery.receipt, '$.details.deck_id') = ? AND slide.value = ?
           ORDER BY delivery.rowid DESC LIMIT 1""",
        (deck_id, slide_id),
    )
    if not row:
        return None
    origin = Ref.model_validate_json(row["origin"])
    return {"request_id": row["request_id"], "section_key": row["section_key"],
            "origin": origin.model_dump(exclude_none=True), "address": origin.address()}


def _sources(svc, deck_id, cited):
    if not cited:
        return {}
    rows = svc.db.query(
        "SELECT s.id, s.kind, s.title, s.text, s.origin_uri, q.quote FROM sources s "
        "LEFT JOIN family_quotes q ON q.source_id = s.id WHERE s.deck_id = ? ORDER BY s.id", (deck_id,),
    )
    return {row["id"]: _source(svc, deck_id, row) for row in rows if row["id"] in cited}


def _numbers(slide, sources):
    values = {}
    for value, normalized in check.significant_numbers("\n".join(check.slide_text_parts(slide)), include_single=True):
        values.setdefault(value, set()).update(normalized)
    for block in slide["blocks"]:
        if block["type"] == "chart":
            for value in check.chart_values(block):
                values.setdefault(f"{value:g}", set()).add(round(float(value), 6))
    numbers = []
    for value, normalized in values.items():
        matches = [(source["source_id"], normalized & available.keys() if isinstance(available, dict) else normalized & available, available)
                   for source, available in sources]
        cells = {source_id: [cell for number in sorted(found) for cell in available[number]][:MAX_CELLS]
                 for source_id, found, available in matches if found and isinstance(available, dict)}
        numbers.append({"value": value, "source_ids": [source_id for source_id, found, _ in matches if found],
                        **({"cells": cells} if cells else {})})
    return numbers


def _linked(svc, deck_id, slide):
    """{block id: the table behind it, what its last refresh moved and the figures kept by hand}."""
    linked = {}
    for row in svc.db.query("SELECT b.id, b.block_id, b.definition, b.error, l.enabled FROM data_bindings b "
                            "JOIN data_links l ON l.id = b.link_id WHERE b.slide_id = ? AND l.deck_id = ?", (slide["id"], deck_id)):
        definition = jload(row["definition"], {})
        source_ids = definition.get("source_ids") or []
        if source_ids:
            linked[row["block_id"]] = {
                **data_origin.describe(svc, deck_id, source_ids[0], definition.get("last_change")), "binding_id": row["id"], "follows": bool(row["enabled"]),
                "change": definition.get("last_change"), "kept": definition.get("kept", []), "error": row["error"]}
    return linked


def _visuals(svc, deck_id, slide):
    figures = {row["block_id"]: row["asset"] for row in visual_provenance.visible(svc, slide["id"], slide["blocks"])}
    linked = _linked(svc, deck_id, slide)
    return [{"position": index, "kind": block["type"], "label": block.get("caption") or block.get("title") or "",
             "asset": figures.get(block.get("id")), **({"table": linked[block["id"]]} if block.get("id") in linked else {})}
            for index, block in enumerate(slide["blocks"], start=1)
            if block["type"] in ("chart", "image") or block.get("id") in linked]


def evidence(svc, deck_id, slide_id):
    slide = decks.get_slide(svc, deck_id, slide_id)
    language = decks._deck_row(svc, deck_id)["language"]
    sources = list(_sources(svc, deck_id, set(slide["sources"])).values())
    return {"slide_id": slide_id, "revision": slide["revision"], "visuals": _visuals(svc, deck_id, slide),
            "sources": [source for source, _ in sources], "section_origin": _section_origin(svc, deck_id, slide_id),
            "numbers": _numbers(slide, sources), "title_trend": trends.title_trend(svc, deck_id, slide, language)}


def deck_evidence(svc, deck_id):
    language = decks._deck_row(svc, deck_id)["language"]
    slides = [decks._slide_dict(row) for row in svc.db.query(
        "SELECT * FROM slides WHERE deck_id = ? ORDER BY position", (deck_id,),
    )]
    sources = _sources(svc, deck_id, {source_id for slide in slides for source_id in slide["sources"]})
    items = []
    for slide in slides:
        cited = [sources[source_id] for source_id in slide["sources"] if source_id in sources]
        numbers = _numbers(slide, cited)
        visuals = _visuals(svc, deck_id, slide)
        trend = trends.title_trend(svc, deck_id, slide, language)
        items.append({
            "slide_id": slide["id"], "title": slide["title"], "position": slide["position"],
            "title_conflict": trend if trend and trend["conflict"] else None,
            "missing_numbers": [number["value"] for number in numbers if not number["source_ids"]],
            "missing_visuals": [{key: value for key, value in visual.items() if key not in ("asset", "table")}
                                for visual in visuals if visual["asset"] is None and "table" not in visual],
            "number_count": len(numbers), "visual_count": len(visuals),
        })
    return {"items": items}
