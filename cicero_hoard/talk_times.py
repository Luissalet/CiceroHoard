"""How long each slide takes this person: from the last rehearsals when there are any, else from the speaker notes."""

from __future__ import annotations

import math
from statistics import median
from typing import Any

from .rehearsal import _WORD, spoken_notes

WPM = 130
PAUSE_S = 10
NO_NOTES_S = 40
COVER_S = 20
RECENT = 3


def main_count(deck: dict[str, Any]) -> int:
    """Slides of the talk itself; the ones after it are support for the questions."""
    total = len(deck["slides"])
    value = (deck.get("chrome") or {}).get("main_slides")
    return min(value, total) if value else total


def slide_times(svc: Any, deck: dict[str, Any]) -> dict[str, dict[str, Any]]:
    """``{slide_id: {seconds, basis}}``; ``basis`` is ``rehearsed``, ``notes`` or ``guess``."""
    runs = list(svc.db.get_setting("rehearsal_runs:" + deck["id"], []) or [])
    pace = next((r["words_per_minute"] for r in runs if r.get("words_per_minute")), None) or WPM
    out: dict[str, dict[str, Any]] = {}
    for slide in deck["slides"]:
        measured = [s["seconds"] for r in runs for s in r["slides"] if s["slide_id"] == slide["id"] and s["seconds"] >= 3][:RECENT]
        words = len(_WORD.findall(spoken_notes(slide.get("notes") or "")))
        if measured:
            out[slide["id"]] = {"seconds": round(median(measured)), "basis": "rehearsed"}
        elif words:
            out[slide["id"]] = {"seconds": math.ceil(words * 60 / pace) + PAUSE_S, "basis": "notes"}
        else:
            out[slide["id"]] = {"seconds": COVER_S if slide.get("layout") in ("title", "section") else NO_NOTES_S, "basis": "guess"}
    return out
