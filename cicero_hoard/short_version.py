"""The short version of a talk: fewer slides, never smaller letters, ready before anybody asks for it.

Slides are put in order of how much the talk would lose without them; the short version is what fits in the time,
taking them in that order. The person can hold a slide in or keep it out. During the talk the same order answers
«what fits in the seven minutes I have left».
"""

from __future__ import annotations

import re
from typing import Any, Literal, Optional

from pydantic import BaseModel, Field

from . import decks as store
from . import talk_times, titles, wording
from .check import slide_text_parts
from .errors import CiceroError

EVIDENCE = {"chart", "metrics", "table", "diagram", "timeline", "scene3d"}
KEYWORDS = re.compile(r"\b(clave|esencial|importante|fundamental|lo que (?:importa|cuenta)|recordad|recuerda|decision|propuesta|pedimos|necesitamos|"
                      r"key|essential|important|remember|decision|we ask|we need|proposal)\b")


class ShortArgs(BaseModel):
    deck_id: str = Field(..., max_length=40)
    action: Literal["get", "set", "fit", "reset"] = Field("get", description="get: the short version as it is now; set: change it; fit: what fits in "
                                                                             "seconds from slide_id on, without saving; reset: back to the automatic one.")
    seconds: Optional[int] = Field(None, ge=20, le=14400, description="Time the short version may take (default: half of the talk). With fit, the time left.")
    slide_id: Optional[str] = Field(None, max_length=40, description="With fit: the slide on screen; only what comes after it is chosen.")
    hold: Optional[list[str]] = Field(None, max_length=40, description="Slides that always stay.")
    drop: Optional[list[str]] = Field(None, max_length=40, description="Slides that are always left out.")
    links: Optional[dict[str, str]] = Field(None, description="{slide_id: what to say when you land on it after skipping some}.")


def _key(deck_id: str) -> str:
    return "short:" + deck_id


def stored(svc: Any, deck_id: str) -> dict[str, Any]:
    return dict(svc.db.get_setting(_key(deck_id), {}) or {})


def worth(deck: dict[str, Any]) -> list[dict[str, Any]]:
    """What the talk loses without each slide: ``{slide_id, score, reasons}``. Reasons are codes; the page words them."""
    lang = deck["language"]
    slides = deck["slides"][: talk_times.main_count(deck)]
    text = {s["id"]: wording.stems(" ".join(slide_text_parts(s)), lang) for s in slides}
    brief = wording.stems(f"{deck.get('title', '')} {deck.get('brief', '')}", lang)
    closing = next((s for s in reversed(slides) if s.get("layout") == "closing"), slides[-1] if len(slides) > 2 else None)
    out = []
    for i, slide in enumerate(slides):
        score, reasons = 1.0, []
        mine = text[slide["id"]]
        if i == 0:
            score, reasons = 90.0, ["opening"]
        elif closing is not None and slide["id"] == closing["id"]:
            score, reasons = 80.0, ["closing"]
        elif slide.get("layout") == "section":
            score, reasons = 0.1, ["divider"]
        else:
            if closing is not None:
                share = wording.overlap(text[closing["id"]], mine)
                if share >= 0.12:
                    score += 1 + 4 * share
                    reasons.append("in_closing")
            if any(b.get("type") in EVIDENCE for b in slide.get("blocks", [])):
                score += 1.2
                reasons.append("evidence")
            if not titles.is_label(slide.get("title") or ""):
                score += 0.8
                reasons.append("states")
            if KEYWORDS.search(wording.fold(f"{slide.get('title', '')} {slide.get('notes', '')}")):
                score += 1.0
                reasons.append("said_key")
            score += 1.5 * wording.overlap(brief, mine)
            twin = next((s for s in slides[:i] if s.get("layout") != "section" and len(mine) >= 4
                         and wording.overlap(mine, text[s["id"]]) >= 0.7), None)
            if twin is not None:
                score -= 1.5
                reasons.append("repeats:" + twin["id"])
            if slide.get("layout") in ("image_full", "quote") and "in_closing" not in reasons:
                score -= 0.6
                reasons.append("mood")
        out.append({"slide_id": slide["id"], "score": round(score, 2), "reasons": reasons})
    return out


def order(deck: dict[str, Any], held: list[str]) -> list[str]:
    """Slide ids from the one that matters most to the first one to go. A divider is not there: with parts missing it
    announces nothing, so it does not fill the time that is left over."""
    ranked = sorted(worth(deck), key=lambda w: (w["slide_id"] not in held, -w["score"]))
    return [w["slide_id"] for w in ranked if w["score"] >= 0.5 or w["slide_id"] in held]


