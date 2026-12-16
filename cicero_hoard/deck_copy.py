"""Copy editable presentations and copy slides between presentations."""

from __future__ import annotations

import shutil

from . import decks, visual_provenance
from .animations import AnimationStore
from .errors import CiceroError
from .util import jdump, jload, sha256_hex


def _copy_sources(svc, deck_id, copy_id, now, needed=None):
    sources = svc.db.query("SELECT * FROM sources WHERE deck_id = ? ORDER BY id", (deck_id,))
    if needed is not None:
        datasets = {row["id"]: row["text"] for row in sources if row["kind"] == "dataset"}
        pending = list(needed)
        while pending:
            text = datasets.get(pending.pop())
            if text is not None:
                parent = (jload(text, {}).get("origin") or {}).get("derived_from")
                if parent is not None and parent not in needed:
                    needed.add(parent)
                    pending.append(parent)
        sources = [row for row in sources if row["id"] in needed]
    ids = {}
    for row in sources:
        result = svc.db.execute(
            "INSERT INTO sources(deck_id,title,kind,chars,text,sha256,truncated,created_ts,origin_uri) VALUES(?,?,?,?,?,?,?,?,?)",
            (copy_id, row["title"], row["kind"], row["chars"], row["text"], row["sha256"], row["truncated"], now, row["origin_uri"]),
        )
        ids[row["id"]] = result.lastrowid
        quote = svc.db.one("SELECT quote FROM family_quotes WHERE source_id = ?", (row["id"],))
        if quote:
            svc.db.execute("INSERT INTO family_quotes VALUES (?, ?)", (result.lastrowid, quote["quote"]))
    for row in sources:
        if row["kind"] != "dataset":
            continue
        data = jload(row["text"], {})
        origin = data.get("origin") or {}
        parent = origin.get("derived_from")
        if parent not in ids:
            continue
        origin["derived_from"] = ids[parent]
        if (origin.get("transformation") or {}).get("source_id") == parent:
            origin["transformation"]["source_id"] = ids[parent]
        text = jdump(data)
        svc.db.execute("UPDATE sources SET text=?, chars=?, sha256=? WHERE id=?",
                       (text, len(text), sha256_hex(text), ids[row["id"]]))
    return ids


def _copy_assets(svc, deck_id, copy_id, now, written, needed=None):
    assets = svc.db.query("SELECT * FROM assets WHERE deck_id = ?", (deck_id,))
    media = {row["asset_id"]: jload(row["definition"], {}) for row in svc.db.query(
        "SELECT m.asset_id, m.definition FROM media_metadata m JOIN assets a ON a.id = m.asset_id WHERE a.deck_id = ?",
        (deck_id,),
    )}
    if needed is not None:
        posters = {media[asset].get("poster_id") for asset in needed if asset in media}
        assets = [row for row in assets if row["id"] in needed or row["id"] in posters]
    ids = {row["id"]: decks.new_id() for row in assets}
    for row in assets:
        old_id = row["id"]
        new_id = ids[old_id]
        ext = row["ext"]
        extensions = (ext, "png", "vectorcraft") if ext == "svg" else (ext,)
        for suffix in extensions:
            source = svc.config.assets_dir / f"{old_id}.{suffix}"
            if suffix != ext and not source.is_file():
                continue
            target = svc.config.assets_dir / f"{new_id}.{suffix}"
            written.append(target)
            shutil.copyfile(source, target)
        svc.db.execute(
            "INSERT INTO assets(id,deck_id,filename,mime,ext,width,height,bytes,sha256,created_ts) VALUES(?,?,?,?,?,?,?,?,?,?)",
            (new_id, copy_id, row["filename"], row["mime"], ext, row["width"], row["height"], row["bytes"], row["sha256"], now),
        )
        if old_id in media:
            definition = media[old_id]
            if definition.get("poster_id") in ids:
                definition["poster_id"] = ids[definition["poster_id"]]
            svc.db.execute("INSERT INTO media_metadata(asset_id,definition) VALUES(?,?)", (new_id, jdump(definition)))
    return ids


def _asset_fields(block):
    yield block, "asset_id"
    if block["type"] == "scene3d":
        yield block, "poster_id"
        for item in block.get("objects", []):
            yield item, "asset_id"


