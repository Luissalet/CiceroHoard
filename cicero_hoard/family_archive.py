"""Send presentation text or a rehearsal script to the family document archive."""

from urllib.parse import quote

from . import decks
from .errors import CiceroError
from .export_md import build_markdown


def archive(svc, deck_id, slide_ids=None):
    deck = decks.deck_view(svc, deck_id)
    slides, title = deck["slides"], deck["title"]
    if slide_ids is not None:
        slides = decks.ordered_selection(slides, slide_ids)
        suffix = " — Selección" if deck["language"] == "es" else " — Selection"
        title = title[:160 - len(suffix)] + suffix
    if not slides:
        raise CiceroError("The presentation has no slides to archive.", code="no_slides")
    visible_deck = {**deck, "slides": [{**slide, "notes": ""} for slide in slides]}
    markdown = build_markdown(visible_deck).decode("utf-8")
    return save_document(svc, deck, title, markdown, "Archive the visible text of the selected slides")


def save_document(svc, deck, title, text, reason):
    result = svc.family_call("kafka", "doc_add_text", {
        "title": title[:160],
        "kind": "other",
        "text": f"{deck['ref']}\n\n{text}",
        "reason": reason,
    }, timeout=30)
    if not result.get("ok"):
        raise CiceroError("The document archive could not save the presentation.", code="archive_unavailable")
    document = result.get("result") or {}
    doc = document.get("doc") or document.get("document") or {}
    doc_id = document.get("doc_id") or document.get("id") or (doc.get("id") if isinstance(doc, dict) else doc)
    if not doc_id:
        raise CiceroError("The archive did not return a document address.", code="archive_address")
    address = f"hoard://kafka/document/{quote(str(doc_id), safe='')}"
    svc.refs_link(deck["ref"], address, "archived_as", from_label=deck["title"][:80])
    return {"uri": address, "title": title}