def fit(ranked: list[str], times: dict[str, dict[str, Any]], seconds: float, *, held: list[str] = (), dropped: list[str] = ()) -> list[str]:
    """What fits, in order of worth. Held slides go in even when they do not fit: it is for the person to see it."""
    left, chosen = float(seconds), []
    for sid in ranked:
        if sid in dropped:
            continue
        cost = times[sid]["seconds"]
        if sid in held or cost <= left:
            chosen.append(sid)
            left -= cost
    return chosen


def view(svc: Any, deck: dict[str, Any]) -> dict[str, Any]:
    saved = stored(svc, deck["id"])
    times = talk_times.slide_times(svc, deck)
    main = deck["slides"][: talk_times.main_count(deck)]
    ids = [s["id"] for s in main]
    full = sum(times[i]["seconds"] for i in ids)
    held = [i for i in saved.get("hold", []) if i in ids]
    dropped = [i for i in saved.get("drop", []) if i in ids and i not in held]
    from .presentation import target_seconds
    target = target_seconds(svc, deck["id"])
    seconds = saved.get("seconds") or max(30, round(min(full, target) / 2))
    ranked = order(deck, held)
    kept = set(ids) - set(dropped) if full <= seconds else set(fit(ranked, times, seconds, held=held, dropped=dropped))
    reasons = {w["slide_id"]: w["reasons"] for w in worth(deck)}
    rows, skipped = [], []
    for slide in main:
        sid = slide["id"]
        row = {"slide_id": sid, "position": slide["position"], "title": slide["title"], "kept": sid in kept, "seconds": times[sid]["seconds"],
               "basis": times[sid]["basis"], "held": sid in held, "dropped": sid in dropped, "reasons": reasons[sid], "link": saved.get("links", {}).get(sid, "")}
        if sid in kept:
            row["after_skipping"] = skipped
            skipped = []
        else:
            skipped = [*skipped, sid]
        rows.append(row)
    return {"deck_id": deck["id"], "seconds": seconds, "automatic": not saved, "full_seconds": full, "target_seconds": target,
            "short_seconds": sum(times[i]["seconds"] for i in ids if i in kept), "slides": rows, "order": ranked,
            "support": [{"slide_id": s["id"], "position": s["position"], "title": s["title"]} for s in deck["slides"][len(main):]]}


def slide_ids(svc: Any, deck: dict[str, Any]) -> list[str]:
    """The slides of the short version, in the order of the talk."""
    return [r["slide_id"] for r in view(svc, deck)["slides"] if r["kept"]]


def left(svc: Any, deck: dict[str, Any], seconds: int, slide_id: Optional[str]) -> dict[str, Any]:
    """What fits in the time left from the slide on screen on (which is not counted: it is already being told)."""
    now = view(svc, deck)
    ids = [r["slide_id"] for r in now["slides"]]
    after = ids[ids.index(slide_id) + 1:] if slide_id in ids else ids
    times = {r["slide_id"]: {"seconds": r["seconds"]} for r in now["slides"]}
    held, dropped = [r["slide_id"] for r in now["slides"] if r["held"]], [r["slide_id"] for r in now["slides"] if r["dropped"]]
    chosen = set(fit([i for i in now["order"] if i in after], times, seconds, held=held, dropped=dropped))
    kept = [i for i in after if i in chosen]
    return {"seconds": seconds, "slides": kept, "takes": sum(times[i]["seconds"] for i in kept), "full_takes": sum(times[i]["seconds"] for i in after),
            "skips": [i for i in after if i not in chosen]}


def run(svc: Any, args: ShortArgs) -> dict[str, Any]:
    deck = store.deck_view(svc, args.deck_id)
    if not deck["slides"]:
        raise CiceroError("The presentation has no slides yet.", code="no_slides")
    if args.action == "fit":
        if args.seconds is None:
            raise CiceroError("Say how many seconds are left.")
        return left(svc, deck, args.seconds, args.slide_id)
    if args.action == "reset":
        svc.db.set_setting(_key(args.deck_id), {})
    elif args.action == "set":
        ids = {s["id"] for s in deck["slides"]}
        unknown = [i for i in [*(args.hold or []), *(args.drop or []), *(args.links or {})] if i not in ids]
        if unknown:
            raise CiceroError(f"These slides are not in the presentation: {', '.join(unknown[:5])}.", code="not_found")
        saved = stored(svc, args.deck_id)
        if args.seconds is not None:
            saved["seconds"] = args.seconds
        if args.hold is not None:
            saved["hold"] = list(dict.fromkeys(args.hold))
            saved["drop"] = [i for i in saved.get("drop", []) if i not in args.hold]
        if args.drop is not None:
            saved["drop"] = list(dict.fromkeys(args.drop))
            saved["hold"] = [i for i in saved.get("hold", []) if i not in args.drop]
        if args.links is not None:
            links = {**saved.get("links", {}), **{k: v.strip()[:600] for k, v in args.links.items()}}
            saved["links"] = {k: v for k, v in links.items() if v}
        svc.db.set_setting(_key(args.deck_id), saved)
    return view(svc, deck)