def _copy_polls(svc, deck_id, target_id, now, needed=None):
    ids = {}
    for poll in svc.db.query("SELECT * FROM polls WHERE deck_id = ?", (deck_id,)):
        if needed is not None and poll["id"] not in needed:
            continue
        ids[poll["id"]] = decks.new_id()
        svc.db.execute("INSERT INTO polls(id,deck_id,title,options,open,created_ts) VALUES(?,?,?,?,?,?)",
                       (ids[poll["id"]], target_id, poll["title"], poll["options"], poll["open"], now))
    return ids


def _insert_slides(svc, target_id, slides, first_position, now, source_ids, asset_ids, poll_ids, *,
                   subset=False, as_draft=False):
    copied_ids = {row["id"]: decks.new_id() for row, _ in slides}
    for position, (row, blocks) in enumerate(slides, start=first_position):
        slide_id = copied_ids[row["id"]]
        for block in blocks:
            for owner, field in _asset_fields(block):
                if owner.get(field) in asset_ids:
                    owner[field] = asset_ids[owner[field]]
            if block.get("poll_id") in poll_ids:
                block["poll_id"] = poll_ids[block["poll_id"]]
            action = block.get("action") or {}
            if action.get("slide_id") in copied_ids:
                action["slide_id"] = copied_ids[action["slide_id"]]
            elif subset and action.get("kind") == "slide":
                block.pop("action", None)
        citations = [source_ids[source] for source in jload(row["sources"], []) if source in source_ids]
        status, outline_id = ("draft", None) if as_draft else (row["status"], row["outline_id"])
        svc.db.execute(
            "INSERT INTO slides(id,deck_id,position,layout,title,subtitle,blocks,notes,status,sources,image_prompt,outline_id,created_ts,updated_ts) "
            "VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (slide_id, target_id, position, row["layout"], row["title"], row["subtitle"], jdump(blocks),
             row["notes"], status, jdump(citations), row["image_prompt"], outline_id, now, now),
        )
        figures = visual_provenance.visible(svc, row["id"], jload(row["blocks"], []))
        visual_provenance.restore(svc, slide_id, blocks, figures)
        decks._write_revision(svc, slide_id, "duplicated")
    return copied_ids


def append_selection(svc, deck_id, target_id, slide_ids):
    if not slide_ids:
        raise CiceroError("Select slides to copy.")
    written = []
    try:
        with svc.db.transaction():
            decks._deck_row(svc, deck_id)
            decks._deck_row(svc, target_id)
            now = svc.clock()
            rows = svc.db.query("SELECT * FROM slides WHERE deck_id = ? ORDER BY position", (deck_id,))
            slides = [(row, jload(row["blocks"], [])) for row in decks.ordered_selection(rows, slide_ids)]
            sources = {source for row, _ in slides for source in jload(row["sources"], [])}
            assets = {owner[field] for _, blocks in slides for block in blocks
                      for owner, field in _asset_fields(block) if owner.get(field)}
            polls = {block["poll_id"] for _, blocks in slides for block in blocks if block.get("poll_id")}
            source_ids = _copy_sources(svc, deck_id, target_id, now, sources)
            asset_ids = _copy_assets(svc, deck_id, target_id, now, written, assets)
            poll_ids = _copy_polls(svc, deck_id, target_id, now, polls)
            last_position = svc.db.one("SELECT COALESCE(MAX(position), 0) p FROM slides WHERE deck_id = ?", (target_id,))["p"]
            ids = _insert_slides(svc, target_id, slides, last_position + 1, now, source_ids, asset_ids, poll_ids,
                                 subset=target_id != deck_id, as_draft=True)
            decks._refresh_status(svc, target_id)
    except Exception:
        for path in written:
            path.unlink(missing_ok=True)
        raise
    return {"deck_id": target_id, "slide_ids": list(ids.values())}


