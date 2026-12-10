"""Import citeable material from a family address."""

from urllib.parse import quote, unquote, urlsplit

from . import decks
from .errors import CiceroError, NotFound, RevisionConflict
from .extract import MAX_TEXT_CHARS, normalize_text
from .hoard_link import fam_know, fam_open
from .models import MAX_BLOCKS, MAX_TEXT_CHARS as SLIDE_TEXT_LIMIT, DeckCreate, FamilyPassage, SlideFamilyPassage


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


def _record(address):
    uri = urlsplit(address)
    kind, _, key = uri.path.strip("/").partition("/")
    if uri.scheme != "hoard" or not (uri.netloc and kind and key):
        raise CiceroError("Enter a family address (hoard://app/type/id).", code="source_address")
    return uri, kind, key


def _read(svc, uri, kind, key, language):
    if uri.netloc != "kafka" or kind != "document":
        return _memory_excerpt(uri._replace(fragment="").geturl(), uri.netloc)

    result = svc.family_call("kafka", "doc_structure", {
        "doc": unquote(key), "reason": "Read the selected document as a presentation source",
    }, timeout=10)
    if not result.get("ok"):
        raise CiceroError("The document could not be read from its app.", code="source_unavailable")
    document = result.get("result") or {}
    text = document.get("markdown") or (document.get("structure") or {}).get("markdown") or ""
    heading = next((line.lstrip("# ").strip() for line in text.splitlines() if line.startswith("# ")), "")
    fallback = "Documento de la familia" if language == "es" else "Family document"
    return document.get("title") or heading or fallback, text


def add(svc, deck_id, address):
    deck = decks._deck_row(svc, deck_id)
    address = address.strip()
    uri, kind, key = _record(address)
    source = svc.db.one("SELECT * FROM sources WHERE deck_id = ? AND origin_uri = ?", (deck_id, address))
    if source is not None:
        return decks._source_dict(source)
    title, text = _read(svc, uri, kind, key, deck["language"])
    return _attach(svc, deck_id, address, title, text)


def create_from_address(svc, address, language=None):
    address = address.strip()
    uri, kind, key = _record(address)
    language = language or svc.default_language()
    title, text = _read(svc, uri, kind, key, language)
    return create_from_passage(svc, address, title, text, language)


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
    language = decks._deck_row(svc, deck_id)["language"]
    title = _passage_title(address, title, language)
    return _attach(svc, deck_id, address, title, text, match_text=True)


def cite_passage(svc, deck_id, slide_id, passage: SlideFamilyPassage):
    with svc.db.transaction():
        slide = decks.get_slide(svc, deck_id, slide_id)
        if passage.expected_revision is not None and passage.expected_revision != slide["revision"]:
            raise RevisionConflict("The slide changed while adding this citation.")
        language = decks._deck_row(svc, deck_id)["language"]
        title = _passage_title(passage.uri, passage.title, language)
        source = _attach(svc, deck_id, passage.uri, title, passage.text, match_text=True, link=False)
        if source["id"] in slide["sources"]:
            return {"slide": slide, "source": source}
        saved = decks.patch_slide(svc, deck_id, slide_id, {
            "expected_revision": slide["revision"], "sources": [*slide["sources"], source["id"]],
        })
    _link(svc, deck_id, passage.uri, title)
    return {"slide": saved, "source": source}


def create_from_passage(svc, address, title, text, language=None):
    result = create_from_passages(svc, [FamilyPassage(uri=address, title=title, text=text)], language=language)
    return {"deck": result["deck"], "source": result["sources"][0]}


def _passage_pages(title, text, source_id):
    blocks = [{"type": "text", "text": text[start:start + SLIDE_TEXT_LIMIT]}
              for start in range(0, len(text), SLIDE_TEXT_LIMIT)]
    for offset in range(0, len(blocks), MAX_BLOCKS):
        suffix = f" ({offset // MAX_BLOCKS + 1})" if offset else ""
        yield {"title": title[:200 - len(suffix)] + suffix,
               "blocks": blocks[offset:offset + MAX_BLOCKS], "sources": [source_id]}


def create_from_passages(svc, passages, title="", language=None, as_slides=False):
    if not passages:
        raise CiceroError("Choose at least one family passage.", code="source_empty")
    language = language or svc.default_language()
    prepared = [(item.uri.strip(), _passage_title(item.uri, item.title, language), item.text) for item in passages]
    data = DeckCreate(title=(title.strip() or prepared[0][1])[:200], language=language)
    sources = {}
    slides = []
    with svc.db.transaction():
        deck_id = decks.create_deck(svc, data, announce=False)["id"]
        for address, name, text in prepared:
            source = _attach(svc, deck_id, address, name, text, match_text=True, link=False)
            sources[source["id"]] = source
            if as_slides:
                slides.extend(decks.add_slide(svc, deck_id, **page)["id"]
                              for page in _passage_pages(name, text, source["id"]))
    decks.emit_created(svc, deck_id, data.title)
    for source in sources.values():
        _link(svc, deck_id, source["origin_uri"], source["title"])
    return {"deck": decks.deck_view(svc, deck_id), "sources": list(sources.values()),
            **({"slide_ids": slides} if as_slides else {})}


def append_passages(svc, deck_id, passages, batch_key=None):
    if not passages:
        raise CiceroError("Choose at least one family passage.", code="source_empty")
    language = decks._deck_row(svc, deck_id)["language"]
    pages = []
    sources = {}
    with svc.db.transaction():
        for item in passages:
            address = item.uri.strip()
            name = _passage_title(address, item.title, language)
            source = _attach(svc, deck_id, address, name, item.text, match_text=True, link=False)
            sources[source["id"]] = source
            pages.extend(_passage_pages(name, item.text, source["id"]))
        batch = decks.add_slide_batch(svc, deck_id, f"family-passages:{batch_key or decks.new_id()}", pages)
    if not batch["replayed"]:
        for source in sources.values():
            _link(svc, deck_id, source["origin_uri"], source["title"])
    return {"deck_id": deck_id, "slide_ids": batch["receipt"]["slide_ids"], "replayed": batch["replayed"]}


def _passage_title(address, title, language):
    if not fam_open.parse(address):
        raise CiceroError("Enter a family address (hoard://app/type/id).", code="source_address")
    return title.strip() or ("Fuente de la familia" if language == "es" else "Family source")


def _attach(svc, deck_id, address, title, text, *, match_text=False, link=True):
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
    if link:
        _link(svc, deck_id, address, title)
    return {**item, "origin_uri": address}


def _link(svc, deck_id, address, title):
    svc.refs_link(decks.deck_ref(deck_id), address, "uses_source", to_label=title[:80])
