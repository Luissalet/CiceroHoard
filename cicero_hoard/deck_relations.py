"""Direct relationships between a presentation and records in the family."""

from urllib.parse import quote

from . import decks
from .errors import CiceroError
from .hoard_link import fam_know, fam_open, fam_refs

RELATION = "presentation_link"
LOCATOR_PREFIX = "locator:"


def _target(address):
    parsed = fam_open.parse(address)
    if not parsed or not parsed["id"]:
        raise CiceroError("Enter a family item address (hoard://app/type/id).", code="source_address")
    return parsed


def _available(answer):
    if not answer or not answer.get("ok"):
        raise CiceroError("The family could not update or read its relationships.", code="family_links_unavailable")


def _item(root, edge):
    outgoing = edge["from"] == root
    address = edge["to"] if outgoing else edge["from"]
    manual = edge["rel"] == RELATION
    note = edge.get("note") or ""
    if outgoing and manual and note.startswith(LOCATOR_PREFIX):
        locator = note[len(LOCATOR_PREFIX):]
        if locator:
            address += "#" + quote(locator, safe=":-_.")
    return {
        "uri": address,
        "label": edge.get("to_label" if outgoing else "from_label") or "",
        "relation": edge["rel"],
        "removable": outgoing and manual,
    }


def list_links(svc, deck_id):
    decks._deck_row(svc, deck_id)
    root = decks.deck_ref(deck_id)
    answer = fam_refs.around(root, timeout=3)
    _available(answer)
    edges = [edge for edge in answer.get("edges", []) if root in (edge.get("from"), edge.get("to"))]
    return {"items": [_item(root, edge) for edge in edges]}


def candidates(svc, deck_id, query):
    decks._deck_row(svc, deck_id)
    if not query.strip():
        return {"items": []}
    answer = fam_know.recall(query.strip(), granularity="document", match="all", with_title=True, limit=12, timeout_s=5)
    if not answer.get("ok"):
        raise CiceroError("The central memory could not answer.", code="memory_unavailable")
    root = decks.deck_ref(deck_id)
    items = {}
    for hit in answer.get("result", {}).get("hits", []):
        target = fam_open.parse(hit.get("uri"))
        if not target or target["uri"] == root:
            continue
        locator = target["locator"] or hit.get("locator")
        address = target["uri"] + ("#" + quote(locator, safe=":-_.") if locator else "")
        items.setdefault(address, {"uri": address, "label": hit.get("title") or ""})
    return {"items": list(items.values())}


def add(svc, deck_id, address, label=""):
    deck = decks._deck_row(svc, deck_id)
    root = decks.deck_ref(deck_id)
    target = _target(address)
    note = LOCATOR_PREFIX + (target["locator"] or "")
    answer = svc.refs_link(root, target["uri"], RELATION, from_label=deck["title"], to_label=label.strip(), note=note)
    _available(answer)
    return _item(root, answer["edge"])


def remove(svc, deck_id, address):
    decks._deck_row(svc, deck_id)
    target = _target(address)
    answer = fam_refs.unlink(decks.deck_ref(deck_id), target["uri"], RELATION)
    if answer.get("status") != 404:
        _available(answer)
    return {"removed": True}
