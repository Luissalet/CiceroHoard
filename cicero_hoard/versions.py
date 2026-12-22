"""Versions of a presentation that follow it: the same talk in eight minutes, or told to other people.

A version is a presentation like any other. It remembers which slide each of its slides comes from and how that slide was the
last time somebody decided on it. So what changes in the original reaches the version as a proposal (:mod:`proposals`), kept or
discarded change by change, and what was adapted in the version stays: a text changed in both is joined word by word, and
where that cannot be done the change says so. The way back is the same: what was improved in a version is proposed to the original.

What is kept, in ``settings`` under ``version:<deck>``::

    origin, ts, theme
    slides   {slide: {from, base, revision}}      base: the slide of the original, as of the last decision
    seen     [slides of the original already offered or left out on purpose]
    assets, sources                               ids of the original -> ids here
    down, up {proposal, slides, new, theme}       what was offered and is waiting for a decision, in each direction
    refused  {slide: {field: value}}              what the original did not want from here
"""

from __future__ import annotations

from typing import Any, Callable, Literal, Optional

from pydantic import BaseModel, Field

from . import deck_copy, decks as store, short_version, talk_times
from .errors import CiceroError, NotFound
from .hoard_link.fam_proposals import AFTER, MISSING, same, split_path
from .hoard_link.fam_undo import merge_words
from .hoard_link.ids import new_ulid as new_id
from .models import DeckPatch
from .proposals import SLIDE_FIELDS, slide_out

KEY = "version:"
WAITING = ("pending", "stale")
FIELDS = tuple(f for f in SLIDE_FIELDS)
ROOM = 0.95          # a version for eight minutes is chosen to take a little less


class CreateArgs(BaseModel):
    deck_id: str = Field(..., max_length=40)
    minutes: Optional[float] = Field(None, ge=0.5, le=240, description="Time the version has. The slides that matter most and fit are chosen; see deck_versions with minutes.")
    slide_ids: Optional[list[str]] = Field(None, min_length=1, max_length=40, description="The slides of the version, instead of the ones that fit in minutes.")
    title: Optional[str] = Field(None, max_length=200)
    audience: Optional[str] = Field(None, max_length=300, description="Who it is for, when they are other people.")


class ReadArgs(BaseModel):
    deck_id: str = Field(..., max_length=40)
    minutes: Optional[float] = Field(None, ge=0.5, le=240, description="Also say which slides a version of this many minutes would have.")


class UpdateArgs(BaseModel):
    deck_id: str = Field(..., max_length=40, description="The version, not the original.")
    direction: Literal["from_original", "to_original"] = Field("from_original", description="from_original: bring what changed there; to_original: offer there what was improved here.")
    follow: bool = Field(True, description="false: this presentation stops following its original and stays as it is.")


def _key(deck_id: str) -> str:
    return KEY + deck_id


def _read(svc: Any, deck_id: str) -> Optional[dict[str, Any]]:
    value = svc.db.get_setting(_key(deck_id), None)
    return dict(value) if value else None


def _write(svc: Any, deck_id: str, rec: Optional[dict[str, Any]]) -> None:
    if rec is None:
        svc.db.execute("DELETE FROM settings WHERE key = ?", (_key(deck_id),))
    else:
        svc.db.set_setting(_key(deck_id), rec)


def _slides(svc: Any, deck_id: str) -> list[dict[str, Any]]:
    return [store._slide_dict(r) for r in svc.db.query("SELECT * FROM slides WHERE deck_id = ? ORDER BY position", (deck_id,))]


# ---------------- choosing ----------------

