"""Changes an agent proposes to a presentation, kept apart until the person keeps or discards each one.

The store, the routes, the tools and the page's marks are the family's (``hoard_link.fam_proposals``). This module says how
Cicero reads a presentation as a document and how it writes one value of it, always through :mod:`decks`, so that a kept
change leaves its revision like any other edit.

Places (``path``)::

    title, brief, audience, tone, language, slide_count, theme
    slides/<id>                         a whole slide (new or taken out)
    slides/<id>/@after                  the slide before it
    slides/<id>/title                   also layout, subtitle, notes, image_prompt, sources
    slides/<id>/blocks/<block>/<field>  text, items (one bullet per line), series, rows...

A block without an id of its own is called by its place (``_0``, ``_1``); its value before is checked when it is kept, so it
never lands on another block.
"""

from __future__ import annotations

import re
from typing import Any

from . import decks as store
from .errors import CiceroError
from .hoard_link import fam_proposals
from .hoard_link.fam_proposals import AFTER, MISSING, place_in
from .hoard_link.ids import new_ulid as new_id
from .models import DeckPatch, MAX_SLIDES, SlidePatch
from .util import jload

DECK_FIELDS = ("title", "brief", "audience", "tone", "language", "slide_count", "theme")
SLIDE_FIELDS = ("layout", "title", "subtitle", "notes", "image_prompt", "sources")
LINES = {"bullets": ("items",), "columns": ("left", "right")}     # lists of phrases, read as one phrase per line
_SLIDE_ID = re.compile(r"[A-Za-z0-9_-]{8,40}")

#: these write only the tables below (and the deck's own settings), so they can be rehearsed
REHEARSED = frozenset({
    "deck_get", "slide_get", "slide_search", "deck_update", "slide_update", "slide_edit_text", "slide_add", "slides_add", "slide_delete",
    "slides_reorder", "slides_move", "slide_revert", "deck_rehearsal_notes"})
COVERED = ("decks", "slides", "revisions", "slide_batches", "settings",
           # what goes with a slide when it is deleted (SQLite reports a cascade as a write to each of these)
           "data_bindings", "visual_variants", "collab_documents", "collab_presence", "family_figures", "chart_review_origins")


# ---------------- a presentation as a document ----------------

def _block_out(block: dict[str, Any], index: int, used: set[str]) -> dict[str, Any]:
    key = str(block.get("id") or "")
    out = {**block, "id": key if key and key not in used else f"_{index}"}
    used.add(out["id"])
    for field in LINES.get(str(block.get("type")), ()):
        items = block.get(field)
        if isinstance(items, list) and all(isinstance(i, str) and "\n" not in i for i in items):
            out[field] = "\n".join(items)
    return out


def _block_in(block: dict[str, Any]) -> dict[str, Any]:
    out = dict(block)
    if re.fullmatch(r"_\d+", str(out.get("id") or "")):
        out.pop("id")
    for field in LINES.get(str(block.get("type")), ()):
        if isinstance(out.get(field), str):
            out[field] = [line.strip() for line in out[field].split("\n") if line.strip()]
    return out


def blocks_out(blocks: list[dict[str, Any]]) -> list[dict[str, Any]]:
    used: set[str] = set()
    return [_block_out(b, i, used) for i, b in enumerate(blocks)]


def slide_out(slide: dict[str, Any]) -> dict[str, Any]:
    return {"id": slide["id"], **{key: slide.get(key) for key in SLIDE_FIELDS}, "blocks": blocks_out(slide.get("blocks") or [])}


def load(svc: Any, deck_id: str) -> dict[str, Any]:
    row = store._deck_row(svc, deck_id)
    slides = [store._slide_dict(r) for r in svc.db.query("SELECT * FROM slides WHERE deck_id = ? ORDER BY position", (deck_id,))]
    return {**{key: row[key] for key in DECK_FIELDS}, "slides": [slide_out(s) for s in slides]}


# ---------------- writing one value ----------------

