"""Live presentation sessions: what is on the audience's screen, the clock and the marks made on top.

One session per deck, in memory. The presenter's page, the audience window, a phone and an agent all send the same
commands to :func:`control`; every change is pushed to whoever is listening. The audience's page never carries notes.

The browser runs the same rules (``client/show/state.js``) so a talk goes on when the server cannot be reached; the two
are kept equal by ``tests/fixtures/show_vectors.json``. ``adopt`` hands the browser's state back afterwards.
"""
from __future__ import annotations

import json
import threading
import uuid
from pathlib import Path
from typing import Any, Callable, Literal, Optional

from pydantic import BaseModel, Field, field_validator

from . import decks as store
from .errors import CiceroError, RevisionConflict
from .layouts import build_plan
from .themes import theme_of

ACTIVE_S = 900          # a session counts as in use this long after its last command
FORGOTTEN_S = 7200      # a stopped session older than this starts again from the first slide
MAX_STROKES = 400
MAX_POINTS = 1200
RUNTIME = Path(__file__).resolve().parent / "static" / "visual-runtime"


class StartArgs(BaseModel):
    deck_id: str
    target_seconds: Optional[int] = Field(None, ge=30, le=14400, description="Time you have. Defaults to the last one used for this deck, or 15 minutes.")
    main_slide_count: Optional[int] = Field(None, ge=1, le=40)
    restart: bool = False
    keep: bool = Field(False, description="With restart: take the slide edits but keep the place, the clock and the marks.")
    rehearsal: bool = Field(False, description="A rehearsal: the marks of time per slide feed the listening analysis.")


class StateArgs(BaseModel):
    deck_id: str


class Stroke(BaseModel):
    """A mark on a slide. ``points``: x, y, x, y… as fractions of the slide."""
    id: str = Field(..., min_length=1, max_length=40)
    points: list[float] = Field(..., min_length=2, max_length=MAX_POINTS * 2)
    color: str = Field("#e5484d", pattern=r"^#[0-9a-fA-F]{6}$")
    width: float = Field(0.004, gt=0, le=0.06, description="Fraction of the slide's width.")
    marker: bool = Field(False, description="A translucent highlighter instead of a pen.")

    @field_validator("points")
    @classmethod
    def _pairs(cls, value: list[float]) -> list[float]:
        if len(value) % 2 or any(not -0.2 <= v <= 1.2 for v in value):
            raise ValueError("points are x, y pairs between 0 and 1")
        return [round(v, 4) for v in value]


ACTIONS = ("next", "previous", "goto", "sync", "branch", "return", "pause", "resume", "reset", "blackout", "target", "main",
           "route", "ink", "ink_undo", "ink_clear", "scene")


class ControlArgs(BaseModel):
    deck_id: str
    action: Literal["next", "previous", "goto", "sync", "branch", "return", "pause", "resume", "reset", "blackout", "target", "main",
                    "route", "ink", "ink_undo", "ink_clear", "scene"]
    slide_id: Optional[str] = Field(None, max_length=40)
    slide_index: Optional[int] = Field(None, ge=0, le=39)
    fragment_index: Optional[int] = Field(None, ge=-1, le=39)
    blackout: Optional[bool] = None
    target_seconds: Optional[int] = Field(None, ge=30, le=14400)
    main_slide_count: Optional[int] = Field(None, ge=1, le=40)
    route: Optional[Literal["full", "short"]] = Field(None, description="route: short follows only the slides of the short version.")
    slides: Optional[list[str]] = Field(None, max_length=40, description="With route=short: the slides to follow, instead of the prepared ones.")
    stroke: Optional[Stroke] = Field(None, description="With ink: the mark to draw on slide_id (the slide on screen by default).")
    camera: Optional[dict[str, Any]] = Field(None, description="With scene: {index, position:[x,y,z], target:[x,y,z]} of a 3D figure on the slide.")
    expected_version: Optional[int] = Field(None, ge=1)


PUBLIC = ("session_id", "deck_id", "version", "slide_index", "fragment_index", "blackout", "running", "target_seconds", "main_slide_count",
          "slides", "content_version", "media_command", "route", "short", "ink", "scene", "rehearsal")