def plan(svc: Any, deck: dict[str, Any], minutes: Optional[float] = None, slide_ids: Optional[list[str]] = None) -> dict[str, Any]:
    """Which slides a version would have, with what each one takes. The order of worth is the short version's."""
    times = talk_times.slide_times(svc, deck)
    main = deck["slides"][: talk_times.main_count(deck)]
    ids = [s["id"] for s in main]
    saved = short_version.stored(svc, deck["id"])
    held = [i for i in saved.get("hold", []) if i in ids]
    dropped = [i for i in saved.get("drop", []) if i in ids and i not in held]
    if slide_ids is not None:
        kept = set(slide_ids)
    elif minutes is None or sum(times[i]["seconds"] for i in ids) <= minutes * 60:
        kept = set(ids)
    else:
        kept = set(short_version.fit(short_version.order(deck, held), times, minutes * 60 * ROOM, held=held, dropped=dropped))
    worth = {w["slide_id"]: w["reasons"] for w in short_version.worth(deck)}
    rows = [{"slide_id": s["id"], "position": s["position"], "title": s["title"], "seconds": times[s["id"]]["seconds"], "basis": times[s["id"]]["basis"],
             "kept": s["id"] in kept, "support": s["id"] not in ids, "reasons": worth.get(s["id"], [])} for s in deck["slides"]]
    return {"minutes": minutes, "slides": rows, "seconds": sum(r["seconds"] for r in rows if r["kept"]), "full_seconds": sum(times[i]["seconds"] for i in ids)}


def _name(deck: dict[str, Any], minutes: Optional[float]) -> str:
    word = "versión" if deck["language"] == "es" else "version"
    suffix = f" ({f'{minutes:g}'.replace('.', ',' if deck['language'] == 'es' else '.')} min)" if minutes else f" ({word})"
    return deck["title"][: 200 - len(suffix)] + suffix


def _pairs(left: Any, right: Any) -> list[tuple[Any, Any]]:
    """The ids of the pictures, sounds and films of two copies of the same blocks, side by side."""
    return [(a.get(f), b.get(g)) for x, y in zip(left, right) for (a, f), (b, g) in zip(deck_copy._asset_fields(x), deck_copy._asset_fields(y)) if a.get(f) and b.get(g)]


def create(svc: Any, args: CreateArgs) -> dict[str, Any]:
    deck = store.deck_view(svc, args.deck_id)
    if not deck["slides"]:
        raise CiceroError("The presentation has no slides yet.", code="no_slides")
    chosen = [r["slide_id"] for r in plan(svc, deck, args.minutes, args.slide_ids)["slides"] if r["kept"]]
    if args.slide_ids is not None and len(chosen) != len(set(args.slide_ids)):
        raise NotFound("A chosen slide is no longer in this presentation.")
    if not chosen:
        raise CiceroError("No slide fits in that time. Give it more minutes, or choose the slides with slide_ids.", code="no_room")
    copy = deck_copy.duplicate(svc, deck["id"], (args.title or "").strip() or _name(deck, args.minutes), chosen)
    if args.audience and args.audience.strip():
        store.update_deck(svc, copy["id"], DeckPatch(audience=args.audience.strip()))
    if args.minutes:
        svc.db.set_setting("talk_target:" + copy["id"], round(args.minutes * 60))
    by_id = {s["id"]: s for s in deck["slides"]}
    rec: dict[str, Any] = {"origin": deck["id"], "ts": svc.clock(), "theme": deck["theme"], "slides": {}, "seen": [s["id"] for s in deck["slides"]],
                           "assets": {}, "sources": {}, "refused": {}}
    for old, new in zip((by_id[i] for i in chosen), copy["slides"]):
        rec["slides"][new["id"]] = {"from": old["id"], "base": slide_out(old), "revision": old["revision"]}
        rec["assets"].update(_pairs(old["blocks"], new["blocks"]))
        rec["sources"].update({str(a): b for a, b in zip(old["sources"], new["sources"])})
    _write(svc, copy["id"], rec)
    svc.refs_link(store.deck_ref(copy["id"]), store.deck_ref(deck["id"]), "version_of")
    return {**status(svc, ReadArgs(deck_id=copy["id"])), "slides": len(chosen), "left_out": len(deck["slides"]) - len(chosen)}


# ---------------- from one side to the other ----------------

