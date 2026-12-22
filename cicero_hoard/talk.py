"""Everything the presenter's page needs about a deck, in one answer: notes, times, the short version and the questions."""

from __future__ import annotations

from typing import Any

from . import decks as store
from . import short_version, talk_times
from .check import slide_text_parts


def talk(svc: Any, deck_id: str) -> dict[str, Any]:
    from .questions import for_talk

    deck = store.deck_view(svc, deck_id)
    times = talk_times.slide_times(svc, deck)
    short = short_version.view(svc, deck) if deck["slides"] else {"slides": [], "order": []}
    rows = short["slides"]
    return {
        "deck_id": deck_id, "title": deck["title"], "language": deck["language"], "content_version": deck["content_version"],
        "main_slide_count": talk_times.main_count(deck) if deck["slides"] else 0,
        "slides": [{"id": s["id"], "position": s["position"], "title": s["title"], "notes": s["notes"], "text": " ".join(slide_text_parts(s))[:1500],
                    "seconds": times[s["id"]]["seconds"], "basis": times[s["id"]]["basis"]} for s in deck["slides"]],
        "short": [r["slide_id"] for r in rows if r["kept"]], "order": short["order"], "held": [r["slide_id"] for r in rows if r["held"]],
        "dropped": [r["slide_id"] for r in rows if r["dropped"]], "links": {r["slide_id"]: r["link"] for r in rows if r["link"]},
        "questions": for_talk(svc, deck),
    }