def _copy_links(svc, deck_id, copy_id, source_ids, slide_ids):
    """The copy follows the same tables: its own links and recipes, starting from the snapshots it already shows."""
    def moved(ids):
        return [source_ids[source] for source in ids or [] if source in source_ids]

    for link in svc.db.query("SELECT * FROM data_links WHERE deck_id = ?", (deck_id,)):
        link_id = decks.new_id()
        svc.db.execute("INSERT INTO data_links(id,deck_id,definition,source_id,enabled,interval_s,checked_ts,refreshed_ts) VALUES(?,?,?,?,?,?,?,?)",
                       (link_id, copy_id, link["definition"], source_ids.get(link["source_id"]), link["enabled"], link["interval_s"],
                        link["checked_ts"], link["refreshed_ts"]))
        for binding in svc.db.query("SELECT * FROM data_bindings WHERE link_id = ?", (link["id"],)):
            if binding["slide_id"] not in slide_ids:
                continue
            definition = jload(binding["definition"], {})
            for name in ("source_ids", "citation_baseline"):
                if name in definition:
                    definition[name] = moved(definition[name])
            for name in ("last_change", "previous_source_id", "previous_revision"):
                definition.pop(name, None)
            svc.db.execute("INSERT INTO data_bindings(id,link_id,slide_id,block_id,definition,last_block,error) VALUES(?,?,?,?,?,?,'')",
                           (decks.new_id(), link_id, slide_ids[binding["slide_id"]], binding["block_id"], jdump(definition), binding["last_block"]))
    for old, new in slide_ids.items():
        pinned = moved(svc.db.get_setting("manual_citations:" + old, []))
        if pinned:
            svc.db.set_setting("manual_citations:" + new, pinned)


def duplicate(svc, deck_id, title=None, slide_ids=None, *, theme=None, keep_template=True, announce=True, written=None, keep_links=False):
    copy_id, now = decks.new_id(), svc.clock()
    if written is None:
        written = []
    try:
        with svc.db.transaction():
            original = decks._deck_row(svc, deck_id)
            slides = svc.db.query("SELECT * FROM slides WHERE deck_id = ? ORDER BY position", (deck_id,))
            outline = jload(original["outline"], [])
            target_count = original["slide_count"]
            status = original["status"]
            if slide_ids is not None:
                slides = decks.ordered_selection(slides, slide_ids)
                original_outline = {item["id"]: item for item in outline}
                outline = [original_outline[item_id] for item_id in dict.fromkeys(slide["outline_id"] for slide in slides)
                           if item_id in original_outline]
                target_count = max(3, len(slides))
                status = decks.derive_status(bool(outline), [dict(row) for row in slides])
            selection = slide_ids is not None
            if original["language"] == "es":
                suffix = " (selección)" if selection else " (copia)"
            else:
                suffix = " (selection)" if selection else " (copy)"
            title = title or original["title"][:200 - len(suffix)] + suffix
            svc.db.execute(
                "INSERT INTO decks(id,title,brief,audience,tone,language,slide_count,theme,status,outline,model_used,template,created_ts,updated_ts) "
                "VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                (copy_id, title, original["brief"], original["audience"], original["tone"], original["language"],
                 target_count, theme or original["theme"], status, jdump(outline), original["model_used"],
                 original["template"] if keep_template else None, now, now),
            )
            source_ids = _copy_sources(svc, deck_id, copy_id, now)
            asset_ids = _copy_assets(svc, deck_id, copy_id, now, written)
            poll_ids = _copy_polls(svc, deck_id, copy_id, now)
            copied_ids = _insert_slides(svc, copy_id, [(row, jload(row["blocks"], [])) for row in slides], 1,
                                        now, source_ids, asset_ids, poll_ids, subset=selection)
            if keep_links:
                _copy_links(svc, deck_id, copy_id, source_ids, copied_ids)
            animations = AnimationStore(svc.config.data_dir)
            if animations._path(deck_id).is_file():
                motion = animations.get(deck_id)
                motion["slides"] = {
                    copied_ids[old]: layer for old, layer in motion["slides"].items() if old in copied_ids
                }
                written.append(animations._path(copy_id))
                animations.set(copy_id, motion, set(copied_ids.values()), merge=False)
            for setting in ("chrome", "transitions", "titles"):
                value = svc.db.get_setting(f"{setting}:{deck_id}", {}) or {}
                if value:
                    if "slides" in value:
                        value["slides"] = {copied_ids[old]: entry for old, entry in value["slides"].items() if old in copied_ids}
                    svc.db.set_setting(f"{setting}:{copy_id}", value)
    except Exception:
        for path in written:
            path.unlink(missing_ok=True)
        raise
    if announce:
        decks.emit_created(svc, copy_id, title)
    return decks.deck_view(svc, copy_id)
