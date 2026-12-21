"""Small pictures of a presentation's slides, for looking at it from outside the editor.

The slides are drawn once per state of the deck in the background (the same browser as the PDF export) and kept under
``<data>/slide-images/<deck>/<signature>/``. A caller waits a moment for them and goes on without them when they are not
ready or no browser is installed; the next one finds them done.
"""

from __future__ import annotations

import logging
import shutil
import tempfile
import threading
from pathlib import Path
from typing import Any

from .util import sha256_hex

MAX_SLIDES = 24
WIDTH = 640
_jobs: dict[Path, threading.Event] = {}
_lock = threading.Lock()
_one_browser = threading.Semaphore(1)
log = logging.getLogger("cicero.slide_images")


def _document(svc: Any, deck_id: str) -> tuple[dict[str, Any], str]:
    from . import decks
    from .advanced import static_deck
    from .render import render_document

    deck = decks.deck_view(svc, deck_id)
    deck["slides"] = deck["slides"][:MAX_SLIDES]
    deck = static_deck(svc, deck)
    return deck, render_document(deck, assets=svc.assets_lookup(), inline=False, mode="stacked")[0]


def _draw(svc: Any, deck: dict[str, Any], folder: Path, ready: threading.Event) -> None:
    from PIL import Image

    try:
        with _one_browser, tempfile.TemporaryDirectory(prefix="cicero-slides-") as tmp:
            measure = svc._visual_measure_fn
            if measure is None:
                from .visual_review import measure
            rows = measure(deck, assets=svc.assets_lookup(), png_dir=Path(tmp))
            made = Path(tmp) / "small"
            made.mkdir()
            for number, row in enumerate(rows, 1):
                with Image.open(row["png"]) as picture:
                    picture = picture.convert("RGB")
                    picture.thumbnail((WIDTH, WIDTH))
                    picture.save(made / f"{number:02d}.jpg", quality=82)
            folder.parent.mkdir(parents=True, exist_ok=True)
            for old in folder.parent.iterdir():
                shutil.rmtree(old, ignore_errors=True)
            shutil.move(str(made), str(folder))
    except Exception as error:  # noqa: BLE001 - without pictures the outline is shown
        log.info("no pictures of deck %s: %s", deck["id"], error)
    finally:
        with _lock:
            _jobs.pop(folder, None)
        ready.set()


def pictures(svc: Any, deck_id: str, *, wait_s: float = 8.0) -> list[Path]:
    """The pictures of the first slides, in order; ``[]`` when they are not ready within ``wait_s``."""
    deck, document = _document(svc, deck_id)
    if not deck["slides"]:
        return []
    folder = svc.config.data_dir / "slide-images" / deck_id / sha256_hex(document)[:20]
    if not folder.is_dir():
        with _lock:
            ready = _jobs.get(folder)
            if ready is None:
                ready = _jobs[folder] = threading.Event()
                threading.Thread(target=_draw, args=(svc, deck, folder, ready), name=f"slides-{deck_id}", daemon=True).start()
        ready.wait(wait_s)
    return sorted(folder.glob("*.jpg")) if folder.is_dir() else []


def forget(svc: Any, deck_id: str) -> None:
    shutil.rmtree(svc.config.data_dir / "slide-images" / deck_id, ignore_errors=True)
