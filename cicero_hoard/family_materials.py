"""What Cicero shows and gives to the rest of the family: its presentations and its own themes.

``x-family.materials`` in ``faustus-plugin.json`` says what it takes and gives; these are the three functions behind the
shared routes (``hoard_link/fam_materials.py``)."""

from __future__ import annotations

from typing import Any

from . import APP_ID, custom_themes, decks, slide_images
from .errors import NotFound
from .hoard_link import fam_materials as fm
from .util import jload, sha256_hex

EXPORTS = {"deck/pptx": "pptx", "document/pdf": "pdf", "page/html": "html", "text/markdown": "md"}


def _deck_rows(svc: Any, q: fm.Query) -> list[dict[str, Any]]:
    where, args = ["1=1"], []
    if q.id:
        where.append("id = ?")
        args.append(q.id)
    if q.since:
        where.append("updated_ts >= ?")
        args.append(q.since.timestamp())
    rows = svc.db.query(f"SELECT id, title, brief, audience, theme, language, updated_ts, created_ts FROM decks WHERE {' AND '.join(where)} "
                        "ORDER BY updated_ts DESC LIMIT ?", (*args, 500 if q.text else q.limit))
    slides: dict[str, list[Any]] = {r["id"]: [] for r in rows}
    for s in svc.db.query(f"SELECT id, deck_id, revision, status FROM slides WHERE deck_id IN ({','.join('?' * len(slides))}) ORDER BY position", tuple(slides)) if slides else []:
        slides[s["deck_id"]].append(s)
    es, words, out = svc.default_language() == "es", fm._fold(q.text).split(), []
    for r in rows:
        own = slides[r["id"]]
        done = sum(1 for s in own if s["status"] == "approved")
        count = f"{len(own)} {('diapositiva' if len(own) == 1 else 'diapositivas') if es else ('slide' if len(own) == 1 else 'slides')}"
        approved = f", {done} {('aprobada' if done == 1 else 'aprobadas') if es else 'approved'}" if done else ""
        revision = sha256_hex("|".join([r["title"], r["theme"], *(f"{s['id']}.{s['revision']}" for s in own)]))[:16]
        found = bool(words) and all(w in fm._fold(f"{r['title']} {r['brief']} {r['audience']}") for w in words)
        out.append(fm.thing("deck", r["id"], r["title"], updated=r["updated_ts"], created=r["created_ts"], revision=revision,
                            summary=(count + approved) if own else ("Sin diapositivas" if es else "No slides yet"), **({"matched": True} if found else {}), **({} if own else {"formats": []})))     # nothing to export yet
    return out


def _theme_rows(svc: Any, q: fm.Query) -> list[dict[str, Any]]:
    rows = svc.db.query("SELECT * FROM custom_themes WHERE ? IN ('', id) ORDER BY created_ts DESC LIMIT ?", (q.id or "", q.limit))
    return [fm.thing("theme", r["id"], r["name"], updated=r["created_ts"], revision=sha256_hex(r["definition"])[:16],
                     summary=" / ".join(dict.fromkeys(str(f) for f in (jload(r["definition"], {}).get("fonts") or {}).values()))) for r in rows]


def things(svc: Any, q: fm.Query) -> list[dict[str, Any]]:
    return (_deck_rows(svc, q) if q.wants("deck") else []) + (_theme_rows(svc, q) if q.wants("theme") else [])


def preview(svc: Any, ref: fm.Ref) -> Any:
    if ref.kind == "theme":
        theme = custom_themes.get_custom(svc, ref.id)
        fonts = (theme or {}).get("fonts") or {}
        return theme and [fm.colors(theme["colors"]), fm.facts([(("Títulos", "Headings"), fonts.get("heading")), (("Texto", "Body"), fonts.get("body"))])]
    if ref.kind != "deck":
        return None
    try:
        deck = decks.deck_view(svc, ref.id)
    except NotFound:
        return None
    pictures = slide_images.pictures(svc, ref.id)
    blocks = [fm.gallery([fm.image(p, alt=s["title"], width=slide_images.WIDTH, height=slide_images.WIDTH * 9 // 16)
                          for p, s in zip(pictures, deck["slides"])], total=len(deck["slides"]))] if pictures else []
    titles = [f"{i}. {s['title']}" for i, s in enumerate(deck["slides"] or deck["outline"], 1)]
    return blocks + ([fm.text("\n".join(titles) or deck["brief"], format="markdown")] if titles or deck["brief"] else [])


def material(svc: Any, ref: fm.Ref, type_: str) -> Any:
    if ref.kind == "theme":
        theme = custom_themes.get_custom(svc, ref.id)
        return theme and fm.data({k: theme[k] for k in ("name", "colors", "fonts", "radius")})
    row = svc.db.one("SELECT id, updated_ts FROM decks WHERE id = ?", (ref.id,)) if ref.kind == "deck" else None
    if row is None:
        return None
    if type_ == "image/png":
        pictures = slide_images.pictures(svc, ref.id, wait_s=40)
        return fm.file(pictures[0], "image/jpeg") if pictures else None
    fmt = EXPORTS[type_]
    # The file made for the deck as it is now is given again; the person's list of exports does not fill up.
    kept = svc.db.one("SELECT id FROM exports WHERE deck_id = ? AND format = ? AND created_ts >= ? AND filename NOT LIKE '%-handout-%' AND filename NOT LIKE '%-selection%' "
                      "AND filename NOT LIKE '%-booklet%' ORDER BY created_ts DESC LIMIT 1", (ref.id, fmt, row["updated_ts"]))
    if kept:
        try:
            return fm.file(decks.export_file(svc, kept["id"])[0], type_)
        except NotFound:
            pass
    return fm.file(decks.export_file(svc, svc.export(ref.id, fmt)["id"])[0], type_)


def install(app: Any) -> None:
    def run(fn: Any) -> Any:
        return lambda *args: fn(app.state.services, *args)
    fm.install_fastapi(app, APP_ID, things=run(things), preview=run(preview), material=run(material))
