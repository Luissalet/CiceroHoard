"""Things of other apps inside a slide: each becomes the block that suits it, so it is drawn, animated and exported like any other
(a table is a table of the PPTX, a chart one of its charts, a model a picture with its name).

The block keeps where it comes from in ``embed``. The snapshot, what changed in the original and the proposal are the family's
(``hoard_link/fam_inlays.py``, contract in ``docs/commons/embeds.md`` of the Hub); this module only turns a snapshot into a block."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any, Optional

from pydantic import BaseModel, Field

from . import decks
from .errors import CiceroError
from .hoard_link import fam_inlays
from .hoard_link.agentkit import AppError
from .hoard_link.ids import new_ulid as new_id
from .models import MAX_BLOCKS

ROWS, COLUMNS, CELL, POINTS, SERIES = 30, 10, 240, 40, 8
#: things whose card is read in its facts even when it has a picture
TOLD_IN_FACTS = ("deadline", "task", "expense", "contact", "event", "trip")
CHARTS = {"bars": "bar", "line": "line", "area": "area", "pie": "pie"}
#: what a block keeps when what it shows is brought again
KEPT = ("id", "frame", "build", "effect", "duration_ms", "font_size", "action", "fit", "position")


class EmbedArgs(BaseModel):
    deck_id: str
    slide_id: str
    uri: str = Field(..., description="hoard://<app>/<kind>/<id> of the thing of another app.")
    part: str = Field("", description="Which piece: rows=1-12;cols=Mes,Ventas · show=bars|line|area|pie · page=3 · quote=<exact words> · section=<heading> · view=<yaw>,<pitch> · area=x,y,w,h · t=12-40.")
    mode: str = Field("live", pattern="^(live|fixed)$", description="live: a changed original arrives as a proposal. fixed: it stays as it is today.")
    title: str = Field("", max_length=200)
    position: Optional[int] = Field(None, ge=0, le=MAX_BLOCKS, description="Its place among the blocks; the last one by default.")


class PlaceBody(BaseModel):
    embed: dict[str, Any]
    block_id: str = ""
    position: Optional[int] = Field(None, ge=0, le=MAX_BLOCKS)


def _cells(row: list[Any], width: int, lang: str) -> list[str]:
    cells = [fam_inlays.cell(c, lang) for c in row[:width]]
    return [c if len(c) <= CELL else c[:CELL - 1] + "…" for c in cells + [""] * (width - len(cells))]


def _seen_of(title: str, lang: str, *counts: tuple[int, int, str, str]) -> str:
    """What does not fit in a slide is said beside the name: ``Ventas (30 de 200 filas)``."""
    left = [f"{shown} {'of' if lang == 'en' else 'de'} {total} {en if lang == 'en' else es}" for shown, total, es, en in counts if total > shown]
    return f"{title[:150]} ({', '.join(left)})".strip() if left else title[:200]


def _table(columns: list[Any], rows: list[Any], title: str, lang: str, total: int = 0) -> dict[str, Any]:
    wide = max(len(columns), max((len(r) for r in rows), default=1))
    width = min(COLUMNS, wide)
    title = _seen_of(title, lang, (min(len(rows), ROWS), max(total, len(rows)), "filas", "rows"), (width, wide, "columnas", "columns"))
    heads = [fam_inlays.both(c, lang) for c in columns] or [""] * width
    return {"type": "table", "headers": _cells(heads, width, lang), "rows": [_cells(r, width, lang) for r in rows[:ROWS]] or [[""] * width], "title": title}


def _facts(facts: list[list[str]], title: str, lang: str) -> dict[str, Any]:
    """What a card says, with its first line as the head of the table."""
    if len(facts) == 1:
        return {"type": "text", "text": f"{title}\n{facts[0][0]}: {facts[0][1]}".strip()[:2000]}
    return _table(facts[0], facts[1:], title, lang)


def _picture(svc: Any, deck_id: str, path: Any, title: str, vector: Any = None) -> dict[str, Any]:
    data, name = Path(path).read_bytes(), (title or "imagen")[:80]
    asset = None
    if vector:
        try:
            asset = decks.add_svg_asset(svc, deck_id, Path(vector).read_bytes(), name + ".svg", fallback_png=data if data[:4] == b"\x89PNG" else b"")
        except CiceroError:                       # a drawing with something a slide does not take: its picture is still good
            asset = None
    if asset is None:
        if data[:4] != b"\x89PNG" and data[:2] != b"\xff\xd8" and data[8:12] != b"WEBP":
            data = _as_png(data)
        asset = decks.add_asset(svc, deck_id, data, name + ".png")
    return {"type": "image", "asset_id": asset["asset_id"], "caption": title[:300]}


def _as_png(data: bytes) -> bytes:
    import io

    from PIL import Image
    out = io.BytesIO()
    with Image.open(io.BytesIO(data)) as image:
        image.convert("RGBA").save(out, "PNG")
    return out.getvalue()


def _plain(text: str) -> str:
    """Markdown as the words a slide shows: no signs, and the points of a list with their dot."""
    text = re.sub(r"^\s*(?:```.*|(?:[-*_]\s*){3,})$", "", text, flags=re.M)
    text = re.sub(r"^\s*#{1,6}\s+(.*?)\s*#*$", r"\1", text, flags=re.M)
    text = re.sub(r"^\s*[-*+]\s+(?:\[[ xX]\]\s+)?", "• ", text, flags=re.M)
    text = re.sub(r"^\s*>\s?", "", text, flags=re.M)
    text = re.sub(r"!?\[([^\]]*)\]\([^)\s]*(?:\s+\"[^\"]*\")?\)", r"\1", text)
    return re.sub(r"(\*\*|__|~~|`)(.+?)\1", r"\2", re.sub(r"(?<![\w*])\*([^*\n]+)\*(?![\w*])", r"\1", text))


def block_of(svc: Any, deck_id: str, snapshot: dict[str, Any], mark: fam_inlays.Mark) -> dict[str, Any]:
    """The block that shows a snapshot best."""
    lang, title = svc.default_language(), mark.title or str(snapshot.get("title") or "")
    folder = svc.inlays.folder / "files"
    blocks = fam_inlays.place_files(snapshot, lambda name: str(folder / name))
    kinds = [b.get("as") for b in blocks]
    first = blocks[0] if blocks else {}
    kind = first.get("as")
    if kind == "table":
        return _table(first.get("columns") or [], first.get("rows") or [], title, lang, int(first.get("total") or 0))
    if kind == "chart":
        series = [s for s in first.get("series") or [] if any(v is not None for v in s["values"])][:SERIES]
        every = first.get("points") or []
        points = [str(p)[:80] or "-" for p in every[:POINTS]]
        if series and points and (first.get("chart") != "pie" or all((v or 0) >= 0 for v in series[0]["values"])):
            if first["chart"] == "pie":
                series = series[:1]
            return {"type": "chart", "chart": CHARTS.get(first["chart"], "bar"), "title": _seen_of(title, lang, (len(points), len(every), "puntos", "points")), "categories": points,
                    "series": [{"name": str(s["name"])[:80] or title[:80] or "1", "values": s["values"][:len(points)]} for s in series]}
        return _picture(svc, deck_id, first["image"], title, first.get("vector"))
    if kind == "text" and len(blocks) == 1:
        text = str(first.get("text") or "").strip()
        if first.get("quote") and len(text) <= 600:
            return {"type": "quote", "text": text, "attribution": title[:200]}
        if first.get("format") != "markdown":
            return {"type": "text", "text": text if len(text) <= 2000 else text[:1999] + "…"}
        lines = [line.strip() for line in _plain(text).splitlines() if line.strip()]
        if len(lines) > 1 and "section" in fam_inlays.read_part(mark.part) and not lines[0].startswith("• "):
            lines = lines[1:]                     # the heading of the section is already in the name of the thing
        if len(lines) <= 12 and all(line.startswith("• ") for line in lines):
            return {"type": "bullets", "items": [line[2:402] for line in lines]}
        text = "\n".join(lines)
        return {"type": "text", "text": text if len(text) <= 2000 else text[:1999] + "…"}
    if kind in ("audio", "video") and first.get("src"):
        from . import media
        try:
            made = media.import_file(svc, media.ImportArgs(deck_id=deck_id, path=str(first["src"]), filename=(title or kind)[:80] + Path(first["src"]).suffix))
            return {"type": kind, "asset_id": made["asset_id"], "caption": title[:300], "start": float(first.get("from") or 0), **({"end": float(first["to"])} if first.get("to") else {})}
        except Exception:  # noqa: BLE001 - a computer without the media tools: its picture then
            pass
    facts = [[fam_inlays.both(f.get("label"), lang), fam_inlays.both(f.get("value"), lang)] for b in blocks if b.get("as") == "facts" for f in b.get("items") or []]
    if facts and str(snapshot.get("type") or "").split("/")[0] in TOLD_IN_FACTS:      # a deadline is its date, not the paper it came in
        return _facts(facts, title, lang)
    image = next((b for b in blocks if b.get("src") and b.get("as") == "image" or b.get("image") or b.get("poster")), None)
    if image:
        size = image.get("size_mm")
        name = title + (", " + " × ".join(fam_inlays.cell(round(float(v), 1), lang).removesuffix(",0").removesuffix(".0") for v in size) + " mm" if size else "")
        for label, value in facts:                                                      # and a person is their portrait, with what is known of them
            if len(name) + len(label) + len(value) > 160:
                break
            name += f"{'. ' if name == title else ', '}{label}: {value}" if label else f", {value}"
        return _picture(svc, deck_id, image.get("image") or image.get("poster") or image.get("src"), name, image.get("vector"))
    if "facts" in kinds or "colors" in kinds:
        piece = next(p for p in svc.inlays.pieces(mark, lang=lang) if p["as"] == "table")
        return _facts(piece["rows"], title, lang)
    words = "\n".join(str(p["text"]) for p in svc.inlays.pieces(mark, lang=lang) if p["as"] == "text") or title
    return {"type": "text", "text": words[:2000]}


def refit(svc: Any, deck_id: str, block: dict[str, Any], snapshot: dict[str, Any], mark: fam_inlays.Mark) -> dict[str, Any]:
    """The block again with what the thing holds now: its place, size and animation stay, and so do a chart's kind and colours."""
    made = {**block_of(svc, deck_id, snapshot, mark), "embed": mark.data()}
    if made["type"] == block.get("type") == "chart":
        colours = {s["name"]: s.get("color") for s in block.get("series") or [] if s.get("color")}
        made = {**{k: v for k, v in block.items() if k not in ("annotations", "highlight", "states")}, **made, "chart": block["chart"],
                "series": [{**s, **({"color": colours[s["name"]]} if s["name"] in colours else {})} for s in made["series"]]}
    if made["type"] == block.get("type") == "image" and block.get("caption"):
        made["caption"] = block["caption"]
    return {**made, **{k: block[k] for k in KEPT if block.get(k) is not None}}