def apply(svc: Any, ref: fam_proposals.Ref, value: Any) -> Any:
    parts = ref.parts
    if len(parts) == 1 and parts[0] in DECK_FIELDS:
        store.update_deck(svc, ref.id, DeckPatch(**{parts[0]: value if value not in (None, MISSING) else ""}))
        return None
    if len(parts) < 2 or parts[0] != "slides":
        raise CiceroError(f"There is nothing to change at {ref.path}.")
    slide_id = parts[1]
    if len(parts) == 2:
        return _delete(svc, ref.id, slide_id) if value is MISSING else _insert(svc, ref.id, slide_id, value, ref.after)
    if parts[2] == AFTER:
        order = [s["id"] for s in load(svc, ref.id)["slides"] if s["id"] != slide_id]
        order.insert(order.index(value) + 1 if value in order else 0, slide_id)
        store.reorder_slides(svc, ref.id, order)
        return None
    if parts[2] in SLIDE_FIELDS and len(parts) == 3:
        empty: Any = [] if parts[2] == "sources" else ""
        patch = SlidePatch(**{parts[2]: empty if value in (None, MISSING) else value})
    elif parts[2] == "blocks":
        now = {"blocks": blocks_out(store.get_slide(svc, ref.id, slide_id)["blocks"])}
        patch = SlidePatch(blocks=[_block_in(b) for b in place_in(now, parts[2:], value, ref.after)["blocks"]])
    else:
        raise CiceroError(f"There is nothing to change at {ref.path}.")
    store.patch_slide(svc, ref.id, slide_id, patch.model_dump(exclude_none=True), reason="proposal")
    return None


def _delete(svc: Any, deck_id: str, slide_id: str) -> None:
    store.delete_slide(svc, deck_id, slide_id)
    left = {r["id"] for r in svc.db.query("SELECT id FROM slides WHERE deck_id = ?", (deck_id,))}
    for row in svc.db.query("SELECT batch_key, slide_ids FROM slide_batches WHERE deck_id = ?", (deck_id,)):
        made = jload(row["slide_ids"], [])
        if slide_id in made and not left.intersection(made):          # nothing of that batch is left: its key can be used again
            store.delete_batch_receipt(svc, deck_id, row["batch_key"])


def _insert(svc: Any, deck_id: str, slide_id: str, value: dict[str, Any], after: Any) -> str:
    order = [r["id"] for r in svc.db.query("SELECT id FROM slides WHERE deck_id = ? ORDER BY position", (deck_id,))]
    if len(order) >= MAX_SLIDES:
        raise CiceroError(f"A presentation holds {MAX_SLIDES} slides.")
    fields = {key: value.get(key) for key in SLIDE_FIELDS if value.get(key) not in (None, "")}
    patch = SlidePatch(**fields, blocks=[_block_in(b) for b in value.get("blocks") or []]).model_dump(exclude_none=True)
    blocks = store._norm_blocks(patch.get("blocks"))
    store._check_blocks(svc, deck_id, blocks)
    taken = svc.db.one("SELECT 1 FROM slides WHERE id = ?", (slide_id,)) is not None
    ident = slide_id if _SLIDE_ID.fullmatch(slide_id) and not taken else new_id()
    store.reinsert_slide(svc, deck_id, {**patch, "id": ident, "blocks": blocks, "position": order.index(after) + 2 if after in order else 1},
                         reason="proposal")
    return f"slides/{ident}"


# ---------------- names on screen ----------------

_NAMES = {
    "es": {"slide": "Diapositiva", "new": "Diapositiva nueva", "title": "título", "subtitle": "subtítulo", "notes": "notas", "layout": "composición",
           "image_prompt": "imagen que se pide", "sources": "fuentes", AFTER: "orden", "blocks": "bloques", "brief": "encargo", "audience": "público",
           "tone": "tono", "language": "idioma", "slide_count": "número de diapositivas", "theme": "tema", "deck": "Presentación",
           "bullets": "viñetas", "text": "texto", "quote": "cita", "columns": "columnas", "chart": "gráfico", "table": "tabla", "metrics": "cifras",
           "timeline": "cronología", "diagram": "diagrama", "image": "imagen", "video": "vídeo", "audio": "audio", "scene3d": "escena 3D", "poll": "encuesta"},
    "en": {"slide": "Slide", "new": "New slide", "title": "title", "subtitle": "subtitle", "notes": "notes", "layout": "layout",
           "image_prompt": "requested image", "sources": "sources", AFTER: "order", "blocks": "blocks", "brief": "brief", "audience": "audience",
           "tone": "tone", "language": "language", "slide_count": "number of slides", "theme": "theme", "deck": "Presentation",
           "bullets": "bullets", "text": "text", "quote": "quote", "columns": "columns", "chart": "chart", "table": "table", "metrics": "figures",
           "timeline": "timeline", "diagram": "diagram", "image": "image", "video": "video", "audio": "audio", "scene3d": "3D scene", "poll": "poll"},
}


