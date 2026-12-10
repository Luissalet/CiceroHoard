"""Apply a family style revision to a new native presentation variant."""

from typing import Literal
from urllib.parse import quote

from pydantic import BaseModel

from . import custom_themes, deck_copy, decks, family_delivery
from .errors import NotFound
from .family_delivery import DeliveryProblem, Envelope, Ref, Scope
from .hoard_link import fam_open
from .themes import COLOR_KEYS, theme_from_roles


class StyleRevision(BaseModel):
    target: Ref
    palette: list[str]
    typefaces: list[str]
    base_revision: str


class DesignSystemChoice(BaseModel):
    tokens_id: str
    mode: Literal["light", "dark"] = "light"


class DesignSystemVariant(BaseModel):
    request_id: str
    origin: Ref
    payload: StyleRevision
    project: Ref | None = None
    scope: Scope | None = None


def _variant_theme(svc, deck, style):
    current = custom_themes.resolve(svc, deck["theme"])
    return {
        "name": "Revisión de estilo" if deck["language"] == "es" else "Style revision",
        "colors": {**current["colors"], **dict(zip(COLOR_KEYS, style.palette))},
        "fonts": {**current["fonts"], **dict(zip(("heading", "body"), style.typefaces))},
        "radius": current.get("radius", 0),
    }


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

    theme = _variant_theme(svc, deck, style)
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
        "origin": envelope.origin.model_dump(exclude_none=True),
        **envelope.model_dump(include={"project", "scope"}, exclude_none=True),
    }


def apply(svc, envelope: Envelope[StyleRevision] | DesignSystemVariant):
    receipt = family_delivery.receive(svc, "apply_style_revision", envelope, lambda svc, envelope: None, _write)
    if receipt["status"] == "done":
        svc.refs_link(receipt["result"]["uri"], envelope.origin.uri, "derived_from")
        svc.refs_link(receipt["result"]["uri"], envelope.payload.target.uri, "variant_of")
    return receipt


def _design_system_style(svc, target, choice):
    system = custom_themes.read_design_system(svc, choice.tokens_id)
    roles = system["roles"]
    source = Ref(uri=custom_themes.tokens_ref(choice.tokens_id),
                 revision=custom_themes.design_system_revision(roles, choice.mode))
    theme, _ = theme_from_roles(roles, theme_id=choice.tokens_id, name=system.get("name") or choice.tokens_id, mode=choice.mode)
    payload = StyleRevision(target=target, base_revision=target["revision"],
                            palette=[theme["colors"][key] for key in COLOR_KEYS],
                            typefaces=[theme["fonts"]["heading"], theme["fonts"]["body"]])
    return source, payload


def preview_design_system(svc, deck_id: str, choice: DesignSystemChoice):
    deck = decks.deck_view(svc, deck_id)
    if not deck["slides"]:
        return {"slide": None}
    slide = deck["slides"][0]
    target = family_delivery.deck_ref(svc, deck_id, deck)
    source, style = _design_system_style(svc, target, choice)
    theme = _variant_theme(svc, deck, style)
    path = f"/api/decks/{quote(deck_id, safe='')}/slides/{quote(slide['id'], safe='')}/preview.html"
    return {"slide": {key: slide[key] for key in ("id", "revision", "title")}, "source": source.model_dump(exclude_none=True),
            "original_url": f"{path}?rev={slide['revision']}", "html": svc.preview_html(deck_id, slide["id"], theme_override=theme)}


def from_design_system(svc, deck_id: str, choice: DesignSystemChoice):
    source, payload = _design_system_style(svc, family_delivery.deck_ref(svc, deck_id), choice)
    context = family_delivery.project_context(svc, deck_id)
    key = family_delivery.fingerprint("design_system_variant", [source.model_dump(), payload.model_dump(), context])
    return apply(svc, DesignSystemVariant(request_id=f"style-{key}", origin=source, payload=payload, **context))
