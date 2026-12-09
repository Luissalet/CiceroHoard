"""Apply a family style revision to a new native presentation variant."""

from pydantic import BaseModel

from . import custom_themes, deck_copy, decks, family_delivery
from .errors import NotFound
from .family_delivery import DeliveryProblem, Envelope, Ref
from .hoard_link import fam_open
from .themes import COLOR_KEYS


class StyleRevision(BaseModel):
    target: Ref
    palette: list[str]
    typefaces: list[str]
    base_revision: str


def _write(svc, envelope, _, written):
    style = envelope.payload
    target = fam_open.parse(style.target.uri)
    if not target or (target["app"], target["kind"]) != ("cicero", "deck"):
        raise DeliveryProblem("revision_unavailable")
    deck_id = target["id"]
    try:
        deck = decks.deck_view(svc, deck_id)
    except NotFound as error:
        raise DeliveryProblem("revision_unavailable", True) from error
    source = family_delivery.deck_ref(svc, deck_id, deck)
    if source["revision"] != style.base_revision or source["revision"] != style.target.revision:
        raise DeliveryProblem("revision_unavailable", True)

    current = custom_themes.resolve(svc, deck["theme"])
    theme = {
        "name": "Revisión de estilo" if deck["language"] == "es" else "Style revision",
        "colors": {**current["colors"], **dict(zip(COLOR_KEYS, style.palette))},
        "fonts": {**current["fonts"], **dict(zip(("heading", "body"), style.typefaces))},
        "radius": current.get("radius", 0),
    }
    theme_id = "style-" + family_delivery.fingerprint("theme", [envelope.origin.model_dump(), theme])[:24]
    if not custom_themes.get_custom(svc, theme_id):
        custom_themes.save_custom(svc, {"id": theme_id, **theme}, source_ref=envelope.origin.address(),
                                  revision=envelope.origin.revision, warnings=[])
    suffix = " (estilo)" if deck["language"] == "es" else " (style)"
    copy = deck_copy.duplicate(svc, deck_id, deck["title"][:200 - len(suffix)] + suffix, theme=theme_id,
                               keep_template=False, announce=False, written=written)
    result = family_delivery.deck_ref(svc, copy["id"], copy)
    return result, [], {
        "deck_id": copy["id"], "target": source, "theme_id": theme_id, "open_url": f"#/deck/{copy['id']}/slides",
        "origin": envelope.origin.model_dump(exclude_none=True), "project": envelope.project.model_dump(exclude_none=True),
        "scope": envelope.scope.model_dump(exclude_none=True),
    }


def apply(svc, envelope: Envelope[StyleRevision]):
    receipt = family_delivery.receive(svc, "apply_style_revision", envelope, lambda svc, envelope: None, _write)
    if receipt["status"] == "done":
        svc.refs_link(receipt["result"]["uri"], envelope.origin.uri, "derived_from")
        svc.refs_link(receipt["result"]["uri"], envelope.payload.target.uri, "variant_of")
    return receipt
