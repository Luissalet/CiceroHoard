"""The talk as a package: one HTML file that opens in any computer's browser, with the presenter's page inside.

Double click and the notes, the clock, the next slide, the drawing tools, the short version and the questions are there;
«Open the audience screen» puts the slides on the other monitor. Nothing is asked of the network. With a lot of video
the file would be too heavy to open, so the media goes beside it in a folder, in a zip.
"""

from __future__ import annotations

import base64
import io
import json
import re
import zipfile
from pathlib import Path
from typing import Any

from . import presentation
from .errors import CiceroError
from .util import clip

INLINE_LIMIT = 120 * 1024 * 1024
_SCRIPTS = re.compile(r"<!-- Bundled runtime licenses.*?-->|<script>.*?</script>", re.S)
_SRC = re.compile(r'\b(src|poster)="/api/assets/([^"/]+)"')
_FONTS = Path(__file__).resolve().parent / "hoard_link" / "ui" / "fonts"


def _loose(html: str, used: dict[str, None]) -> str:
    """Pictures by name instead of address; each one travels once however many slides show it."""
    def swap(match: re.Match[str]) -> str:
        used[match.group(2)] = None
        return f'data-{"asset" if match.group(1) == "src" else "poster"}="{match.group(2)}"'
    return _SRC.sub(swap, html)


def _script_json(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False).replace("</", "<\\/").replace("<!--", "\\u003c!--")


def _font_css() -> str:
    face = _FONTS / "radio-canada.woff2"
    if not face.is_file():
        return ""
    data = base64.b64encode(face.read_bytes()).decode("ascii")
    return f'@font-face{{font-family:"Radio Canada";font-weight:300 700;font-display:swap;src:url("data:font/woff2;base64,{data}") format("woff2")}}'


def build(svc: Any, deck_id: str, *, inline_limit: int = INLINE_LIMIT) -> dict[str, Any]:
    """``{html, media: {name: path}, talk}``: the page and, when it would weigh too much, what goes beside it."""
    from . import decks
    from .talk import talk as talk_of

    deck = decks.deck_view(svc, deck_id)
    if not deck["slides"]:
        raise CiceroError("The presentation has no slides to export.", code="no_slides")
    talk = talk_of(svc, deck_id)
    used: dict[str, None] = {}
    still = _loose(_SCRIPTS.sub("", svc.preview_html(deck_id)), used)  # only to be looked at: its scripts stay out
    stage = _loose(presentation.stage_document(svc.preview_html(deck_id, mode="present"), {"base": "", "content_version": 1}), used)
    slides = presentation._slides(svc, deck)
    assets = [info for info in (svc.assets_lookup()(i) for i in used) if info and info.get("path") and Path(info["path"]).is_file()]
    missing = [i for i in used if i not in {a["id"] for a in assets}]
    beside = sum(Path(a["path"]).stat().st_size for a in assets) > inline_limit
    media: dict[str, Path] = {}
    files: dict[str, str] = {}
    embedded: list[str] = []
    for info in assets:
        path = Path(info["path"])
        if beside and info["mime"].startswith(("video/", "audio/")):
            name = f"media/{info['id']}{path.suffix}"
            media[name], files[info["id"]] = path, name
        else:
            data = base64.b64encode(path.read_bytes()).decode("ascii")
            embedded.append(f'<script type="application/octet-stream" data-asset-id="{info["id"]}" data-mime="{info["mime"]}">{data}</script>')
    size = re.search(r'class="stage" style="[^"]*?width:([\d.]+)px;height:([\d.]+)px', still)
    ratio = f"{size.group(1)}/{size.group(2)}" if size else "16/9"
    state = {"slides": slides, "target_seconds": presentation.target_seconds(svc, deck_id), "main_slide_count": talk["main_slide_count"], "short": talk["short"]}
    data = {"talk": talk, "state": state, "stage": stage, "still": still, "files": files, "ratio": ratio}
    runtime = (presentation.RUNTIME / "show-package.js").read_text(encoding="utf-8").replace("</", "<\\/")
    style = _font_css() + (presentation.RUNTIME / "show.css").read_text(encoding="utf-8")
    from html import escape
    html = (f'<!doctype html><html lang="{deck["language"]}"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
            f'<title>{escape(deck["title"])}</title><style>{style}\nbody{{margin:0;background:#212120}}</style></head><body class="h"><div id="show"></div>'
            f'<script type="application/json" id="show-data">{_script_json(data)}</script>{"".join(embedded)}<script>{runtime}</script></body></html>')
    return {"html": html, "media": media, "missing": missing, "title": deck["title"], "slides": len(slides), "language": deck["language"]}


def package(svc: Any, deck_id: str, *, extras: dict[str, bytes] | None = None, inline_limit: int = INLINE_LIMIT) -> tuple[bytes, str, dict[str, Any]]:
    """The file to hand over: ``.html``, or ``.zip`` when there is media beside it or spare copies (PDF, PPTX) were asked for."""
    built = build(svc, deck_id, inline_limit=inline_limit)
    page = built["html"].encode("utf-8")
    info = {"slides": built["slides"], "missing": built["missing"], "media_files": len(built["media"])}
    if not built["media"] and not extras:
        return page, "html", info
    es = built["language"] == "es"
    name = re.sub(r'[\\/:*?"<>|\x00-\x1f]+', " ", clip(built["title"], 60)).strip(" .") or ("Presentación" if es else "Presentation")
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as bundle:
        bundle.writestr(f"{name}.html", page)
        for target, path in built["media"].items():
            bundle.write(path, target, compress_type=zipfile.ZIP_STORED)
        for ext, data in (extras or {}).items():
            bundle.writestr(f"{name}.{ext}", data)
    return out.getvalue(), "zip", info


def create(svc: Any, deck_id: str, spare: list[str] | None = None) -> dict[str, Any]:
    """Keep the package among the deck's exports. ``spare``: ``pdf`` and ``pptx`` copies in the same zip, in case a room only
    takes one of those."""
    from . import decks

    deck = decks.deck_view(svc, deck_id)
    if not deck["slides"]:
        raise CiceroError("The presentation has no slides to export.", code="no_slides")
    extras, warnings = {}, []
    for fmt in dict.fromkeys(spare or []):
        try:
            made = svc.export(deck_id, fmt)
        except CiceroError as error:
            warnings.append(f"{fmt.upper()}: {error}")
            continue
        path, _ = decks.export_file(svc, made["id"])
        extras[fmt] = path.read_bytes()
        warnings += made.get("warnings", [])
    data, ext, info = package(svc, deck_id, extras=extras)
    export = decks.add_export(svc, deck_id, "show", data, deck["title"], ext=ext)
    if info["missing"]:
        warnings.append(f"{len(info['missing'])} pictures or videos are missing.")
    svc.emit("cicero.deck.exported", {"id": deck_id, "format": "show", "title": clip(deck["title"], 80)})
    return {**export, **info, "content_version": deck["content_version"], **({"warnings": list(dict.fromkeys(warnings))} if warnings else {})}