class Sessions:
    def __init__(self, clock: Callable[[], float]):
        self.clock = clock
        self.lock = threading.RLock()
        self.rooms: dict[str, dict[str, Any]] = {}

    def require(self, deck_id: str) -> dict[str, Any]:
        if deck_id not in self.rooms:
            raise CiceroError("Start a live presentation session first.")
        return self.rooms[deck_id]

    def busy(self) -> bool:
        """Somebody is presenting (or was a moment ago): the app must stay loaded."""
        now = self.clock()
        with self.lock:
            return any(room["running"] or room["listeners"] or now - room["touched"] < ACTIVE_S for room in self.rooms.values())

    # ---------------- clock ----------------
    def elapsed(self, room: dict[str, Any]) -> float:
        return room["elapsed"] + (max(0, self.clock() - room["resumed"]) if room["running"] else 0)

    def tick(self, room: dict[str, Any]) -> None:
        """Add the time since the last mark to the slide on screen, while the timer runs: a measured rehearsal."""
        now = self.clock()
        if room["running"]:
            sid = room["slides"][room["slide_index"]]["id"]
            room["dwell"][sid] = room["dwell"].get(sid, 0) + max(0, now - room["mark"])
        room["mark"] = now

    def dwell(self, room: dict[str, Any]) -> dict[str, float]:
        out = dict(room["dwell"])
        if room["running"]:
            sid = room["slides"][room["slide_index"]]["id"]
            out[sid] = out.get(sid, 0) + max(0, self.clock() - room["mark"])
        return {k: round(v, 1) for k, v in out.items()}

    def note(self, room: dict[str, Any]) -> None:
        """Remember when each slide and step came on screen, in seconds of the talk."""
        slide = room["slides"][room["slide_index"]]["id"]
        marks = room["marks"]
        if not marks or (marks[-1]["slide_id"], marks[-1]["step"]) != (slide, room["fragment_index"]):
            marks.append({"at": round(self.elapsed(room), 2), "slide_id": slide, "step": room["fragment_index"]})
            del marks[:-2000]

    def public(self, room: dict[str, Any]) -> dict[str, Any]:
        elapsed = self.elapsed(room)
        dwell = self.dwell(room)
        return {k: room[k] for k in PUBLIC} | {
            "elapsed_seconds": round(elapsed, 2), "remaining_seconds": round(room["target_seconds"] - elapsed, 2),
            "return_depth": len(room["navigation_stack"]), "stack": [list(p) for p in room["navigation_stack"]], "slide_seconds": dwell,
            "current_slide_seconds": dwell.get(room["slides"][room["slide_index"]]["id"], 0)}

    # ---------------- listeners ----------------
    def listen(self, deck_id: str, session_id: str, fn: Callable[[dict[str, Any]], None]) -> Callable[[], None]:
        """Call ``fn`` with every change; returns how to stop. ``fn`` must not block."""
        with self.lock:
            room = self.require(deck_id)
            if room["session_id"] != session_id:
                raise CiceroError("This presentation session was replaced. Open its current audience URL.")
            room["listeners"].append(fn)

        def stop() -> None:
            with self.lock:
                if fn in room["listeners"]:
                    room["listeners"].remove(fn)
                room["touched"] = self.clock()
        return stop

    def tell(self, room: dict[str, Any], message: dict[str, Any]) -> None:
        for fn in list(room["listeners"]):
            try:
                fn(message)
            except Exception:  # noqa: BLE001 - a page that went away
                pass


def _slides(svc: Any, deck: dict[str, Any]) -> list[dict[str, Any]]:
    slides = []
    for i, slide in enumerate(deck["slides"]):
        plan = build_plan(slide, deck_title=deck["title"], theme=theme_of(deck), number=i + 1, total=len(deck["slides"]), lang=deck["language"],
                          assets=svc.assets_lookup(), chrome=deck.get("chrome"))
        groups = {b.build for b in plan.boxes if b.build and b.effect != "none"}
        slides.append({"id": slide["id"], "title": slide["title"], "revision": slide["revision"], "steps": len(groups),
                       "media": [{"asset_id": b["asset_id"], "type": b["type"], "caption": b.get("caption", ""),
                                  "start": b.get("start", 0), "end": b.get("end"), "volume": b.get("volume", 1)}
                                 for b in slide["blocks"] if b["type"] in ("audio", "video")]})
    return slides


