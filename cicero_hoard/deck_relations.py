"""Direct relationships between a presentation and records in the family."""

from urllib.parse import quote

from . import decks
from .errors import CiceroError
from .hoard_link import fam_open, fam_refs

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