class _Side:
    """The words of one presentation said in the ids of the other: pictures, sources and links between slides."""

    def __init__(self, svc: Any, giver: str, taker: str, assets: dict[str, str], sources: dict[str, int], slides: dict[str, str]):
        self.svc, self.giver, self.taker, self.assets, self.sources, self.slides = svc, giver, taker, assets, sources, slides
        self.new_assets: dict[str, str] = {}
        self.new_sources: dict[str, int] = {}

    def bring(self, docs: list[dict[str, Any]]) -> None:
        """Copy the pictures and the sources that the other side does not have yet."""
        needed = {owner[f] for doc in docs for block in doc["blocks"] for owner, f in deck_copy._asset_fields(block) if owner.get(f) and owner[f] not in self.assets}
        sources = {i for doc in docs for i in doc.get("sources") or [] if str(i) not in self.sources}
        now = self.svc.clock()
        if needed:
            self.new_assets = deck_copy._copy_assets(self.svc, self.giver, self.taker, now, [], needed)
            self.assets.update(self.new_assets)
        if sources:
            self.new_sources = {str(a): b for a, b in deck_copy._copy_sources(self.svc, self.giver, self.taker, now, sources).items()}
            self.sources.update(self.new_sources)

    def say(self, doc: dict[str, Any]) -> dict[str, Any]:
        def walk(value: Any) -> Any:
            if isinstance(value, list):
                return [walk(v) for v in value]
            if not isinstance(value, dict):
                return value
            out = {k: self.assets.get(v, v) if k in ("asset_id", "poster_id") and isinstance(v, str) else walk(v) for k, v in value.items()}
            action = out.get("action")
            if isinstance(action, dict) and action.get("kind") == "slide":
                if action.get("slide_id") in self.slides:
                    out["action"] = {**action, "slide_id": self.slides[action["slide_id"]]}
                else:
                    out.pop("action")
            return out
        return {**doc, "blocks": walk(doc["blocks"]), "sources": [self.sources[str(i)] for i in doc.get("sources") or [] if str(i) in self.sources]}


def _flip(ids: dict[str, Any]) -> dict[str, Any]:
    return {str(b): (int(a) if str(a).isdigit() and not isinstance(b, str) else a) for a, b in ids.items()}


def _blend(base: Any, mine: Any, theirs: Any, where: Any, both: list[Any]) -> Any:
    if same(mine, base) or same(mine, theirs):
        return theirs
    both.append(where)
    if all(isinstance(v, str) for v in (base, mine, theirs)):
        joined = merge_words(base, mine, theirs)
        if joined is not None:
            both.pop()
            return joined
    return theirs


def _shape(blocks: list[dict[str, Any]]) -> list[tuple[str, str]]:
    return [(b["id"], b["type"]) for b in blocks]


def _place(block: dict[str, Any], blocks: list[dict[str, Any]], aligned: bool) -> Optional[int]:
    """Where a block of the original is here: by its place when nothing was added or moved, by its id, or by being the same."""
    for i, other in enumerate(blocks):
        if (aligned or not block["id"].startswith("_")) and _shape([other]) == _shape([block]):
            return i
        if not aligned and block["id"].startswith("_") and same({**other, "id": ""}, {**block, "id": ""}):
            return i
    return None


def _blocks(base: list[dict[str, Any]], theirs: list[dict[str, Any]], mine: list[dict[str, Any]], both: list[Any]) -> list[dict[str, Any]]:
    if same(base, theirs):
        return mine
    if same(mine, base):
        return theirs
    if _shape(base) != _shape(theirs):              # blocks came, went or moved there and something was changed here: the person sees the two
        both.append("blocks")
        return theirs
    out, aligned = [dict(b) for b in mine], _shape(base) == _shape(mine)
    for was, now in zip(base, theirs):
        if same(was, now):
            continue
        at = _place(was, mine, aligned)
        if at is None:
            both.append("blocks")
            continue
        for name in [*now, *(k for k in was if k not in now)]:
            if name == "id" or same(was.get(name), now.get(name)):
                continue
            value = _blend(was.get(name), mine[at].get(name), now.get(name), name, both)
            if name in now:
                out[at][name] = value
            else:
                out[at].pop(name, None)
    return out


def merged(base: dict[str, Any], theirs: dict[str, Any], mine: dict[str, Any]) -> tuple[dict[str, Any], list[Any]]:
    """``mine`` with what turned ``base`` into ``theirs``, and the fields that were changed on both sides and could not be joined."""
    out, both = dict(mine), []
    for name in FIELDS:
        if not same(base.get(name) or "", theirs.get(name) or ""):
            out[name] = _blend(base.get(name) or "", mine.get(name) or "", theirs.get(name) or "", name, both)
    out["blocks"] = _blocks(base["blocks"], theirs["blocks"], mine["blocks"], both)
    return out, list(dict.fromkeys(both))


