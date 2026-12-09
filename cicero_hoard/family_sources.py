"""Import citeable material from a family address."""

from urllib.parse import unquote, urlsplit

from . import decks
from .errors import CiceroError, NotFound
from .hoard_link import fam_know


def _memory_excerpt(address, app):
    lookup = fam_know.get(address, timeout_s=5)
    if not lookup.get("ok"):
        raise CiceroError("The central memory could not answer.", code="memory_unavailable")
    cards = lookup.get("result", {}).get("items", [])
    card = next((item for item in cards if item.get("uri") == address), None)
    if card is None:
        raise NotFound("The address is not present in the central memory.")
    hits = fam_know.recall(card["title"], source_app=app, granularity="passage", per_document=8, limit=30, timeout_s=5)
    if not hits.get("ok"):
        raise CiceroError("The central memory could not answer.", code="memory_unavailable")
    excerpts = dict.fromkeys(hit["snippet"] for hit in hits.get("result", {}).get("hits", [])
                             if hit.get("uri") == address and hit.get("snippet"))
    return card["title"], "\n\n".join(excerpts)


def add(svc, deck_id, address):
    deck = decks._deck_row(svc, deck_id)
    address = address.strip()
    uri = urlsplit(address)
    kind, _, key = uri.path.strip("/").partition("/")
    if uri.scheme != "hoard" or not (uri.netloc and kind and key):
        raise CiceroError("Enter a family address (hoard://app/type/id).", code="source_address")

    def existing():
        return svc.db.one("SELECT * FROM sources WHERE deck_id = ? AND origin_uri = ?", (deck_id, address))

    source = existing()
    if source is not None:
        return decks._source_dict(source)

    if uri.netloc == "kafka" and kind == "document":
        result = svc.family_call("kafka", "doc_structure", {
            "doc": unquote(key), "reason": "Add the selected document as a presentation source",
        }, timeout=10)
        if not result.get("ok"):
            raise CiceroError("The document could not be read from its app.", code="source_unavailable")
        document = result.get("result") or {}
        text = document.get("markdown") or (document.get("structure") or {}).get("markdown") or ""
        heading = next((line.lstrip("# ").strip() for line in text.splitlines() if line.startswith("# ")), "")
        title = document.get("title") or heading or ("Documento de la familia" if deck["language"] == "es" else "Family document")
    else:
        title, text = _memory_excerpt(address, uri.netloc)

    if not text.strip():
        raise CiceroError("There is no readable text for this address.", code="source_empty")
    with svc.db.transaction():
        if (source := existing()) is not None:
            return decks._source_dict(source)
        item = decks.add_source_text(svc, deck_id, title[:300], f"{address}\n\n{text}", "markdown")
        svc.db.execute("UPDATE sources SET origin_uri = ? WHERE id = ?", (address, item["id"]))
    svc.refs_link(decks.deck_ref(deck_id), address, "uses_source", to_label=title[:80])
    return {**item, "origin_uri": address}