def _failed(error: fam_inlays.Failed) -> AppError:
    return AppError({"hub_down": "unavailable", "not_found": "not_found"}.get(error.code, "conflict"), str(error), status=error.status, details={"reason": error.code})


def add(svc: Any, args: EmbedArgs) -> dict[str, Any]:
    """Show a thing of another app in a slide."""
    slide = decks.get_slide(svc, args.deck_id, args.slide_id)
    if len(slide["blocks"]) >= MAX_BLOCKS:
        raise CiceroError(f"A slide holds {MAX_BLOCKS} blocks.")
    try:
        made = svc.inlays.make(args.uri, args.part, mode=args.mode, host=decks.deck_ref(args.deck_id), title=args.title)
    except fam_inlays.Failed as error:
        raise _failed(error) from error
    return place(svc, args.deck_id, args.slide_id, made["embed"], position=args.position)


def place(svc: Any, deck_id: str, slide_id: str, embed: dict[str, Any], *, position: Optional[int] = None, block_id: str = "") -> dict[str, Any]:
    """Put an embed already made in a slide: as a new block, or in the place of ``block_id`` (another part, live or fixed)."""
    mark = fam_inlays.mark_of(embed)
    snapshot = svc.inlays.snapshot(mark.seen) if mark else None
    if snapshot is None:
        raise CiceroError("That thing was not brought yet.")
    slide = decks.get_slide(svc, deck_id, slide_id)
    blocks = list(slide["blocks"])
    if block_id:
        at = next((i for i, b in enumerate(blocks) if b.get("id") == block_id), None)
        if at is None:
            raise CiceroError("That block is no longer in the slide.")
        same = (blocks[at].get("embed") or {}).get("seen") == mark.seen
        blocks[at] = {**blocks[at], "embed": mark.data()} if same else refit(svc, deck_id, blocks[at], snapshot, mark)
    else:
        blocks.insert(len(blocks) if position is None else position, {**block_of(svc, deck_id, snapshot, mark), "id": "embed-" + new_id().lower()[-10:], "embed": mark.data()})
    patch: dict[str, Any] = {"blocks": blocks}
    if not block_id and not slide["blocks"] and slide["layout"] in ("bullets", "table", "chart", "image_text", "quote"):
        patch["layout"] = {"table": "table", "chart": "chart", "image": "image_text", "quote": "quote"}.get(blocks[0]["type"], slide["layout"])
    changed = decks.patch_slide(svc, deck_id, slide_id, patch, reason="embed")
    svc.inlays.tell(decks.deck_ref(deck_id))
    return {"ok": True, "slide": changed, "block_id": block_id or blocks[len(blocks) - 1 if position is None else position]["id"], "embed": mark.data()}


def build(svc: Any) -> fam_inlays.Inlays:
    from . import APP_ID

    def again(block: dict[str, Any], snapshot: dict[str, Any], mark: fam_inlays.Mark, host: str) -> dict[str, Any]:
        return refit(svc, host.rsplit("/", 1)[1], block, snapshot, mark)
    return fam_inlays.Inlays(svc.config.data_dir, APP_ID, proposals=svc.proposals, refit=again, title=lambda uri: decks._deck_row(svc, uri.rsplit("/", 1)[1])["title"])