def target_key(deck_id: str) -> str:
    return "talk_target:" + deck_id


def target_seconds(svc: Any, deck_id: str) -> int:
    """The time this talk has: the last one the person set, or 15 minutes."""
    value = svc.db.get_setting(target_key(deck_id), None)
    return int(value) if isinstance(value, (int, float)) and 30 <= value <= 14400 else 900


def start(svc: Any, args: StartArgs) -> dict[str, Any]:
    from .short_version import slide_ids as short_ids
    from .talk_times import main_count

    deck = store.deck_view(svc, args.deck_id)
    if not deck["slides"]:
        raise CiceroError("Add slides before starting a presentation.")
    if args.main_slide_count and args.main_slide_count > len(deck["slides"]):
        raise CiceroError("The main talk cannot exceed the slide count.")
    sessions = svc.presentations
    if args.target_seconds:
        svc.db.set_setting(target_key(args.deck_id), args.target_seconds)
    with sessions.lock:
        old = sessions.rooms.get(args.deck_id)
        forgotten = old is not None and not old["running"] and not old["listeners"] and sessions.clock() - old["touched"] > FORGOTTEN_S
        if args.restart or old is None or forgotten:
            slides = _slides(svc, deck)
            now = sessions.clock()
            room = {"session_id": uuid.uuid4().hex, "deck_id": args.deck_id, "version": 1, "slide_index": 0, "fragment_index": -1,
                    "blackout": False, "running": False, "elapsed": 0, "resumed": now,
                    "target_seconds": args.target_seconds or target_seconds(svc, args.deck_id),
                    "main_slide_count": args.main_slide_count or main_count(deck), "slides": slides, "content_version": 1, "media_command": None,
                    "navigation_stack": [], "dwell": {}, "mark": now, "route": "full", "short": short_ids(svc, deck), "ink": {}, "scene": {},
                    "marks": [], "rehearsal": args.rehearsal, "listeners": [], "touched": now}
            if old is not None and args.keep:
                _carry(sessions, old, room)
            sessions.rooms[args.deck_id] = room
            if old is not None:
                sessions.tell(old, {"type": "replaced", "session_id": room["session_id"]})
        room = sessions.rooms[args.deck_id]
        room["touched"] = sessions.clock()
        base = f"/api/decks/{args.deck_id}/live/{room['session_id']}"
        return sessions.public(room) | {
            "presenter_url": svc.base_url() + f"/#/presenter/{args.deck_id}",
            "audience_url": svc.base_url() + base + "/audience.html",
            "audience_path": base + "/audience.html",
            "persistence": "local memory until server restart; restart=true adopts deck edits (keep=true keeps the place and the clock)"}


def _carry(sessions: Sessions, old: dict[str, Any], room: dict[str, Any]) -> None:
    """The new session goes on from where the old one was, by slide id: an edit in the middle of a talk loses nothing."""
    sessions.tick(old)
    where = {s["id"]: i for i, s in enumerate(room["slides"])}
    current = old["slides"][old["slide_index"]]["id"]
    index = where.get(current)
    if index is None:  # the slide on screen was deleted: the next one that is still there
        later = [where[s["id"]] for s in old["slides"][old["slide_index"]:] if s["id"] in where]
        index = later[0] if later else len(room["slides"]) - 1
        fragment = -1
    else:
        fragment = min(old["fragment_index"], room["slides"][index]["steps"] - 1)
    room.update(slide_index=index, fragment_index=fragment, elapsed=sessions.elapsed(old), running=old["running"], blackout=old["blackout"],
                target_seconds=old["target_seconds"], route=old["route"], marks=old["marks"], rehearsal=old["rehearsal"],
                main_slide_count=len(room["slides"]) if old["main_slide_count"] >= len(old["slides"]) else min(old["main_slide_count"], len(room["slides"])),
                dwell={k: v for k, v in old["dwell"].items() if k in where}, ink={k: v for k, v in old["ink"].items() if k in where})
    kept = [i for i in old["short"] if i in where]
    if old["route"] == "short" and kept:
        room["short"] = kept


