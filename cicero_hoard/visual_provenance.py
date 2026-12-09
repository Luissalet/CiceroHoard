"""Keep a family file associated with the visual content it produced."""

from .util import jdump, jload, sha256_hex


def _content(block):
    if block["type"] == "image":
        return block["asset_id"]
    series = [[item.get(key) for key in ("name", "values", "x_values", "lower", "upper", "sizes")]
              for item in block["series"]]
    return sha256_hex(jdump([block["categories"], series, block.get("unit"), block.get("states")]))


def by_id(blocks):
    return {block["id"]: block for block in blocks if block.get("id") and block["type"] in ("image", "chart")}


def remember(svc, slide_id, block, asset):
    entry = {**asset, "_visual_content": _content(block)}
    svc.db.execute("INSERT OR REPLACE INTO family_figures VALUES (?, ?, ?)", (slide_id, block["id"], jdump(entry)))


def visible(svc, slide_id, blocks):
    visual = by_id(blocks)
    items = []
    for row in svc.db.query("SELECT block_id, asset FROM family_figures WHERE slide_id = ?", (slide_id,)):
        block_id = row["block_id"]
        if block_id not in visual:
            continue
        asset = jload(row["asset"], {})
        content = asset.pop("_visual_content", None)
        if content is None or content == _content(visual[block_id]):
            items.append({"block_id": block_id, "asset": asset})
    return items


def _saved_blocks(svc, slide_id, revision):
    row = svc.db.one("SELECT snapshot FROM revisions WHERE slide_id = ? AND revision = ?", (slide_id, revision))
    return by_id(jload(row["snapshot"], {}).get("blocks", [])) if row else {}


def _legacy_events(svc, deck_id, slide_id, revision):
    address = f"hoard://cicero/slide/{slide_id}"
    events = {}
    rows = svc.db.query(
        """SELECT receipt, envelope FROM family_receipts
           WHERE json_extract(receipt, '$.result.uri') = ?
              OR (json_extract(receipt, '$.details.deck_id') = ? AND json_type(receipt, '$.details.sections') = 'array')
           ORDER BY rowid""",
        (address, deck_id),
    )
    for row in rows:
        receipt = jload(row["receipt"], {})
        details = receipt["details"]
        if "figure" in details:
            number = int(receipt["result"]["revision"])
            if number <= revision:
                block = _saved_blocks(svc, slide_id, number).get(details["block_id"])
                if block:
                    events[block["id"]] = (_content(block), details["figure"])
            else:
                events.setdefault(details["block_id"], (None, None))
            continue
        payload = jload(row["envelope"], {})["payload"]
        for section, receipt_section in zip(payload["sections"], details["sections"]):
            if slide_id not in receipt_section["slide_ids"]:
                continue
            positions = [(sid, block) for sid in receipt_section["slide_ids"]
                         for block in _saved_blocks(svc, sid, 1).values()]
            for (sid, block), asset in zip(positions, section["figures"]):
                if sid == slide_id:
                    events[block["id"]] = (_content(block), asset)
    return events


def for_snapshot(svc, deck_id, snapshot, current):
    if "family_figures" in snapshot:
        return snapshot["family_figures"]
    slide_id = snapshot["id"]
    events = _legacy_events(svc, deck_id, slide_id, snapshot["revision"])
    current_blocks = by_id(current["blocks"])
    for item in visible(svc, slide_id, current["blocks"]):
        block_id = item["block_id"]
        events.setdefault(block_id, (_content(current_blocks[block_id]), item["asset"]))
    return [{"block_id": block_id, "asset": events[block_id][1]} for block_id, block in by_id(snapshot["blocks"]).items()
            if block_id in events and _content(block) == events[block_id][0]]


def restore(svc, slide_id, blocks, items):
    svc.db.execute("DELETE FROM family_figures WHERE slide_id = ?", (slide_id,))
    visual = by_id(blocks)
    for item in items:
        block = visual.get(item["block_id"])
        if block:
            remember(svc, slide_id, block, item["asset"])