def _same_slide(a: dict[str, Any], b: dict[str, Any]) -> bool:
    return all(same(a.get(n) or "", b.get(n) or "") for n in FIELDS) and same(a["blocks"], b["blocks"])


# ---------------- what was decided ----------------

def _groups(changes: list[dict[str, Any]], slide_id: str) -> dict[str, set[str]]:
    """Statuses of the changes of a slide by field: ``title``, ``blocks`` (their number or order), ``blocks/<id>``; ``""``: the slide."""
    out: dict[str, set[str]] = {}
    for change in changes:
        parts = split_path(change.get("path") or "")
        if len(parts) < 2 or parts[0] != "slides" or parts[1] != slide_id:
            continue
        rest = parts[2:]
        name = "" if not rest or rest == (AFTER,) else rest[0] if rest[0] != "blocks" else "blocks" if len(rest) < 4 or rest[2] == AFTER else f"blocks/{rest[1]}"
        out.setdefault(name, set()).add(change["status"])
    return out


def _decided(base: dict[str, Any], offered: dict[str, Any], groups: dict[str, set[str]]) -> dict[str, Any]:
    """The base after a proposal: what was kept or discarded is settled, what still waits will be offered again."""
    waits = {name for name, states in groups.items() if states & set(WAITING)}
    if not waits:
        return offered
    out = {**base, **{name: offered.get(name) for name in FIELDS if name not in waits}}
    if not any(name.startswith("blocks") for name in waits):
        out["blocks"] = offered["blocks"]
    elif "blocks" not in waits and _shape(base["blocks"]) == _shape(offered["blocks"]):
        out["blocks"] = [was if f"blocks/{was['id']}" in waits else now for was, now in zip(base["blocks"], offered["blocks"])]
    return out


def _proposal(svc: Any, offer: Optional[dict[str, Any]]) -> tuple[Optional[dict[str, Any]], list[dict[str, Any]], int]:
    if not offer:
        return None, [], 0
    try:
        found = svc.proposals.get(offer["proposal"])
    except Exception:  # noqa: BLE001 - deleted with its database: there is nothing to wait for
        return None, [], 0
    waiting = 0 if found.get("status") == "withdrawn" else sum(1 for c in found["changes"] if c["status"] in WAITING)
    return found, found["changes"], waiting


def _settle(svc: Any, deck_id: str, rec: dict[str, Any], *, close: bool) -> int:
    """Take note of what the person decided. Changes that still wait are counted; with ``close`` they are taken back, to be offered again."""
    total = 0
    for way in ("down", "up"):
        offer = rec.get(way)
        proposal, changes, waiting = _proposal(svc, offer)
        if not offer:
            continue
        if waiting and not close:
            total += waiting if way == "down" else 0
            continue
        if waiting:
            svc.proposals.withdraw(offer["proposal"])
        by_path = {c.get("path"): c["status"] for c in changes}
        if way == "down":
            for sid, doc in offer["slides"].items():
                if sid in rec["slides"]:
                    entry, groups = rec["slides"][sid], _groups(changes, sid)
                    entry["base"] = _decided(entry["base"], doc, groups)
                    if not any(states & set(WAITING) for states in groups.values()):
                        entry["revision"] = offer["revisions"][sid]
            for sid, made in offer.get("new", {}).items():
                state = by_path.get(f"slides/{sid}")
                if state in WAITING or state is None:
                    continue
                rec["seen"].append(made["from"])
                if state == "kept":
                    rec["slides"][sid] = made
            for sid in offer.get("gone", []):
                if by_path.get(f"slides/{sid}") not in WAITING:
                    rec["slides"].pop(sid, None)
            if "theme" in offer and by_path.get("theme") not in WAITING:
                rec["theme"] = offer["theme"]
        else:
            for sid, doc in offer["slides"].items():
                for name, states in _groups(changes, rec["slides"].get(sid, {}).get("from", "")).items():
                    if name and not states & {*WAITING, "kept"}:
                        rec["refused"].setdefault(sid, {})[name.split("/")[0]] = doc.get(name.split("/")[0])
            for oid, made in offer.get("new", {}).items():
                state = by_path.get(f"slides/{oid}")
                if state == "kept":
                    rec["slides"][made["slide"]] = {"from": oid, "base": made["base"], "revision": 0}
                    rec["seen"].append(oid)
                elif state is not None and state not in WAITING:
                    rec["refused"].setdefault(made["slide"], {})["slide"] = True
        rec.pop(way)
    return total