def state(svc: Any, args: StateArgs) -> dict[str, Any]:
    with svc.presentations.lock:
        room = svc.presentations.require(args.deck_id)
        return validate_room(svc, args.deck_id, room["session_id"])


def _short_step(room: dict[str, Any], direction: int) -> Optional[int]:
    """The next slide of the short version from here, even when the slide on screen is not one of them."""
    kept = set(room["short"])
    at = room["slide_index"] + direction
    while 0 <= at < len(room["slides"]):
        if room["slides"][at]["id"] in kept:
            return at
        at += direction
    return None


def control(svc: Any, args: ControlArgs) -> dict[str, Any]:
    sessions = svc.presentations
    with sessions.lock:
        room = sessions.require(args.deck_id)
        validate_room(svc, args.deck_id, room["session_id"])
        if args.expected_version is not None and args.expected_version != room["version"]:
            raise RevisionConflict("Presentation state changed. Read the current version.")
        if args.action == "sync" and args.slide_index == room["slide_index"] and args.fragment_index == room["fragment_index"]:
            return sessions.public(room)
        sessions.tick(room)
        apply(room, args, sessions)
        room["version"] += 1
        room["touched"] = sessions.clock()
        if room["running"]:
            sessions.note(room)
        public = sessions.public(room)
        sessions.tell(room, {"type": "state", "state": public})
    if args.action == "target":
        svc.db.set_setting(target_key(args.deck_id), args.target_seconds)
    return public


def apply(room: dict[str, Any], args: ControlArgs, sessions: Sessions) -> None:
    """The rules of a command, the same as ``reduce`` in ``client/show/state.js``."""
    slides = room["slides"]
    slide, fragment, steps = room["slide_index"], room["fragment_index"], slides[room["slide_index"]]["steps"]
    short = room["route"] == "short"
    here = args.slide_id or slides[slide]["id"]
    if args.action == "next":
        after = _short_step(room, 1) if short else slide + 1 if slide < len(slides) - 1 else None
        if fragment < steps - 1:
            fragment += 1
        elif after is not None:
            slide, fragment = after, -1
    elif args.action == "previous":
        before = _short_step(room, -1) if short else slide - 1 if slide > 0 else None
        if fragment >= 0:
            fragment -= 1
        elif before is not None:
            slide, fragment = before, slides[before]["steps"] - 1
    elif args.action in ("goto", "sync", "branch"):
        target = next((i for i, s in enumerate(slides) if s["id"] == args.slide_id), None) if args.slide_id else args.slide_index
        if target is None or target >= len(slides):
            raise CiceroError("Choose an existing slide ID or zero-based index.")
        slide, fragment = target, args.fragment_index if args.fragment_index is not None else -1
        if fragment >= slides[slide]["steps"]:
            raise CiceroError("The fragment index exceeds the stages on this slide.")
        if args.action == "branch" and (slide, fragment) != (room["slide_index"], room["fragment_index"]):
            room["navigation_stack"].append((room["slide_index"], room["fragment_index"]))
    elif args.action == "return":
        if not room["navigation_stack"]:
            raise CiceroError("There is no branch origin to return to.")
        slide, fragment = room["navigation_stack"].pop()
    elif args.action == "blackout":
        room["blackout"] = args.blackout if args.blackout is not None else not room["blackout"]
    elif args.action in ("pause", "resume", "reset"):
        room["elapsed"] = sessions.elapsed(room)
        room["running"] = args.action == "resume"
        room["resumed"] = sessions.clock()
        if args.action == "reset":
            room["elapsed"] = 0
            room["dwell"] = {}
            room["marks"] = []
    elif args.action == "target":
        if args.target_seconds is None:
            raise CiceroError("Supply target_seconds.")
        room["target_seconds"] = args.target_seconds
    elif args.action == "main":
        if args.main_slide_count is None or args.main_slide_count > len(slides):
            raise CiceroError("Supply an existing main slide count.")
        room["main_slide_count"] = args.main_slide_count
    elif args.action == "route":
        if args.route is None:
            raise CiceroError("Supply route: full or short.")
        if args.route == "short":
            known = {s["id"] for s in slides}
            chosen = [i for i in (args.slides if args.slides is not None else room["short"]) if i in known]
            if not chosen:
                raise CiceroError("There is no short version yet: prepare it, or pass the slides to follow.", code="no_short_version")
            room["short"] = [s["id"] for s in slides if s["id"] in set(chosen)]
        room["route"] = args.route
    elif args.action in ("ink", "ink_undo", "ink_clear"):
        if here not in {s["id"] for s in slides}:
            raise CiceroError("Choose an existing slide ID or zero-based index.")
        strokes = [] if args.action == "ink_clear" else list(room["ink"].get(here, []))
        if args.action == "ink":
            if args.stroke is None:
                raise CiceroError("Supply the stroke to draw.")
            data = args.stroke.model_dump()
            strokes = [s for s in strokes if s["id"] != data["id"]] + [data]
        elif args.action == "ink_undo":
            strokes = strokes[:-1]
        room["ink"] = {k: v for k, v in room["ink"].items() if k != here} | ({here: strokes[-MAX_STROKES:]} if strokes else {})
    elif args.action == "scene":
        camera = args.camera or {}
        try:
            data = {"index": int(camera.get("index", 0)), "position": [float(v) for v in camera["position"]][:3],
                    "target": [float(v) for v in camera["target"]][:3]}
        except (KeyError, TypeError, ValueError):
            raise CiceroError("Supply camera with index, position and target.") from None
        room["scene"] = {**room["scene"], here: data}
    if slide != room["slide_index"]:
        room["media_command"] = None
    room.update(slide_index=slide, fragment_index=fragment)


