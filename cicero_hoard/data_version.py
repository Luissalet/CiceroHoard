"""Presentation versions that follow their tables: one stays as it was shown, the next one takes today's figures."""

from __future__ import annotations

import re
from typing import Literal, Optional

from pydantic import BaseModel, Field

from . import data_links, data_origin, deck_copy, decks
from .check import number_variants, significant_numbers
from .errors import CiceroError
from .layouts import fmt_num
from .util import iso_stamp, jload

KEY = "data_version:"
_VERSION = {"es": ("versión", re.compile(r"\s*\((?:versión|version) (\d+)\)$", re.I)),
            "en": ("version", re.compile(r"\s*\((?:versión|version) (\d+)\)$", re.I))}


class StatusArgs(BaseModel):
    deck_id: str = Field(..., max_length=40)


class RenewArgs(StatusArgs):
    title: Optional[str] = Field(None, max_length=200, description="Title of the new version; by default the same title with its version number.")


class TextPlace(BaseModel):
    slide_id: str = Field(..., max_length=40)
    field: Literal["title", "subtitle", "notes", "text", "quote", "bullet"]
    block_index: Optional[int] = Field(None, ge=0)
    item_index: Optional[int] = Field(None, ge=0)
    printed: str = Field(..., max_length=40, description="The old figure as the text prints it.")


class TextsArgs(StatusArgs):
    places: Optional[list[TextPlace]] = Field(None, max_length=200, description="Places taken from deck_data_status.stale_texts; omit for every one with a single replacement.")


def _next_title(deck):
    word, pattern = _VERSION.get(deck["language"], _VERSION["es"])
    match = pattern.search(deck["title"])
    stem = deck["title"][:match.start()] if match else deck["title"]
    suffix = f" ({word} {int(match.group(1)) + 1 if match else 2})"
    return stem[:200 - len(suffix)] + suffix


def _number(value):
    """A cell as a number, whether the visual keeps it as one (a chart) or as printed text (a table, a key figure)."""
    if isinstance(value, bool) or value is None:
        return None
    if isinstance(value, (int, float)):
        return round(float(value), 6)
    found = significant_numbers(str(value), include_single=True)
    return min(found[0][1], key=lambda number: (not float(number).is_integer(), -number)) if len(found) == 1 else None


def _texts(slide):
    for field in ("title", "subtitle", "notes"):
        if slide.get(field):
            yield {"field": field}, slide[field]
    for index, block in enumerate(slide["blocks"]):
        if block["type"] == "text":
            yield {"field": "text", "block_index": index}, block["text"]
        elif block["type"] == "quote":
            yield {"field": "quote", "block_index": index}, block["text"]
        elif block["type"] == "bullets":
            for item, text in enumerate(block["items"]):
                yield {"field": "bullet", "block_index": index, "item_index": item}, text


def _shown(slides):
    """Every figure the linked or typed visuals show now: a number that is still on a slide is not out of date."""
    values = set()
    for slide in slides:
        for block in slide["blocks"]:
            if block["type"] == "chart":
                values.update(round(float(v), 6) for series in block["series"] for v in series.get("values") or [] if v is not None)
            elif block["type"] in ("table", "metrics"):
                cells = ([cell for row in block["rows"] for cell in row] if block["type"] == "table"
                         else [item["value"] for item in block["items"]])
                values.update(number for cell in cells if (number := _number(cell)) is not None)
    return values


def stale_texts(slides, cells, language):
    """Sentences that still quote a figure the table has changed, with the figure that replaces it."""
    moved = {}
    for cell in cells:
        before, after = _number(cell["before"]), _number(cell["after"])
        if before is not None and after is not None and len(re.sub(r"\D", "", f"{before:g}")) >= 2:
            moved.setdefault(before, {})[after] = cell
    if not moved:
        return []
    still = _shown(slides)
    found = []
    for slide in slides:
        for place, text in _texts(slide):
            for printed, variants in significant_numbers(text):
                old = next((value for value in variants if value in moved and value not in still), None)
                if old is None:
                    continue
                options = moved[old]
                cell = next(iter(options.values()))
                found.append({"slide_id": slide["id"], "position": slide["position"], **place, "printed": printed.rstrip("%"),
                              "text": text[:240], "row": cell["row"], "column": cell["column"],
                              "replacement": fmt_num(next(iter(options)), language) if len(options) == 1 else None})
    return found


def _tables(svc, deck_id, slides):
    """Each linked table with the place its rows open at and, per visual, what moved and what the person keeps."""
    positions = {slide["id"]: slide for slide in slides}
    tables = []
    for link in data_links.inspect(svc, data_links.RefArgs(deck_id=deck_id))["items"]:
        visuals, moved = [], []
        for binding in link["bindings"]:
            slide = positions.get(binding["slide_id"])
            if slide is None:
                continue
            definition = binding["definition"]
            moved += (definition.get("last_change") or {}).get("cells", [])
            block = next((block for block in slide["blocks"] if block.get("id") == binding["block_id"]), None)
            visuals.append({
                "binding_id": binding["id"], "slide_id": slide["id"], "position": slide["position"], "slide_title": slide["title"],
                "block_index": slide["blocks"].index(block) if block else None, "kind": block["type"] if block else None,
                "change": definition.get("last_change"), "kept": definition.get("kept", []), "error": binding["error"],
            })
        tables.append({
            "link_id": link["id"], "title": link["definition"].get("title") or link["source_title"] or "", "enabled": link["enabled"],
            "checked_at": iso_stamp(link["checked_ts"]) if link["checked_ts"] else None, "error": link["error"],
            "origin": data_origin.describe(svc, deck_id, link["source_id"], {"cells": moved}) if link["source_id"] else None,
            "visuals": sorted(visuals, key=lambda visual: visual["position"]),
        })
    return tables


