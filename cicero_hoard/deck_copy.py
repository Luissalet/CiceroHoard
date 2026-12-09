"""Create an independent editable copy of a presentation."""

from __future__ import annotations

import shutil

from . import decks
from .animations import AnimationStore
from .errors import NotFound
from .util import clip, jdump, jload, sha256_hex


def _copy_sources(svc, deck_id, copy_id, now):
    sources = svc.db.query("SELECT * FROM sources WHERE deck_id = ? ORDER BY id", (deck_id,))
    ids = {}
    for row in sources:
        result = svc.db.execute(
            "INSERT INTO sources(deck_id,title,kind,chars,text,sha256,truncated,created_ts,origin_uri) VALUES(?,?,?,?,?,?,?,?,?)",
            (copy_id, row["title"], row["kind"], row["chars"], row["text"], row["sha256"], row["truncated"], now, row["origin_uri"]),
        )
        ids[row["id"]] = result.lastrowid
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


def _copy_assets(svc, deck_id, copy_id, now, written):
    assets = svc.db.query("SELECT * FROM assets WHERE deck_id = ?", (deck_id,))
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
        metadata = svc.db.one("SELECT definition FROM media_metadata WHERE asset_id = ?", (old_id,))
        if metadata:
            definition = jload(metadata["definition"], {})
            if definition.get("poster_id") in ids:
                definition["poster_id"] = ids[definition["poster_id"]]
            svc.db.execute("INSERT INTO media_metadata(asset_id,definition) VALUES(?,?)", (new_id, jdump(definition)))
    return ids


def duplicate(svc, deck_id, title=None, slide_ids=None):
    copy_id, now = decks.new_id(), svc.clock()
    written = []
    try:
        with svc.db.transaction():
            original = decks._deck_row(svc, deck_id)
            slides = svc.db.query("SELECT * FROM slides WHERE deck_id = ? ORDER BY position", (deck_id,))
            outline = jload(original["outline"], [])
            target_count = original["slide_count"]
            status = original["status"]
            if slide_ids is not None:
                rows = {row["id"]: row for row in slides}
                try:
                    slides = [rows[slide_id] for slide_id in dict.fromkeys(slide_ids)]
                except KeyError as error:
                    raise NotFound("A selected slide is no longer in this presentation.") from error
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
                 target_count, original["theme"], status, jdump(outline), original["model_used"],
                 original["template"], now, now),
            )
            source_ids = _copy_sources(svc, deck_id, copy_id, now)
            asset_ids = _copy_assets(svc, deck_id, copy_id, now, written)
            poll_ids = {}
            for poll in svc.db.query("SELECT * FROM polls WHERE deck_id = ?", (deck_id,)):
                poll_ids[poll["id"]] = decks.new_id()
                svc.db.execute("INSERT INTO polls(id,deck_id,title,options,open,created_ts) VALUES(?,?,?,?,?,?)",
                               (poll_ids[poll["id"]], copy_id, poll["title"], poll["options"], poll["open"], now))
            copied_ids = {row["id"]: decks.new_id() for row in slides}
            for position, row in enumerate(slides, start=1):
                slide_id = copied_ids[row["id"]]
                blocks = jload(row["blocks"], [])
                for block in blocks:
                    if block.get("asset_id") in asset_ids:
                        block["asset_id"] = asset_ids[block["asset_id"]]
                    if block.get("poll_id") in poll_ids:
                        block["poll_id"] = poll_ids[block["poll_id"]]
                    action = block.get("action") or {}
                    if action.get("slide_id") in copied_ids:
                        action["slide_id"] = copied_ids[action["slide_id"]]
                    elif selection and action.get("kind") == "slide":
                        block.pop("action", None)
                citations = [source_ids[source] for source in jload(row["sources"], []) if source in source_ids]
                svc.db.execute(
                    "INSERT INTO slides(id,deck_id,position,layout,title,subtitle,blocks,notes,status,sources,image_prompt,outline_id,created_ts,updated_ts) "
                    "VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                    (slide_id, copy_id, position, row["layout"], row["title"], row["subtitle"], jdump(blocks),
                     row["notes"], row["status"], jdump(citations), row["image_prompt"], row["outline_id"], now, now),
                )
                decks._write_revision(svc, slide_id, "duplicated")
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
    svc.emit("cicero.deck.created", {"id": copy_id, "title": clip(title, 80), "ref": decks.deck_ref(copy_id)})
    return decks.deck_view(svc, copy_id)
