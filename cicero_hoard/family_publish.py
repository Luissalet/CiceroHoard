"""Publish the shareable card of a presentation to the central memory."""

from . import decks
from .errors import CiceroError
from .hoard_link import fam_know
from .util import clip, jdump, sha256_hex


def publish(svc, deck_id):
    deck = decks.deck_view(svc, deck_id)
    address = deck["ref"]
    item = {
        "uri": address,
        "kind": "deck",
        "title": deck["title"],
        "text": clip(deck["brief"], 600),
        "by_app": "cicero",
        "scope": {"sphere": "personal", "project": "cicero:" + deck_id},
        "meta": {"language": deck["language"], "updated_at": deck["updated_at"], "slide_count": len(deck["slides"])},
    }
    source_uris = list(dict.fromkeys(source["origin_uri"] for source in deck["sources"] if source.get("origin_uri")))
    if source_uris:
        item["meta"]["source_uris"] = source_uris
    key = "cicero-deck-" + sha256_hex(jdump(item))
    answer = fam_know.remember(item, idempotency_key=key, timeout_s=8)
    if answer.get("queued"):
        return {"uri": address, "status": "queued"}
    if not answer.get("ok"):
        raise CiceroError("The central memory could not save the presentation.", code="memory_unavailable")
    return {"uri": address, "status": "published"}