def label(doc: Any, path: str, language: str = "es") -> str:
    """«Diapositiva 3, notas» for a place of the presentation."""
    names, parts = _NAMES.get(language, _NAMES["es"]), fam_proposals.split_path(path)
    if parts[0] != "slides" or len(parts) < 2:
        return f"{names['deck']}, {names.get(parts[0], parts[0])}"
    slides = (doc or {}).get("slides") or []
    at = next((i for i, s in enumerate(slides) if s["id"] == parts[1]), None)
    where = f"{names['slide']} {at + 1}" if at is not None else names["new"]
    if len(parts) == 2:
        return where
    if parts[2] == "blocks" and len(parts) > 3 and at is not None:
        block = next((b for b in slides[at]["blocks"] if b["id"] == parts[3]), None)
        return f"{where}, {names.get(str((block or {}).get('type')), names['blocks'])}"
    return f"{where}, {names.get(parts[2], parts[2])}"


# The tools whose description has no Spanish sentence, for the person who decides on the call.
_SAYS = {"deck_create": "Crear una presentación", "deck_template": "Plantilla PPTX de la presentación", "slide_set_image": "Poner una imagen en una diapositiva",
         "deck_animations": "Animaciones", "deck_transitions": "Transiciones", "deck_chrome": "Numeración y barra de progreso", "deck_navigation": "Enlaces entre objetos",
         "deck_export": "Exportar la presentación", "asset_import": "Importar una imagen", "vector_figure_create": "Crear una figura vectorial",
         "deck_handout_designcraft": "Crear un folleto editable", "craft_call": "Usar una herramienta de diseño", "deck_live_start": "Empezar la presentación en directo",
         "deck_live_control": "Manejar la presentación en directo", "deck_media_control": "Manejar el audio o el vídeo", "dataset_import": "Importar una tabla",
         "dataset_transform": "Transformar una tabla", "dataset_link": "Enlazar una tabla", "dataset_link_control": "Actualizar o soltar una tabla enlazada",
         "dataset_bind": "Unir datos a una gráfica o una tabla", "dataset_connect": "Conectar una fuente de datos", "media_import": "Importar audio o vídeo",
         "scene_model_import": "Importar un modelo 3D", "deck_design": "Diseñar la presentación con el modelo", "deck_visual_lab": "Probar otras composiciones",
         "deck_poll": "Encuesta al público", "deck_benchmark": "Comparar resultados", "slide_collaborate": "Editar una diapositiva entre varios"}


def says(name: str, language: str = "es") -> str:
    """A call kept whole, in words: the Spanish half of «Do this. Hacer esto.»; "" leaves the tool's own first line."""
    from . import agent_tools

    if language != "es":
        return ""
    first = agent_tools.TOOLS_BY_NAME[name].description.strip().splitlines()[0].rstrip(".") if name in agent_tools.TOOLS_BY_NAME else ""
    return _SAYS.get(name) or (first.rpartition(". ")[2] if ". " in first else "")


# ---------------- wiring ----------------

def build(svc: Any) -> fam_proposals.Proposals:
    from . import APP_ID, agent_tools

    proposals = fam_proposals.Proposals(svc.config.data_dir, app=APP_ID, ctx=lambda: svc, sandbox=lambda s: s.db.tx(), emit=svc.emit, clock=svc.clock)
    proposals.kind("deck", load=load, apply=apply, title=lambda s, deck_id: store._deck_row(s, deck_id)["title"],
                   label=lambda doc, path: label(doc, path, svc.default_language()), url=lambda deck_id, path: f"/#/deck/{deck_id}/slides")
    proposals.tools(agent_tools.TOOLS_BY_NAME, call=lambda s, name, args: agent_tools.call_tool(s, name, args, cap=False),
                    rehearse=REHEARSED, covers=COVERED, says=lambda name, args: says(name, svc.default_language()))
    return proposals
