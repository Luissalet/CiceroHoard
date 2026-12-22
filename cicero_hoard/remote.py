"""The phone as the remote of a talk: notes, the next slide, the clock and a finger that points.

Cicero only answers inside this computer. While the person wants the phone, a second port opens in the network they
share with it; it serves the pages of that one talk, under an address that changes every time, and closes with it.
"""

from __future__ import annotations

import json
import logging
import mimetypes
import queue
import secrets
import socket
from http.server import BaseHTTPRequestHandler
from pathlib import Path
from typing import Any, Optional
from urllib.parse import parse_qs, urlsplit

from pydantic import ValidationError

from . import presentation
from .errors import CiceroError
from .hoard_link import codes, phone
from .hoard_link.agentkit import AppError, format_issues

log = logging.getLogger("cicero.remote")
MAX_BODY = 400_000


def addresses() -> list[str]:
    """The ways another device may reach this computer, the likely one first."""
    found = [phone.home_address()]
    try:
        found += socket.gethostbyname_ex(socket.gethostname())[2]
    except OSError:
        pass
    return [a for a in dict.fromkeys(found) if a and phone.is_home_peer(a) and not a.startswith("127.")]


class Remote:
    def __init__(self, svc: Any, *, host: str = "0.0.0.0"):
        self.svc = svc
        self.host = host
        self.deck_id = ""
        self.code = ""
        self.address = ""
        self.connected = 0
        self.error = ""
        self._listener: Optional[phone.HomeListener] = None

    @property
    def on(self) -> bool:
        return self._listener is not None and self._listener.running

    def open(self, deck_id: str, address: str = "") -> dict[str, Any]:
        self.svc.presentations.require(deck_id)
        if self.on and self.deck_id != deck_id:
            self.close()
        if not self.on:
            self.code, self.deck_id, self.connected = secrets.token_hex(3), deck_id, 0
            self._listener = phone.HomeListener(_handler(self), host=self.host)
            first = (self.svc.config.port or 5194) + 1000
            if not any(self._listener.start(port) for port in (first, first + 1, first + 2, 0)):
                self.error = self._listener.error
                self._listener = None
                raise CiceroError(f"The port for the phone could not be opened: {self.error}", code="phone_unavailable")
        known = addresses()
        self.address = address if address in known else self.address if self.address in known else known[0] if known else ""
        return self.view()

    def close(self) -> dict[str, Any]:
        listener, self._listener = self._listener, None
        if listener is not None:
            listener.stop()
        self.deck_id = self.code = ""
        self.connected = 0
        return {"on": False}

    def view(self) -> dict[str, Any]:
        if not self.on:
            return {"on": False}
        host = self.address or socket.gethostname()
        url = f"http://{host}:{self._listener.port}/{self.code}"
        return {"on": True, "url": url, "address": self.address, "addresses": addresses(), "seen": self.connected, "deck_id": self.deck_id,
                "qr": codes.svg(codes.qr_matrix(url), title=url)}

    def count(self, change: int) -> None:
        self.connected = max(0, self.connected + change)
        sessions = self.svc.presentations
        with sessions.lock:
            room = sessions.rooms.get(self.deck_id)
            if room is not None:
                sessions.tell(room, {"type": "phone", "connected": self.connected})


def page(lang: str) -> str:
    folder = presentation.RUNTIME
    script = (folder / "show-remote.js").read_text(encoding="utf-8").replace("</", "<\\/")
    style = (folder / "show.css").read_text(encoding="utf-8")
    title = "Mando" if lang == "es" else "Remote"
    return (f'<!doctype html><html lang="{lang}"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">'
            f'<meta name="mobile-web-app-capable" content="yes"><meta name="apple-mobile-web-app-capable" content="yes"><meta name="theme-color" content="#212120">'
            f'<title>{title}</title><style>{style}</style></head><body class="h"><div id="remote"></div><script>{script}</script></body></html>')


