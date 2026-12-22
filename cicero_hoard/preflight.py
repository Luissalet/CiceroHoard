"""What can fail on the day, looked at before leaving: the package is opened with the network off and every slide is played.

Each finding has a code, the slide it is on and the numbers that say why; the page words them. ``stop`` would be seen by the
audience, ``look`` depends on the room or on the person.
"""

from __future__ import annotations

import tempfile
import time
from pathlib import Path
from typing import Any, Callable, Optional

from pydantic import BaseModel, Field

from . import decks as store
from . import export_show, presentation, short_version, talk_times
from .check import check_deck
from .errors import CiceroError, PdfUnavailable
from .themes import theme_of

SMALL_TEXT = 18          # px on a 1280 slide: below it the back rows do not read it
SMALL_CHART = 13
LINK_TIMEOUT = 8.0
STOPS = {"image_missing", "link_missing", "overflow", "empty_slide", "chart_empty"}
LOOKS = {"unsourced_numbers", "unsourced_chart", "missing_notes", "rehearsal_objection"}

# Runs inside the slides' window of the package: plays one slide and says what went wrong on it.
_WALK = r"""
async ({index, steps}) => {
  const wait = ms => new Promise(r => setTimeout(r, ms)), found = [];
  deck.slide(index, 0, steps - 1); await wait(140);
  const section = deck.getCurrentSlide();
  for (const img of section.querySelectorAll('img')) {
    if (!img.complete) await Promise.race([new Promise(r => { img.onload = img.onerror = r; }), wait(3000)]);
    if (!img.naturalWidth) found.push({code: 'picture', name: img.alt || ''});
  }
  for (const media of section.querySelectorAll('.slide-media')) {
    const name = media.getAttribute('aria-label') || '', start = Number(media.dataset.start) || 0, end = Number(media.dataset.end) || 0;
    media.muted = true; media.load();
    for (let i = 0; i < 80 && media.readyState < 2 && !media.error; i++) await wait(100);
    if (media.error || media.readyState < 2) { found.push({code: 'media', name, detail: media.error ? media.error.message || String(media.error.code) : 'timeout'}); continue; }
    if (media.tagName === 'VIDEO' && !media.videoWidth) { found.push({code: 'media_picture', name}); continue; }
    if (end && end > media.duration + 0.2 || start >= media.duration) found.push({code: 'media_range', name, detail: `${start}-${end} / ${media.duration.toFixed(1)}`});
    try { await media.play(); const from = media.currentTime; for (let i = 0; i < 40 && media.currentTime <= from; i++) await wait(100);
      if (media.currentTime <= from) found.push({code: 'media', name, detail: 'does not advance'}); media.pause(); }
    catch (error) { found.push({code: 'media', name, detail: String(error.message).slice(0, 160)}); }
  }
  for (const scene of section.querySelectorAll('.scene3d')) {
    for (let i = 0; i < 100 && scene.dataset.ready !== 'true' && !scene.dataset.error; i++) await wait(100);
    if (scene.dataset.ready !== 'true') found.push({code: 'scene', name: scene.getAttribute('aria-label') || '', detail: scene.dataset.error || 'timeout'});
  }
  let small = 0, sample = '';
  for (const el of section.querySelectorAll('.t p,.t li,.visual-table td,.visual-table th')) {
    const text = el.textContent.trim(); if (!text || el.closest('[data-role=footer]')) continue;
    const size = parseFloat(getComputedStyle(el).fontSize); if (size < %d && (!small || size < small)) { small = size; sample = text.slice(0, 60); }
  }
  if (small) found.push({code: 'small_text', name: sample, size: Math.round(small)});
  return found;
}
""" % SMALL_TEXT

# Is the letter the theme asks for on this computer? Two different fallbacks give two widths only when it is not.
_FONT = r"""
families => families.filter(name => { const c = document.createElement('canvas').getContext('2d'), text = 'mmmmmmwwwiillj 0123456789';
  const width = font => { c.font = `72px ${font}`; return c.measureText(text).width; };
  return width(`"${name}",monospace`) === width('monospace') && width(`"${name}",serif`) === width('serif'); })
"""


class PreflightArgs(BaseModel):
    deck_id: str = Field(..., max_length=40)
    run: bool = Field(True, description="false: the last result, without checking again.")
    links: bool = Field(True, description="Also open the web links of the slides to see that they answer.")


def _links(deck: dict[str, Any]) -> list[dict[str, Any]]:
    found = []
    for slide in deck["slides"]:
        for block in slide["blocks"]:
            action = block.get("action") or {}
            if action.get("kind") == "url" and action.get("url"):
                found.append({"slide_id": slide["id"], "url": action["url"]})
    return found


def _answers(url: str) -> str:
    """Empty when the page answers; otherwise what happened."""
    import httpx

    try:
        with httpx.stream("GET", url, follow_redirects=True, timeout=LINK_TIMEOUT, headers={"User-Agent": "Mozilla/5.0"}) as response:
            return "" if response.status_code < 400 or response.status_code in (401, 403, 405, 429) else str(response.status_code)
    except Exception as error:  # noqa: BLE001
        return type(error).__name__


