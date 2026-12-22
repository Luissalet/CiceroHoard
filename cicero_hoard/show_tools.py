"""Tools for the day of the talk: the short version, the remote, the check before leaving and the package."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field

from . import export_show, preflight, short_version
from .hoard_link.agentkit import Tool, ann
from .talk import talk

INSTRUCTIONS = """\nGiving the talk: deck_talk reads what the presenter's page shows (notes, seconds per slide, short version, questions).
deck_short_version prepares the version for half the time: it takes slides out and never shrinks text; hold and drop are the person's word.
In a live session deck_live_control action=route route=short follows it at once, and action=ink / scene mark and turn what is on screen.
Before leaving: deck_preflight plays every slide of the package with the network off and says what the audience would notice;
fix what it reports as stop, then deck_package makes the file that opens in any browser with the presenter's page inside (it carries the notes)."""


class DeckArgs(BaseModel):
    deck_id: str = Field(..., max_length=40)


class PackageArgs(DeckArgs):
    spare: list[Literal["pdf", "pptx"]] = Field(default_factory=list, max_length=2, description="Copies in the same zip, for a room that only takes one of those.")


class PhoneArgs(DeckArgs):
    action: Literal["open", "close", "state"] = "state"
    address: str = Field("", max_length=60, description="One of the computer's addresses, when it has several.")


def _phone(svc: Any, args: PhoneArgs) -> dict[str, Any]:
    if args.action == "open":
        return {k: v for k, v in svc.remote.open(args.deck_id, args.address).items() if k != "qr"}
    if args.action == "close":
        return svc.remote.close()
    return {k: v for k, v in svc.remote.view().items() if k != "qr"}


TOOLS = [
    Tool("deck_talk", "Read a deck as the presenter sees it: notes, seconds per slide, short version, prepared questions. Charla.\n"
         "basis says where the seconds come from: rehearsed, notes or guess. Sinónimos: notas y tiempos, qué digo en cada diapositiva.",
         DeckArgs, ann(True, False, True), lambda svc, a: talk(svc, a.deck_id), capped=False),
    Tool("deck_short_version", "The short version of a talk, ready before anybody asks: fewer slides, same text. Versión corta.\n"
         "get reads it with the reason each slide stays or goes; set changes the time, the slides held or dropped and what to say after a jump;\n"
         "fit answers what fits in the seconds left from a slide on; reset goes back to the automatic one.\n"
         "Sinónimos: me dan la mitad de tiempo, acortar la charla, qué me salto.",
         short_version.ShortArgs, ann(False, False, True), short_version.run),
    Tool("deck_preflight", "Check a talk before leaving: play every slide of its package offline in a browser. Comprobar antes de salir.\n"
         "Looks at pictures, video and sound that do not play, 3D figures, fonts missing here, small text, links, figures without a source,\n"
         "anything asked of the network and the time against the limit. level stop: the audience would notice; look: depends on the room.\n"
         "run=false gives the last result. Takes about 20 seconds. Sinónimos: que nada falle, revisar vídeos y fuentes, probar sin internet.",
         preflight.PreflightArgs, ann(False, False, True), preflight.run),
    Tool("deck_package", "Make one file with the whole talk that opens in any computer's browser, offline. Paquete para llevar.\n"
         "It carries the presenter's page with the notes, the clock, the short version and the questions, and opens the audience's window.\n"
         "With heavy video, or with spare pdf/pptx copies, it is a zip. Returns the path and the download URL. For a file without notes use deck_export html.\n"
         "Sinónimos: llevar en un pendrive, presentar en otro ordenador, sin instalar nada.",
         PackageArgs, ann(False, False, False), lambda svc, a: export_show.create(svc, a.deck_id, a.spare)),
    Tool("deck_phone_remote", "Open or close the phone remote of a live talk: notes, clock, next slide and pointer. Móvil como mando.\n"
         "Needs a live session (deck_live_start). Returns the address for the phone, on the same network; it closes with the talk.\n"
         "Sinónimos: pasar diapositivas con el móvil, control remoto.",
         PhoneArgs, ann(False, False, True), _phone),
]