# ---------------- reading ----------------

def _compare(svc: Any, deck_id: str, rec: dict[str, Any]) -> dict[str, Any]:
    """What the original has that this version has not been told. Nothing is copied: pictures not here yet keep their old id."""
    theirs, mine = _slides(svc, rec["origin"]), {s["id"]: slide_out(s) for s in _slides(svc, deck_id)}
    now = {s["id"]: s for s in theirs}
    side = _Side(svc, rec["origin"], deck_id, dict(rec["assets"]), dict(rec["sources"]), {e["from"]: sid for sid, e in rec["slides"].items() if sid in mine})
    changed, gone = [], []
    for sid, entry in list(rec["slides"].items()):
        if sid not in mine:
            rec["slides"].pop(sid)              # taken out of the version by hand
            continue
        there = now.get(entry["from"])
        if there is None:
            gone.append({"slide_id": sid, "title": mine[sid]["title"]})
            continue
        if there["revision"] == entry["revision"]:
            continue
        doc = slide_out(there)
        out, both = merged(side.say(entry["base"]), side.say(doc), mine[sid])
        if _same_slide(out, mine[sid]):         # already the same here, or changed back there
            entry.update(base=doc, revision=there["revision"])
            continue
        fields = [n for n in (*FIELDS, "blocks") if not same(out.get(n) or "", mine[sid].get(n) or "")]
        changed.append({"slide_id": sid, "from": entry["from"], "title": there["title"], "fields": fields, "both": bool(both)})
    known = {*rec["seen"], *(e["from"] for e in rec["slides"].values())}
    new = [{"from": s["id"], "position": s["position"], "title": s["title"]} for s in theirs if s["id"] not in known]
    return {"changed": changed, "new": new, "gone": gone}


def _own(svc: Any, deck_id: str, rec: dict[str, Any]) -> tuple[_Side, dict[str, dict[str, Any]], list[dict[str, Any]]]:
    """What this version has that the original has not: ``{slide: its slide in the original's words}`` and its own new slides."""
    slides = _slides(svc, deck_id)
    side = _Side(svc, deck_id, rec["origin"], _flip(rec["assets"]), _flip(rec["sources"]), {sid: e["from"] for sid, e in rec["slides"].items()})
    here = {}
    for slide in slides:
        entry = rec["slides"].get(slide["id"])
        if entry is None:
            continue
        doc, refused = side.say(slide_out(slide)), rec["refused"].get(slide["id"], {})
        for name, value in refused.items():     # said no, and it has not been written again since
            if name in doc and same(doc[name], value):
                doc[name] = entry["base"].get(name)
        if not _same_slide(doc, entry["base"]):
            here[slide["id"]] = {**doc, "id": entry["from"]}
    return side, here, [s for s in slides if s["id"] not in rec["slides"] and not rec["refused"].get(s["id"], {}).get("slide")]


def _title(svc: Any, deck_id: str) -> Optional[str]:
    row = svc.db.one("SELECT title FROM decks WHERE id = ?", (deck_id,))
    return row["title"] if row else None


def of(svc: Any, deck_id: str) -> Optional[dict[str, Any]]:
    """The original of a version and what is new there; None for a presentation that follows none."""
    rec = _read(svc, deck_id)
    if rec is None:
        return None
    title = _title(svc, rec["origin"])
    if title is None:
        return {"deck_id": None, "title": None, "lost": True}
    before = repr(rec)
    waiting = _settle(svc, deck_id, rec, close=False)
    news = _compare(svc, deck_id, rec) if not waiting else {"changed": [], "new": [], "gone": []}
    if repr(rec) != before:
        _write(svc, deck_id, rec)
    _, here, added = _own(svc, deck_id, rec)
    theme = svc.db.one("SELECT theme FROM decks WHERE id = ?", (rec["origin"],))["theme"]
    return {"deck_id": rec["origin"], "title": title, "uri": store.deck_ref(rec["origin"]), "waiting": waiting, "proposal": (rec.get("down") or {}).get("proposal"), **news,
            "theme_changed": theme != rec["theme"], "behind": len(news["changed"]) + len(news["new"]) + len(news["gone"]),
            "own": len(here) + len(added)}


