"""Import citeable material from a family address."""

from urllib.parse import quote, unquote, urlsplit

from . import decks
from .errors import CiceroError, NotFound
from .extract import MAX_TEXT_CHARS, normalize_text
from .hoard_link import fam_know, fam_open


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

    return _attach(svc, deck_id, address, title, text)


def search(query):
    if not query.strip():
        return {"items": []}
    answer = fam_know.recall(query.strip(), granularity="passage", per_document=2, match="text", limit=12, timeout_s=5)
    if not answer.get("ok"):
        raise CiceroError("The central memory could not answer.", code="memory_unavailable")
    items = []
    for hit in answer.get("result", {}).get("hits", []):
        parsed = fam_open.parse(hit.get("uri"))
        text = hit.get("snippet")
        if not parsed or not isinstance(text, str) or not text.strip():
            continue
        chunk = fam_open.parse(hit.get("chunk_uri"))
        chunk_locator = chunk["locator"] if chunk and chunk["uri"] == parsed["uri"] else None
        locator = parsed["locator"] or hit.get("locator") or chunk_locator
        address = parsed["uri"]
        if isinstance(locator, str) and locator.strip():
            address += "#" + quote(locator, safe=":-_.")
        items.append({"uri": address, "title": hit.get("title") or "", "text": text})
    return {"items": items}


def add_passage(svc, deck_id, address, title, text):
    deck = decks._deck_row(svc, deck_id)
    if not fam_open.parse(address):
        raise CiceroError("Enter a family address (hoard://app/type/id).", code="source_address")
    fallback = "Fuente de la familia" if deck["language"] == "es" else "Family source"
    return _attach(svc, deck_id, address, title or fallback, text, match_text=True)


def _attach(svc, deck_id, address, title, text, *, match_text=False):
    if not text.strip():
        raise CiceroError("There is no readable text for this address.", code="source_empty")
    content = f"{address}\n\n{text}"
    parameters = (deck_id, address)
    condition = "deck_id = ? AND origin_uri = ?"
    if match_text:
        condition += " AND text = ?"
        parameters += (normalize_text(content)[:MAX_TEXT_CHARS],)
    with svc.db.transaction():
        source = svc.db.one(f"SELECT * FROM sources WHERE {condition}", parameters)
        if source is not None:
            return decks._source_dict(source)
        item = decks.add_source_text(svc, deck_id, title[:300], content, "markdown")
        svc.db.execute("UPDATE sources SET origin_uri = ? WHERE id = ?", (address, item["id"]))
    svc.refs_link(decks.deck_ref(deck_id), address, "uses_source", to_label=title[:80])
    return {**item, "origin_uri": address}