def _handler(remote: Remote) -> type[BaseHTTPRequestHandler]:
    svc = remote.svc

    class Handler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"
        server_version = "Cicero"
        timeout = 60

        def log_message(self, *args: Any) -> None:
            pass

        def send(self, body: bytes, mime: str, status: int = 200) -> None:
            self.send_response(status)
            self.send_header("Content-Type", mime)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            if self.command != "HEAD":
                self.wfile.write(body)

        def answer(self, data: Any, status: int = 200) -> None:
            self.send(json.dumps(data, ensure_ascii=False).encode("utf-8"), "application/json", status)

        def route(self) -> tuple[str, dict[str, list[str]]] | None:
            url = urlsplit(self.path)
            head, _, rest = url.path.strip("/").partition("/")
            if not remote.on or not secrets.compare_digest(head, remote.code):
                self.answer({"error": "This remote is closed. Open it again on the computer."}, 404)
                return None
            return rest, parse_qs(url.query)

        def do_GET(self) -> None:  # noqa: N802
            found = self.route()
            if found is None:
                return
            rest = found[0]
            try:
                if rest == "":
                    if not self.path.split("?")[0].endswith("/"):
                        self.send_response(302)
                        self.send_header("Location", f"/{remote.code}/")
                        self.send_header("Content-Length", "0")
                        self.end_headers()
                        return
                    from . import decks
                    self.send(page(decks._deck_row(svc, remote.deck_id)["language"]).encode("utf-8"), "text/html; charset=utf-8")
                elif rest == "talk.json":
                    from .talk import talk
                    self.answer({**talk(svc, remote.deck_id), "state": presentation.sessions_copy(svc, remote.deck_id)})
                elif rest == "slides.html":
                    self.send(svc.preview_html(remote.deck_id).replace("/api/assets/", f"/{remote.code}/asset/").encode("utf-8"), "text/html; charset=utf-8")
                elif rest.startswith("asset/"):
                    self.asset(rest.removeprefix("asset/"))
                elif rest == "events":
                    self.events()
                else:
                    self.answer({"error": "Not found."}, 404)
            except AppError as error:
                self.answer({"error": str(error)}, getattr(error, "status", 400))
            except (BrokenPipeError, ConnectionError, TimeoutError):
                self.close_connection = True

        do_HEAD = do_GET

        def asset(self, asset_id: str) -> None:
            info = svc.assets_lookup()(asset_id)
            if not info or info.get("deck_id") != remote.deck_id or not info.get("path") or not Path(info["path"]).is_file():
                self.answer({"error": "Not found."}, 404)
                return
            self.send(Path(info["path"]).read_bytes(), info.get("mime") or mimetypes.guess_type(info["path"])[0] or "application/octet-stream")

        def events(self) -> None:
            waiting: queue.Queue = queue.Queue(maxsize=300)

            def put(message: dict[str, Any]) -> None:
                try:
                    waiting.put_nowait(message)
                except queue.Full:
                    pass

            sessions = svc.presentations
            session = sessions.require(remote.deck_id)["session_id"]
            stop = sessions.listen(remote.deck_id, session, put)
            remote.count(1)
            self.close_connection = True
            try:
                self.send_response(200)
                self.send_header("Content-Type", "text/event-stream")
                self.send_header("Cache-Control", "no-store")
                self.end_headers()
                message: dict[str, Any] | None = {"type": "state", "state": presentation.sessions_copy(svc, remote.deck_id)}
                while remote.on:
                    self.wfile.write(b": \n\n" if message is None else b"data: " + json.dumps(message, ensure_ascii=False).encode("utf-8") + b"\n\n")
                    self.wfile.flush()
                    if message and message["type"] == "replaced":
                        break
                    try:
                        message = waiting.get(timeout=5)
                    except queue.Empty:
                        message = None
            finally:
                stop()
                remote.count(-1)

        def do_POST(self) -> None:  # noqa: N802
            size = int(self.headers.get("Content-Length") or 0)
            body = self.rfile.read(size) if 0 < size <= MAX_BODY else b"{}"
            found = self.route()
            if found is None:
                return
            try:
                data = json.loads(body or b"{}")
                room = svc.presentations.require(remote.deck_id)
                if found[0] == "control":
                    self.answer(presentation.control(svc, presentation.ControlArgs(**{**data, "deck_id": remote.deck_id})))
                elif found[0] == "media":
                    self.answer(presentation.media_control(svc, presentation.MediaControlArgs(**{**data, "deck_id": remote.deck_id})))
                elif found[0] == "pointer":
                    presentation.point(svc, remote.deck_id, room["session_id"], presentation.PointerArgs(**data))
                    self.answer({"ok": True})
                else:
                    self.answer({"error": "Not found."}, 404)
            except ValidationError as error:
                self.answer({"error": format_issues(error)}, 400)
            except AppError as error:
                self.answer({"error": str(error)}, getattr(error, "status", 400))
            except (ValueError, TypeError):
                self.answer({"error": "Send JSON."}, 400)
            except (BrokenPipeError, ConnectionError, TimeoutError):
                self.close_connection = True

    return Handler