def followers(svc: Any, deck_id: str) -> list[str]:
    rows = svc.db.query("SELECT s.key FROM settings s JOIN decks d ON s.key = ? || d.id WHERE json_extract(s.value, '$.origin') = ? ORDER BY d.created_ts", (KEY, deck_id))
    return [r["key"].removeprefix(KEY) for r in rows]


def origins(svc: Any) -> dict[str, str]:
    """``{version: original}`` of the whole library, for its list."""
    return {r["key"].removeprefix(KEY): r["origin"] for r in svc.db.query(
        "SELECT key, json_extract(value, '$.origin') AS origin FROM settings WHERE key LIKE ?", (KEY + "%",))}


def status(svc: Any, args: ReadArgs) -> dict[str, Any]:
    deck = store.deck_view(svc, args.deck_id)
    items = []
    for other in followers(svc, args.deck_id):
        view, state = store.deck_view(svc, other), of(svc, other)
        items.append({"deck_id": other, "title": view["title"], "uri": store.deck_ref(other), "audience": view["audience"], "slides": len(view["slides"]),
                      "seconds": sum(t["seconds"] for t in talk_times.slide_times(svc, view).values()), "behind": state["behind"], "waiting": state["waiting"], "own": state["own"]})
    out = {"deck_id": deck["id"], "title": deck["title"], "version_of": of(svc, args.deck_id), "versions": items}
    if args.minutes is not None:
        out["plan"] = plan(svc, deck, args.minutes)
    return out


# ---------------- offering ----------------

_SAY = {
    "es": {"down": "Traer lo que ha cambiado en «{title}»", "up": "Llevar lo cambiado en «{title}»", "both": "También cambiadas en esta: {list}."},
    "en": {"down": "Bring what changed in “{title}”", "up": "Take what changed in “{title}”", "both": "Changed here too: {list}."},
}


def update(svc: Any, args: UpdateArgs) -> dict[str, Any]:
    rec = _read(svc, args.deck_id)
    store._deck_row(svc, args.deck_id)
    if rec is None:
        raise CiceroError("This presentation is not a version of another one; deck_version_create makes one.", code="not_a_version")
    if not args.follow:
        _settle(svc, args.deck_id, rec, close=True)
        _write(svc, args.deck_id, None)
        return {"deck_id": args.deck_id, "follows": False}
    if _title(svc, rec["origin"]) is None:
        raise NotFound("The original of this version was deleted.")
    _settle(svc, args.deck_id, rec, close=True)
    work: Callable[..., dict[str, Any]] = _bring if args.direction == "from_original" else _take
    with svc.db.transaction():
        result = work(svc, args.deck_id, rec)
        _write(svc, args.deck_id, rec)
    return {"deck_id": args.deck_id, "direction": args.direction, **result}


def _open(svc: Any, deck_id: str, document: dict[str, Any], way: str, other: str, both: list[str]) -> Optional[dict[str, Any]]:
    words = _SAY.get(svc.default_language(), _SAY["es"])
    made = svc.proposals.toward(store.deck_ref(deck_id), document, words[way].format(title=_title(svc, other)))
    proposal = made.get("proposal")
    if made.get("empty") or not proposal:
        return None
    if both:
        svc.proposals.ready(proposal["id"], words["both"].format(list=", ".join(both)))
    return proposal


