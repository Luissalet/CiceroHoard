"""Create editable slide drafts from a Markdown outline."""

import re
from itertools import groupby, zip_longest

from . import decks
from .errors import CiceroError
from .models import DeckCreate, MAX_BLOCKS, MAX_ITEM_CHARS, MAX_ITEMS, MAX_SLIDES, MAX_TEXT_CHARS

_TOKENS = re.compile(
    r"(?ms)(^\x60\x60\x60[^\n]*\n.*?^\x60\x60\x60[ \t]*$|<!--\s*(?i:notes|notas)\s*:.*?-->|^#[ \t]+[^\n]+|^[ \t]*---[ \t]*$)"
)
_SUBTITLE = re.compile(r"^##[ \t]+([^\n]+)\n?")
_BULLET = re.compile(r"^\s*(?:[-*+]|\d+[.)])[ \t]+(.+)$")


def _sections(markdown):
    title = ""
    body = []
    notes = []
    for index, part in enumerate(_TOKENS.split(markdown) + ["---"]):
        if index % 2 == 0 or part.startswith("\x60\x60\x60"):
            body.append(part)
        elif part.startswith("<!--"):
            notes.append(part.split(":", 1)[1][:-3].strip().replace("&gt;", ">"))
        else:
            text = "".join(body).strip()
            if title or text or notes:
                yield title, text, "\n\n".join(notes)
            title = part[1:].strip() if part.startswith("#") else ""
            body, notes = [], []


def _blocks(text):
    lines = []
    fenced = False
    for line in text.splitlines():
        if line.startswith("\x60\x60\x60"):
            fenced = not fenced
        match = None if fenced else _BULLET.match(line)
        if match and len(match[1]) <= MAX_ITEM_CHARS:
            lines.append(("bullets", match[1]))
        else:
            lines.append(("text", line))
    for kind, group in groupby(lines, key=lambda line: line[0]):
        values = [value for _, value in group]
        if kind == "bullets":
            for start in range(0, len(values), MAX_ITEMS):
                yield {"type": "bullets", "items": values[start:start + MAX_ITEMS]}
        else:
            paragraph = "\n".join(values).strip()
            for start in range(0, len(paragraph), MAX_TEXT_CHARS):
                yield {"type": "text", "text": paragraph[start:start + MAX_TEXT_CHARS]}


def create(svc, markdown, title="", language=None):
    language = language or svc.default_language()
    slides = []
    fallback = "Diapositiva" if language == "es" else "Slide"
    for number, (heading, text, notes) in enumerate(_sections(markdown.replace("\r\n", "\n")), start=1):
        subtitle = _SUBTITLE.match(text)
        if subtitle:
            text = text[subtitle.end():].lstrip()
        name = heading or f"{fallback} {number}"
        blocks = list(_blocks(text))
        block_groups = [blocks[start:start + MAX_BLOCKS] for start in range(0, len(blocks), MAX_BLOCKS)] or [[]]
        note_groups = [notes[start:start + 6000] for start in range(0, len(notes), 6000)]
        for index, (chunk, note) in enumerate(zip_longest(block_groups, note_groups)):
            suffix = f" ({index + 1})" if index else ""
            slides.append({
                "title": name[:200 - len(suffix)] + suffix,
                "subtitle": subtitle[1].strip()[:300] if subtitle and not index else None,
                "notes": note or "",
                "blocks": chunk or [],
            })
    if not slides:
        raise CiceroError("Paste the Markdown for at least one slide.", code="markdown_empty")
    draft = DeckCreate(title=(title.strip() or slides[0]["title"])[:200], language=language,
                       slide_count=max(3, min(len(slides), MAX_SLIDES)))
    with svc.db.transaction():
        deck_id = decks.create_deck(svc, draft, announce=False)["id"]
        result = decks.add_slide_batch(svc, deck_id, "markdown-import", slides)
    decks.emit_created(svc, deck_id, draft.title)
    return {"deck_id": deck_id, "slide_ids": result["receipt"]["slide_ids"], "title": draft.title}
