"""Create editable slide drafts from Markdown: an outline written as slides (a ``#`` for each one, or ``---`` between them), or a
document (one title and its ``##`` sections: minutes, a report, an article), which is laid out as a presentation."""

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


# ---------------------------------------------------------------- a document
_HEADING = re.compile(r"^(#{1,6})[ \t]+(.+?)[ \t]*#*$|^\*\*([^*]{2,80})\*\*:?[ \t]*$")
_ROW = re.compile(r"^\s*\|(.+)\|\s*$")
_RULE = re.compile(r"^\s*\|?[\s:|-]+\|[\s:|-]*$")
POINTS, LONG_POINT, LONG_TEXT, ROWS = 6, 150, 260, 7
_BARE = re.compile(r"[*_`]+|^\s*>\s?")


def _plain(text):
    return re.sub(r"\s+", " ", _BARE.sub("", re.sub(r"!?\[([^\]]*)\]\([^)]*\)", r"\1", text))).strip()


def _document(markdown):
    """``(title, lines before the first section, [(heading, lines)])`` of a text with sections, or None when it is written as slides."""
    title, before, sections, fenced = "", [], [], False
    for line in markdown.split("\n"):
        if line.lstrip().startswith("\x60\x60\x60"):
            fenced = not fenced
        found = None if fenced else _HEADING.match(line)
        if not fenced and re.fullmatch(r"[ \t]*---[ \t]*", line) and (title or before or sections):
            return None
        if found and found[1] == "#":
            if title or before and any(x.strip() for x in before) or sections:
                return None
            title = _plain(found[2])
        elif found and (found[3] or len(found[1]) == 2):
            sections.append((_plain(found[2] or found[3]), []))
        else:
            (sections[-1][1] if sections else before).append(line)
    return (title, before, sections) if len(sections) >= 2 else None


def _parts(lines):
    """The lines of a section as ``("points", [..])``, ``("table", headers, rows)``, ``("quote", text)``, ``("code", text)`` and ``("text", paragraph)``."""
    out, i = [], 0
    while i < len(lines):
        line = lines[i]
        if not line.strip():
            i += 1
        elif line.lstrip().startswith("\x60\x60\x60"):
            end = next((k for k in range(i + 1, len(lines)) if lines[k].lstrip().startswith("\x60\x60\x60")), len(lines))
            out.append(("code", "\n".join(lines[i:end + 1])))
            i = end + 1
        elif _ROW.match(line) and i + 1 < len(lines) and _RULE.match(lines[i + 1]):
            rows = []
            while i < len(lines) and _ROW.match(lines[i]):
                rows.append([_plain(c) for c in _ROW.match(lines[i])[1].split("|")])
                i += 1
            wide = len(rows[0])
            out.append(("table", rows[0], [(r + [""] * wide)[:wide] for r in rows[2:]]))
        elif _BULLET.match(line):
            points = []
            while i < len(lines) and (_BULLET.match(lines[i]) or points and lines[i].startswith((" ", "\t")) and lines[i].strip()):
                found = _BULLET.match(lines[i])
                if found and not lines[i].startswith(("  ", "\t")):
                    points.append(re.sub(r"^\[[ xX]\]\s*", "", found[1]))
                else:                                                              # what hangs from a point is told, not shown
                    points[-1:] = [f"{points[-1] if points else ''}\n{_plain((found[1] if found else lines[i]))}".strip()]
                i += 1
            out.append(("points", points))
        elif line.lstrip().startswith(">"):
            said = []
            while i < len(lines) and lines[i].lstrip().startswith(">"):
                said.append(_plain(lines[i]))
                i += 1
            out.append(("quote", " ".join(said)))
        else:
            words = []
            while i < len(lines) and lines[i].strip() and not _BULLET.match(lines[i]) and not _ROW.match(lines[i]) and not lines[i].lstrip().startswith((">", "\x60\x60\x60")):
                words.append(lines[i].strip())
                i += 1
            text = " ".join(words)
            out.append(("aside" if re.fullmatch(r"_[^_].*_|\*[^*].*\*", text) else "text", _plain(text)))
    return out