class PointerArgs(BaseModel):
    """Where the pointer is on the slide (fractions), or nothing to take it away. Not kept: it only passes through."""
    x: Optional[float] = Field(None, ge=-0.1, le=1.1)
    y: Optional[float] = Field(None, ge=-0.1, le=1.1)


def point(svc: Any, deck_id: str, session_id: str, args: PointerArgs, *, sender: str = "") -> None:
    sessions = svc.presentations
    with sessions.lock:
        room = sessions.require(deck_id)
        if room["session_id"] == session_id:
            sessions.tell(room, {"type": "pointer", "x": args.x, "y": args.y, "from": sender})


class AdoptBody(BaseModel):
    """What the presenter's page kept doing while the server was away."""
    slide_id: str = Field(..., max_length=40)
    fragment_index: int = Field(-1, ge=-1, le=39)
    elapsed_seconds: float = Field(0, ge=0, le=86400, allow_inf_nan=False)
    running: bool = False
    blackout: bool = False
    route: Literal["full", "short"] = "full"
    short: list[str] = Field(default_factory=list, max_length=40)
    slide_seconds: dict[str, float] = Field(default_factory=dict)
    target_seconds: Optional[int] = Field(None, ge=30, le=14400)
    ink: dict[str, list[Stroke]] = Field(default_factory=dict)


def adopt(svc: Any, deck_id: str, body: AdoptBody) -> dict[str, Any]:
    """Take the state of the presenter's page after a cut (the app was restarted, the machine slept)."""
    if deck_id not in svc.presentations.rooms:
        start(svc, StartArgs(deck_id=deck_id, target_seconds=body.target_seconds))
    sessions = svc.presentations
    with sessions.lock:
        room = sessions.require(deck_id)
        where = {s["id"]: i for i, s in enumerate(room["slides"])}
        index = where.get(body.slide_id, room["slide_index"])
        now = sessions.clock()
        room.update(slide_index=index, fragment_index=min(body.fragment_index, room["slides"][index]["steps"] - 1), elapsed=body.elapsed_seconds,
                    running=body.running, resumed=now, mark=now, blackout=body.blackout, touched=now, version=room["version"] + 1,
                    dwell={k: float(v) for k, v in body.slide_seconds.items() if k in where},
                    ink={k: [s.model_dump() for s in v[-MAX_STROKES:]] for k, v in body.ink.items() if k in where and v})
        if body.target_seconds:
            room["target_seconds"] = body.target_seconds
        kept = [i for i in body.short if i in where]
        if kept:
            room["short"] = kept
        room["route"] = body.route if room["short"] else "full"
        if room["running"]:
            sessions.note(room)
        public = sessions.public(room)
        sessions.tell(room, {"type": "state", "state": public})
        return public