def _bring(svc: Any, deck_id: str, rec: dict[str, Any]) -> dict[str, Any]:
    news = _compare(svc, deck_id, rec)
    now = {s["id"]: s for s in _slides(svc, rec["origin"])}
    document = svc.proposals.document(store.deck_ref(deck_id))
    mine = {s["id"]: s for s in document["slides"]}
    side = _Side(svc, rec["origin"], deck_id, rec["assets"], rec["sources"], {e["from"]: sid for sid, e in rec["slides"].items()})
    offer: dict[str, Any] = {"slides": {}, "revisions": {}, "new": {}, "gone": [g["slide_id"] for g in news["gone"]]}
    docs = {i: slide_out(now[i]) for i in [*(c["from"] for c in news["changed"]), *(n["from"] for n in news["new"])]}
    side.bring(list(docs.values()))
    both = []
    for item in news["changed"]:
        sid, doc = item["slide_id"], docs[item["from"]]
        mine[sid], clash = merged(side.say(rec["slides"][sid]["base"]), side.say(doc), mine[sid])
        offer["slides"][sid], offer["revisions"][sid] = doc, now[item["from"]]["revision"]
        if clash:
            both.append(f"«{mine[sid]['title'] or item['title']}»")
    order = [s["id"] for s in document["slides"] if s["id"] not in offer["gone"]]
    there, place = list(now), {e["from"]: sid for sid, e in rec["slides"].items()}
    for item in news["new"]:
        sid = new_id()
        before = next((place[i] for i in reversed(there[: there.index(item["from"])]) if place.get(i) in order), None)
        order.insert(order.index(before) + 1 if before else 0, sid)
        place[item["from"]] = sid
        mine[sid] = {**side.say(docs[item["from"]]), "id": sid}
        offer["new"][sid] = {"from": item["from"], "base": docs[item["from"]], "revision": now[item["from"]]["revision"]}
    document = {**document, "slides": [mine[i] for i in order]}
    theme = svc.db.one("SELECT theme FROM decks WHERE id = ?", (rec["origin"],))["theme"]
    if theme != rec["theme"]:
        if document["theme"] == rec["theme"]:
            document["theme"] = offer["theme"] = theme
        else:
            rec["theme"] = theme
    proposal = _open(svc, deck_id, document, "down", rec["origin"], both)
    if proposal:
        rec["down"] = {**offer, "proposal": proposal["id"]}
    return {"proposal": proposal, **{k: len(news[k]) for k in ("changed", "new", "gone")}, "both": both}


def _take(svc: Any, deck_id: str, rec: dict[str, Any]) -> dict[str, Any]:
    side, here, added = _own(svc, deck_id, rec)
    document = svc.proposals.document(store.deck_ref(rec["origin"]))
    there = {s["id"]: s for s in document["slides"]}
    raw = {s["id"]: slide_out(s) for s in _slides(svc, deck_id)}
    side.bring([raw[i] for i in [*here, *(s["id"] for s in added)]])
    rec["assets"].update({b: a for a, b in side.new_assets.items()})
    rec["sources"].update({str(b): int(a) for a, b in side.new_sources.items()})
    offer: dict[str, Any] = {"slides": {}, "new": {}}
    both = []
    _, here, _ = _own(svc, deck_id, rec)                      # again, now that every picture has its name there
    for sid, doc in here.items():
        entry = rec["slides"][sid]
        if entry["from"] not in there:
            continue
        there[entry["from"]], clash = merged(entry["base"], doc, there[entry["from"]])
        offer["slides"][sid] = doc
        if clash:
            both.append(f"«{doc['title']}»")
    order, mine = [s["id"] for s in document["slides"]], list(raw)
    place = {sid: e["from"] for sid, e in rec["slides"].items()}
    for slide in added:
        oid = new_id()
        before = next((place[i] for i in reversed(mine[: mine.index(slide["id"])]) if place.get(i) in order), None)
        order.insert(order.index(before) + 1 if before else 0, oid)
        place[slide["id"]] = oid
        there[oid] = {**side.say(raw[slide["id"]]), "id": oid}
        offer["new"][oid] = {"slide": slide["id"], "base": there[oid]}
    proposal = _open(svc, rec["origin"], {**document, "slides": [there[i] for i in order]}, "up", deck_id, both)
    if proposal:
        rec["up"] = {**offer, "proposal": proposal["id"]}
    return {"proposal": proposal, "original": rec["origin"], "changed": len(offer["slides"]), "new": len(offer["new"]), "both": both}