def _deck_name(svc, deck_id):
    row = svc.db.one("SELECT title FROM decks WHERE id = ?", (deck_id,))
    return {"deck_id": deck_id, "title": row["title"], "uri": decks.deck_ref(deck_id)} if row else None


def _versions(svc, deck_id):
    own = svc.db.get_setting(KEY + deck_id, {}) or {}
    following = [row["key"].removeprefix(KEY) for row in svc.db.query(
        "SELECT key FROM settings WHERE key LIKE ? AND json_extract(value, '$.previous') = ? ORDER BY rowid", (KEY + "%", deck_id))]
    return {"previous": _deck_name(svc, own["previous"]) if own.get("previous") else None,
            "next": [name for other in following if (name := _deck_name(svc, other))]}


def status(svc, args: StatusArgs):
    """The tables behind a presentation, what their last refresh moved, what stays by hand and which texts are out of date."""
    deck = decks.deck_view(svc, args.deck_id)
    tables = _tables(svc, args.deck_id, deck["slides"])
    cells = [cell for table in tables for visual in table["visuals"] for cell in (visual["change"] or {}).get("cells", [])]
    return {"deck_id": args.deck_id, "title": deck["title"], "tables": tables, "frozen": bool(tables) and not any(table["enabled"] for table in tables),
            "stale_texts": stale_texts(deck["slides"], cells, deck["language"]), "versions": _versions(svc, args.deck_id)}


def _replace(text, printed, replacement):
    return re.sub(rf"(?<![\d.,]){re.escape(printed)}(?!\d|[.,]\d)", lambda _: replacement, text)


def update_texts(svc, args: TextsArgs):
    """Put the current figure where a title, a paragraph or a note still says the old one. Only the number changes."""
    with svc.db.transaction():
        stale = [entry for entry in status(svc, args)["stale_texts"] if entry["replacement"]]
        if args.places is not None:
            wanted = [place.model_dump(exclude_none=True) for place in args.places]
            stale = [entry for entry in stale if {name: entry[name] for name in TextPlace.model_fields if name in entry} in wanted]
        for slide_id in dict.fromkeys(entry["slide_id"] for entry in stale):
            slide = decks.get_slide(svc, args.deck_id, slide_id)
            patch = {}
            for entry in (entry for entry in stale if entry["slide_id"] == slide_id):
                change = entry["printed"], entry["replacement"]
                if "block_index" not in entry:
                    patch[entry["field"]] = _replace(patch.get(entry["field"], slide[entry["field"]]), *change)
                    continue
                block = slide["blocks"][entry["block_index"]]
                if entry["field"] == "bullet":
                    block["items"][entry["item_index"]] = _replace(block["items"][entry["item_index"]], *change)
                else:
                    block["text"] = _replace(block["text"], *change)
                patch["blocks"] = slide["blocks"]
            decks.patch_slide(svc, args.deck_id, slide_id, patch, reason="figure updated from its table")
    return {"updated": len(stale), **status(svc, args)}


def renew(svc, args: RenewArgs):
    """A new version with today's figures. The presentation it comes from stops following its tables, so it keeps what it showed."""
    links = data_links.inspect(svc, data_links.RefArgs(deck_id=args.deck_id))["items"]
    if not links:
        raise CiceroError("This presentation has no linked tables to renew.", code="no_linked_data")
    with svc.data_link_lock:
        original = decks._deck_row(svc, args.deck_id)
        copy = deck_copy.duplicate(svc, args.deck_id, args.title or _next_title(original), keep_links=True, announce=False)
        results = [data_links.refresh(svc, copy["id"], link["id"])
                   for link in data_links.inspect(svc, data_links.RefArgs(deck_id=copy["id"]))["items"]]
        errors = list(dict.fromkeys(result["error"] for result in results if result.get("error")))
        moved = any(jload(row["definition"], {}).get("last_change") for row in svc.db.query(
            "SELECT b.definition FROM data_bindings b JOIN data_links l ON l.id = b.link_id WHERE l.deck_id = ?", (copy["id"],)))
        if not moved:
            decks.delete_deck(svc, copy["id"], True)
            return {"changed": False, "deck_id": args.deck_id, "errors": errors}
        svc.db.execute("UPDATE data_links SET enabled = 1 WHERE deck_id = ?", (copy["id"],))
        svc.db.execute("UPDATE data_links SET enabled = 0, revision = revision + 1 WHERE deck_id = ? AND enabled = 1", (args.deck_id,))
        svc.db.set_setting(KEY + copy["id"], {"previous": args.deck_id, "ts": svc.clock()})
    decks.emit_created(svc, copy["id"], copy["title"])
    svc.refs_link(decks.deck_ref(copy["id"]), decks.deck_ref(args.deck_id), "version_of")
    report = status(svc, StatusArgs(deck_id=copy["id"]))
    changed = {visual["slide_id"] for table in report["tables"] for visual in table["visuals"] if visual["change"]}
    return {"changed": True, "previous_deck_id": args.deck_id, "errors": errors, "slides_changed": len(changed),
            "slides_untouched": len(copy["slides"]) - len(changed), **report}