def validate_room(svc: Any, deck_id: str, session_id: str) -> dict[str, Any]:
    with svc.presentations.lock:
        room = svc.presentations.require(deck_id)
        if room["session_id"] != session_id:
            raise CiceroError("This presentation session was replaced. Open its current audience URL.")
        store._deck_row(svc, deck_id)
        current = svc.db.query("SELECT id,revision FROM slides WHERE deck_id=? ORDER BY position", (deck_id,))
        if [(s["id"], s["revision"]) for s in current] != [(s["id"], s["revision"]) for s in room["slides"]]:
            old = {s["id"]: s["revision"] for s in room["slides"]}
            only_data = [s["id"] for s in current] == [s["id"] for s in room["slides"]]
            for slide in current:
                reasons = svc.db.query("SELECT reason FROM revisions WHERE slide_id=? AND revision>?", (slide["id"], old.get(slide["id"], 0)))
                if any(r["reason"] != "linked data refresh" for r in reasons):
                    only_data = False
            if not only_data:
                raise RevisionConflict("Slides changed during this session. Restart the session to adopt them.")
            for slide in room["slides"]:
                slide["revision"] = next(s["revision"] for s in current if s["id"] == slide["id"])
            room["content_version"] += 1
            room["version"] += 1
        return sessions_copy(svc, deck_id)


def sessions_copy(svc: Any, deck_id: str) -> dict[str, Any]:
    return svc.presentations.public(svc.presentations.require(deck_id))


def stage_document(document: str, config: dict[str, Any]) -> str:
    """A slide document turned into a stage: it draws what the session says and sends what is pressed on it."""
    runtime = (RUNTIME / "show-stage.js").read_text(encoding="utf-8").replace("</", "<\\/")
    data = json.dumps(config, ensure_ascii=False).replace("</", "<\\/")
    return document.replace("</body>", f'<script type="application/json" id="show-config">{data}</script><script>{runtime}</script></body>')


def audience_document(svc: Any, deck_id: str, session_id: str, *, monitor: bool = False) -> str:
    initial = validate_room(svc, deck_id, session_id)
    document = svc.preview_html(deck_id, mode="present")
    base = f"/api/decks/{deck_id}/live/{session_id}"
    return stage_document(document, {"base": base, "content_version": initial["content_version"], "monitor": monitor})


class MediaControlArgs(BaseModel):
    deck_id: str
    action: Literal["play", "pause", "seek", "volume", "mute"]
    media_index: int = Field(0, ge=0)
    value: Optional[float] = Field(None, ge=0, allow_inf_nan=False)


def media_control(svc: Any, args: MediaControlArgs) -> dict[str, Any]:
    sessions = svc.presentations
    with sessions.lock:
        room = sessions.require(args.deck_id)
        validate_room(svc, args.deck_id, room["session_id"])
        slide = store.get_slide(svc, args.deck_id, room["slides"][room["slide_index"]]["id"])
        media = [b for b in slide["blocks"] if b["type"] in ("audio", "video")]
        if args.media_index >= len(media):
            raise CiceroError("No media at that index on the current slide.")
        block = media[args.media_index]
        if args.action in ("seek", "volume", "mute") and args.value is None:
            raise CiceroError("This media command requires value.")
        if args.action == "volume" and args.value > 1:
            raise CiceroError("Volume must be between zero and one.")
        if args.action == "seek":
            info = svc.assets_lookup()(block["asset_id"])
            end = block.get("end") or info.get("metadata", {}).get("duration") or float("inf")
            if not block.get("start", 0) <= args.value <= end:
                raise CiceroError("Seek must stay inside the authored playback range.")
        room["version"] += 1
        room["touched"] = sessions.clock()
        room["media_command"] = {**args.model_dump(exclude={"deck_id"}, exclude_none=True), "version": room["version"],
                                 "slide_id": slide["id"], "asset_id": block["asset_id"]}
        public = sessions.public(room)
        sessions.tell(room, {"type": "state", "state": public})
        return public
