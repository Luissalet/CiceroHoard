"""Compare explicit title claims to endpoints of a linked chronological series."""

import re
from datetime import date

from . import datasets
from .errors import CiceroError, NotFound
from .util import jload


_CLAIMS = {
    "up": (r"suben?|subió|subieron|crecen?|creció|crecieron|aumentan?|aumentó|aumentaron|en aumento|"
           r"han? (?:subido|crecido|aumentado)|rises?|rose|grew|grows?|increases?|increased"),
    "down": (r"bajan?|bajó|bajaron|caen?|cayó|cayeron|descienden?|descendió|descendieron|disminuyen?|"
             r"disminuyó|disminuyeron|en descenso|han? (?:caído|bajado|descendido|disminuido)|"
             r"falls?|fell|drops?|dropped|declines?|declined|decreases?|decreased"),
    "flat": r"sin cambio neto|unchanged",
}
_MONTHS = {
    name: number
    for names in ("ENERO FEBRERO MARZO ABRIL MAYO JUNIO JULIO AGOSTO SEPTIEMBRE OCTUBRE NOVIEMBRE DICIEMBRE",
                  "JANUARY FEBRUARY MARCH APRIL MAY JUNE JULY AUGUST SEPTEMBER OCTOBER NOVEMBER DECEMBER")
    for number, name in enumerate(names.split(), start=1)
}


def _period(label):
    text = label.strip().upper()
    if text in _MONTHS:
        return "month_only", _MONTHS[text]
    if re.fullmatch(r"[1-9]\d{3}", text):
        return "year", int(text)
    if match := re.fullmatch(r"([1-9]\d{3})-(0[1-9]|1[0-2])", text):
        return "month", tuple(map(int, match.groups()))
    if match := re.fullmatch(r"(?:([1-9]\d{3})[- ]?)?[QT]([1-4])(?:[- ]?([1-9]\d{3}))?", text):
        before, quarter, after = match.groups()
        if not (before and after):
            return ("quarter" if before or after else "quarter_only"), (int(before or after or 0), int(quarter))
    text = text.removesuffix("T00:00:00")
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}", text):
        try:
            return "day", date.fromisoformat(text)
        except ValueError:
            pass
    return None


def _claim(title, name, interval):
    # Match the entire assertion, including its subject. Do not infer the meaning
    # of negations, targets, questions or claims about a different time range.
    subject = rf"(?:(?:el|la|los|las|the) )?{re.escape(name.strip())}"
    title = title.strip().removesuffix(".").removesuffix(interval)
    for direction, verbs in _CLAIMS.items():
        if re.fullmatch(rf"{subject} (?:{verbs})(?: (?:(?:un|by) )?\d+(?:[.,]\d+)? ?%)?", title, re.I):
            return direction
    return None


def _endpoints(block, name, source_id, offset):
    categories = block["categories"]
    periods = [_period(label) for label in categories]
    if len(periods) < 2 or None in periods or len({period[0] for period in periods}) != 1:
        return None
    if any(left >= right for left, right in zip(periods, periods[1:])):
        return None
    values = next(series["values"] for series in block["series"] if series["name"] == name)
    start, end = values[0], values[-1]
    if start is None or end is None:
        return None
    return {
        "source_id": source_id,
        "direction": "up" if end > start else "down" if end < start else "flat",
        "first": {"row": offset + 1, "category": categories[0], "value": start},
        "last": {"row": offset + len(values), "category": categories[-1], "value": end},
    }


def _previous(svc, deck_id, definition, name):
    source_id = definition.get("previous_source_id")
    if not source_id:
        return None
    mapping = definition["mapping"]
    try:
        old = datasets.visual(svc, datasets.VisualArgs(deck_id=deck_id, source_id=source_id, **mapping))
    except (CiceroError, NotFound):  # A previous source can be removed from the deck.
        return None
    return _endpoints(old["block"], name, source_id, mapping.get("offset", 0))


def title_trend(svc, deck_id, slide, language):
    candidates = []
    for position, block in enumerate(slide["blocks"], start=1):
        if block["type"] != "chart" or block.get("chart") not in {"line", "area", "bar", "bar_horizontal"} or block.get("states"):
            continue
        categories = block["categories"]
        if len(categories) < 2:
            continue
        interval = f" ({categories[0]} – {categories[-1]})"
        for series in block["series"]:
            name = series["name"]
            if name.strip() and (claim := _claim(slide["title"], name, interval)):
                candidates.append((position, block, name, claim, interval))
    if len(candidates) != 1:
        return None
    position, block, name, claim, interval = candidates[0]
    binding = svc.db.one(
        "SELECT b.definition, b.last_block FROM data_bindings b JOIN data_links l ON l.id=b.link_id "
        "WHERE l.deck_id=? AND b.slide_id=? AND b.block_id=? AND b.error='' AND l.error=''",
        (deck_id, slide["id"], block.get("id")),
    )
    if not binding:
        return None
    last = jload(binding["last_block"], {})
    if any(block.get(key) != last.get(key) for key in ("chart", "categories", "series", "unit")):
        return None
    definition = jload(binding["definition"], {})
    mapping = definition["mapping"]
    source_id = definition["source_ids"][0]
    if source_id not in slide["sources"] or mapping.get("x_column"):
        return None
    current = _endpoints(block, name, source_id, mapping.get("offset", 0))
    if current is None:
        return None
    previous = _previous(svc, deck_id, definition, name)
    same_range = previous and all(previous[key]["category"] == current[key]["category"] for key in ("first", "last"))
    direction = current["direction"]
    verb = ({"up": "rose", "down": "fell", "flat": "unchanged"} if language == "en"
            else {"up": "en aumento", "down": "en descenso", "flat": "sin cambio neto"})[direction]
    return {
        "position": position, "block_id": block["id"], "series": name, "unit": block.get("unit") or "",
        "category_column": mapping["category_column"], "claimed": claim, "current": current, "previous": previous,
        "previous_revision": definition.get("previous_revision") if previous else None,
        "reversed": bool(same_range and {previous["direction"], direction} == {"up", "down"}),
        "conflict": direction != claim,
        "suggested_title": f"{name} {verb}{interval}" if direction != claim else None,
    }
