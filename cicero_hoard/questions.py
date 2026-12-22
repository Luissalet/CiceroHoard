"""The hard questions of a talk, kept with the deck."""

from __future__ import annotations

from typing import Any


def _key(deck_id: str) -> str:
    return "questions:" + deck_id


def stored(svc: Any, deck_id: str) -> dict[str, Any]:
    return dict(svc.db.get_setting(_key(deck_id), {}) or {})


def for_talk(svc: Any, deck: dict[str, Any]) -> list[dict[str, Any]]:
    """What the presenter's page shows when somebody asks: the question, the answer and where it is."""
    return [{k: q.get(k) for k in ("question", "answer", "slide_id", "source")} for q in stored(svc, deck["id"]).get("items", [])]
