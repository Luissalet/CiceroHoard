"""Search saved slide content without loading presentation previews."""

import unicodedata

from .check import slide_text_parts
from .util import jload

PAGE_SIZE = 25
EXCERPT_SIZE = 180


def _fold(text):
    return "".join(char for char in unicodedata.normalize("NFD", text.casefold()) if not unicodedata.combining(char))


def _excerpt(text, terms):
    folded = _fold(text)
    match_at = min(folded.find(term) for term in terms)
    start = max(0, match_at - EXCERPT_SIZE // 3)
    end = start + EXCERPT_SIZE
    return ("…" if start else "") + text[start:end] + ("…" if end < len(text) else "")


def search(svc, query, offset=0, deck_id=None):
    terms = list(dict.fromkeys(_fold(query).split()))
    items = []
    if not terms:
        return {"items": items, "next_offset": None}

    scope = "WHERE s.deck_id = ? " if deck_id else ""
    rows = svc.db.query(
        "SELECT s.id, s.deck_id, s.position, s.title, s.subtitle, s.blocks, s.notes, d.title AS deck_title "
        "FROM slides s JOIN decks d ON s.deck_id = d.id " + scope +
        "ORDER BY d.pinned DESC, d.updated_ts DESC, d.id DESC, s.position",
        (deck_id,) if deck_id else (),
    )
    remaining_offset = offset = max(0, offset)
    for row in rows:
        title = row["title"] or ""
        notes = " ".join((row["notes"] or "").split())
        body = " ".join(" ".join(str(part).split()) for part in slide_text_parts(
            {"subtitle": row["subtitle"], "blocks": jload(row["blocks"], [])}
        ))
        fields = [("title", title), ("body", body), ("notes", notes)]
        hits = [(kind, value, {term for term in terms if term in folded})
                for kind, value in fields if (folded := _fold(value))]
        if not all(any(term in matched for _, _, matched in hits) for term in terms):
            continue
        if remaining_offset:
            remaining_offset -= 1
            continue
        if len(items) == PAGE_SIZE:
            return {"items": items, "next_offset": offset + PAGE_SIZE}
        kind, text, matched = max(hits, key=lambda hit: len(hit[2]))
        deck_id, slide_id = row["deck_id"], row["id"]
        items.append({
            "deck_id": deck_id, "deck_title": row["deck_title"], "slide_id": slide_id,
            "position": row["position"], "title": title, "field": kind, "excerpt": _excerpt(text, matched),
            "editor_url": f"#/deck/{deck_id}/slides?slide={slide_id}",
            "preview_url": f"/api/decks/{deck_id}/slides/{slide_id}/preview.html",
        })
    return {"items": items, "next_offset": None}