def _chunks(text, size=6000):
    """The text in pieces of ``size`` at most, cut at a paragraph, a sentence or a space."""
    out = []
    while len(text) > size:
        at = next((k + len(mark) for mark in ("\n\n", ". ", " ") if (k := text.rfind(mark, size // 2, size - 2)) > 0), size)
        out.append(text[:at].strip())
        text = text[at:].strip()
    return [*out, text] if text or not out else out


def _short(sentence):
    return sentence if len(sentence) <= LONG_POINT else sentence[:LONG_POINT].rsplit(" ", 1)[0].rstrip(",;:") + "…"


def _split(text):
    return [s.strip() for s in re.split(r"(?<=[.!?…])\s+(?=[«“\"¿¡A-ZÁÉÍÓÚÑ0-9])", text) if s.strip()]


def _from_document(title, before, sections, asked, language):
    """A cover and as many slides as each section needs: few points on each, its tables as tables, and what does not fit in the notes."""
    more = lambda n: f" ({n})" if n > 1 else ""  # noqa: E731
    opening = _parts(before)
    line = next((p[1] for p in opening if p[0] == "text" and len(p[1]) <= 160), "")
    told = [p[1] for p in opening if p[0] in ("text", "aside", "quote") and p[1] != line] + [f"- {x}" for p in opening if p[0] == "points" for x in p[1]]
    slides = [{"title": (asked or title or sections[0][0])[:200], "subtitle": line[:300] or None, "layout": "title", "notes": "\n".join(told)[:6000], "blocks": []}]
    for heading, lines in sections:
        shown, notes = [], []                                       # shown: the blocks of each of its slides
        room = 0
        for kind, *value in _parts(lines):
            if kind == "aside":
                notes.append(value[0])
                continue
            if kind == "text" and len(value[0]) > LONG_TEXT:          # a long paragraph is said; its sentences are the points
                notes.append(value[0])
                sentences = [_short(s) for s in _split(value[0])]
                kind, value = "points", [sentences[:POINTS * 2]]
            if kind == "points":
                points = []
                for x in value[0]:
                    head, _, hangs = x.partition("\n")
                    points.append(_plain(head).replace(" · ", ", ")[:MAX_ITEM_CHARS])
                    if hangs:
                        notes.append(f"{_plain(head)}: {hangs}")
                for start in range(0, len(points), POINTS):
                    block = {"type": "bullets", "items": points[start:start + POINTS]}
                    if shown and room + len(block["items"]) <= POINTS and not any(b["type"] == "table" for b in shown[-1]):
                        shown[-1].append(block)
                        room += len(block["items"])
                    else:
                        shown.append([block])
                        room = len(block["items"])
            elif kind == "table" and 1 <= len(value[0]) <= 10 and value[1]:
                kept = [k for k in range(len(value[0])) if any(r[k] for r in value[1])]        # a column with nothing in it says nothing
                heads, rows = [value[0][k][:240] for k in kept], [[r[k][:240] for k in kept] for r in value[1]]
                shown += [[{"type": "table", "headers": heads, "rows": rows[start:start + ROWS]}] for start in range(0, len(rows), ROWS)]
                room = POINTS
            elif kind == "quote":
                if len(value[0]) > 600:
                    notes.append(value[0])
                shown.append([{"type": "quote", "text": value[0][:600]}])
                room = POINTS
            elif kind in ("text", "code"):
                if len(value[0]) > MAX_TEXT_CHARS:
                    notes.append(value[0])
                block = {"type": "text", "text": value[0][:MAX_TEXT_CHARS]}
                if shown and room + 2 <= POINTS and not any(b["type"] in ("table", "quote") for b in shown[-1]):
                    shown[-1].append(block)
                    room += 2
                else:
                    shown.append([block])
                    room = 2
        if not shown and not notes:
            continue
        shown = shown or [[]]
        spoken = _chunks("\n\n".join(notes))
        while len(shown) < len(spoken):                              # a long section goes on in as many slides as what is said needs
            told = spoken[len(shown)]
            shown.append([{"type": "bullets", "items": [_short(s)[:MAX_ITEM_CHARS] for s in _split(told)[:POINTS] or [told]]}])
        for n, blocks in enumerate(shown, 1):
            only = {b["type"] for b in blocks}
            slides.append({"title": heading[:190] + more(n), "subtitle": None, "layout": "table" if only == {"table"} else "quote" if only == {"quote"} else "bullets",
                           "notes": spoken[n - 1] if n <= len(spoken) else "", "blocks": blocks})
    return slides


def create(svc, markdown, title="", language=None):
    language = language or svc.default_language()
    markdown = markdown.replace("\r\n", "\n")
    document = _document(markdown)
    slides = _from_document(*document, title.strip(), language) if document else []
    left_out = list(dict.fromkeys(re.sub(r" \(\d+\)$", "", slide["title"]) for slide in slides[MAX_SLIDES:]))
    slides = slides[:MAX_SLIDES]
    fallback = "Diapositiva" if language == "es" else "Slide"
    for number, (heading, text, notes) in enumerate(() if document else _sections(markdown), start=1):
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
    return {"deck_id": deck_id, "slide_ids": result["receipt"]["slide_ids"], "title": draft.title,
            **({"left_out": left_out, "limit": MAX_SLIDES} if left_out else {})}