def _play(svc: Any, deck: dict[str, Any], built: dict[str, Any]) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Open the package from a folder with the network off, as another computer would, and go through it."""
    try:
        from playwright.sync_api import sync_playwright
    except ImportError as error:
        raise PdfUnavailable("The playwright package is not installed.") from error
    from .visual_review import _launch

    found: list[dict[str, Any]] = []
    asked: list[str] = []
    with sync_playwright() as p, tempfile.TemporaryDirectory(prefix="cicero-preflight-", ignore_cleanup_errors=True) as tmp:
        folder = Path(tmp)
        page_path = folder / "talk" / "talk.html"
        page_path.parent.mkdir()
        page_path.write_text(built["html"], encoding="utf-8")
        for name, path in built["media"].items():
            target = page_path.parent / name
            target.parent.mkdir(exist_ok=True)
            target.write_bytes(path.read_bytes())
        context = _launch(p, str(folder / "profile"))
        try:
            context.set_offline(True)
            page = context.new_page()
            page.on("request", lambda r: asked.append(r.url) if r.url.startswith(("http:", "https:", "ws:", "wss:")) else None)
            started = time.monotonic()
            page.goto(page_path.as_uri(), wait_until="load", timeout=90_000)
            frame = page.wait_for_selector(".show-frame", timeout=30_000).content_frame()
            frame.wait_for_function("typeof deck!=='undefined'&&deck.isReady()", timeout=60_000)
            opened = round(time.monotonic() - started, 1)
            theme = theme_of(deck)
            families = list(dict.fromkeys(f.split(",")[0].strip(" \"'") for f in (theme["fonts"]["heading"], theme["fonts"]["body"])))
            generic = {"serif", "sans-serif", "system-ui", "monospace", "ui-sans-serif", "ui-serif"}
            for name in frame.evaluate(_FONT, [f for f in families if f and f not in generic]):
                found.append({"code": "font_here", "level": "look", "name": name})
            for index, slide in enumerate(built["slides_state"]):
                for item in frame.evaluate(_WALK, {"index": index, "steps": slide["steps"]}):
                    found.append({**item, "slide_id": slide["id"], "level": "look" if item["code"] in ("small_text", "media_range") else "stop"})
        finally:
            context.close()
    for url in dict.fromkeys(asked):
        found.append({"code": "network", "level": "stop", "name": url[:200]})
    return found, {"open_seconds": opened, "fonts": families}


def check(svc: Any, deck_id: str, *, links: bool = True, play: Optional[Callable[..., Any]] = None) -> dict[str, Any]:
    deck = store.deck_view(svc, deck_id)
    if not deck["slides"]:
        raise CiceroError("The presentation has no slides yet.", code="no_slides")
    found: list[dict[str, Any]] = []
    for issue in check_deck(deck, store.source_texts(svc, deck_id), svc.assets_lookup()):
        if issue["kind"] in STOPS | LOOKS:
            found.append({"code": issue["kind"], "level": "stop" if issue["kind"] in STOPS else "look", "slide_id": issue["slide_id"], "detail": issue["message"]})
    support = {s["id"] for s in deck["slides"][talk_times.main_count(deck):]}
    found = [f for f in found if not (f["code"] == "missing_notes" and f["slide_id"] in support)]
    built = export_show.build(svc, deck_id)
    built["slides_state"] = presentation._slides(svc, deck)
    done = {"slides": len(deck["slides"]), "bytes": len(built["html"].encode("utf-8")) + sum(p.stat().st_size for p in built["media"].values()),
            "media": sum(b["type"] in ("audio", "video") for s in deck["slides"] for b in s["blocks"]),
            "scenes": sum(b["type"] == "scene3d" for s in deck["slides"] for b in s["blocks"])}
    try:
        played, facts = (play or _play)(svc, deck, built)
        done |= facts
        found += played
        done["played"] = True
    except PdfUnavailable as error:
        found.append({"code": "no_browser", "level": "look", "detail": str(error)})
        done["played"] = False
    urls = _links(deck)
    done["links"] = len(urls)
    for link in urls:
        problem = _answers(link["url"]) if links else ""
        if problem:
            found.append({"code": "link", "level": "stop", "slide_id": link["slide_id"], "name": link["url"], "detail": problem})
    if urls:
        found.append({"code": "links_need_network", "level": "look", "slide_id": urls[0]["slide_id"], "count": len(urls)})
    for slide in deck["slides"]:
        if any(b["type"] == "poll" for b in slide["blocks"]):
            found.append({"code": "poll", "level": "look", "slide_id": slide["id"]})
    if deck.get("linked_data"):
        found.append({"code": "live_data", "level": "look"})
    short = short_version.view(svc, deck)
    target = presentation.target_seconds(svc, deck_id)
    done |= {"full_seconds": short["full_seconds"], "short_seconds": short["short_seconds"], "target_seconds": target,
             "rehearsals": len(svc.db.get_setting("rehearsal_runs:" + deck_id, []) or [])}
    if short["full_seconds"] > target:
        found.append({"code": "long", "level": "look", "seconds": short["full_seconds"] - target})
    if not done["rehearsals"]:
        found.append({"code": "not_rehearsed", "level": "look"})
    order = {s["id"]: s["position"] for s in deck["slides"]}
    seen, rows = set(), []
    for item in sorted(found, key=lambda f: (f["level"] != "stop", order.get(f.get("slide_id"), 0))):
        key = (item["code"], item.get("slide_id"), item.get("name"), item.get("detail"))
        if key not in seen:
            seen.add(key)
            rows.append({**item, "position": order.get(item.get("slide_id"))})
    result = {"deck_id": deck_id, "content_version": deck["content_version"], "checked_ts": svc.clock(), "ready": not any(r["level"] == "stop" for r in rows),
              "findings": rows, "checked": done}
    svc.db.set_setting("preflight:" + deck_id, result)
    return result


def run(svc: Any, args: PreflightArgs) -> dict[str, Any]:
    if args.run:
        return {**check(svc, args.deck_id, links=args.links), "current": True}
    deck = store.deck_view(svc, args.deck_id)
    last = svc.db.get_setting("preflight:" + args.deck_id, None)
    return {**last, "current": last["content_version"] == deck["content_version"]} if last else {"deck_id": args.deck_id, "findings": [], "checked": None}
