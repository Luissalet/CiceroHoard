"""Where the figures of a tabular source live: the app, the saved version and the exact cells."""

from __future__ import annotations

from urllib.parse import quote

from . import datasets
from .check import all_number_values
from .util import jload


def rows_text(source):
    """The text a figure may be looked up in. A dataset counts by its cells, never by the version or the fingerprint in its origin."""
    if source.get("kind") != "dataset":
        return source["text"]
    data = jload(source["text"], {})
    lines = [data.get("columns") or [], *(data.get("rows") or [])]
    return "\n".join(" | ".join("" if value is None else str(value) for value in line) for line in lines)


def cells(data):
    """{number: [{row, column}]} for every numeric cell of a snapshot. ``row`` is the label in the first column."""
    found = {}
    columns = data.get("columns") or []
    for number, values in enumerate(data.get("rows") or [], start=1):
        for column, value in zip(columns, values):
            parsed = datasets.numeric(value, data.get("number_format", "auto"))
            variants = {round(parsed, 6)} if parsed is not None else all_number_values([value]) if isinstance(value, str) else ()
            for variant in variants:
                found.setdefault(variant, []).append({"row": "" if values[0] is None else str(values[0]), "row_number": number, "column": column})
    return found


def _root(svc, deck_id, source_id):
    seen = set()
    origin, steps = {}, []
    while source_id is not None and source_id not in seen:
        seen.add(source_id)
        row = svc.db.one("SELECT text FROM sources WHERE id = ? AND deck_id = ? AND kind = 'dataset'", (source_id, deck_id))
        if row is None:
            break
        origin = jload(row["text"], {}).get("origin") or {}
        if origin.get("derived_from") is None:
            break
        steps.append(origin.get("transformation") or {})
        source_id = origin["derived_from"]
    return origin, steps


def describe(svc, deck_id, source_id):
    """The place the rows can be opened at. ``address`` opens the saved version of the table; ``chart_address`` its chart."""
    origin, steps = _root(svc, deck_id, source_id)
    found = {"source_id": source_id, "derived": bool(steps)}
    if origin.get("connector") == "nightingale":
        uri = origin.get("uri") or origin.get("ref") or ""
        if "/dataset/" not in uri:
            uri = "hoard://nightingale/dataset/" + quote(str(origin.get("dataset") or ""), safe="")
        revision = origin.get("revision")
        chart = (origin.get("chart") or {}).get("id")
        found.update(app="nightingale", title=origin.get("dataset") or "", version=origin.get("version"), revision=revision,
                     created_at=origin.get("version_created_at"), query=origin.get("query"),
                     address=f"{uri}#revision:{revision}" if revision else uri,
                     chart_address=f"hoard://nightingale/chart/{chart}" if chart is not None else None)
    else:
        place = origin.get("path") or origin.get("url") or origin.get("filename") or origin.get("spreadsheet_id") or ""
        found.update(app=origin.get("connector") or "file", title=str(place), address=None)
    return {name: value for name, value in found.items() if value is not None}
