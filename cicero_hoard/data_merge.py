"""Bring the figures a table gives today into a visual that a person may have edited.

Three blocks meet: ``base``, what the table gave last time; ``mine``, what the slide shows now; and ``theirs``, what the
table gives today. Rows are matched by their label and columns by their name, so a value somebody typed, a renamed
category, a hidden row or a hand-made order stay, and every other figure takes the value of the table. When the same
cell changed on both sides the person's value stays and the edit is reported as a clash.
"""

from __future__ import annotations

from copy import deepcopy

CHART_FIELDS = ("values", "x_values", "lower", "upper", "sizes")
CONTENT = {"chart": ("categories", "series"), "table": ("headers", "rows"), "metrics": ("items",)}
#: what the recipe of a link writes besides the figures; everything else on the block belongs to the slide
OWNED = ("chart", "title", "unit")


class Unmergeable(ValueError):
    """The block on the slide is no longer the kind of visual the link writes."""


def _keys(labels):
    """Labels as unique keys: the second «Norte» is not the first one."""
    seen, keys = {}, []
    for label in labels:
        seen[label] = seen.get(label, 0) + 1
        keys.append((label, seen[label]))
    return keys


class Grid:
    """A visual as rows, columns and cells. A cell is a small dict: ``{"values": 12}``, ``{"text": "12"}``..."""

    def __init__(self, block):
        kind = block["type"]
        self.extras = {}
        self.cells = {}
        if kind == "chart":
            series = block.get("series") or []
            self.rows = _keys(block.get("categories") or [])
            self.columns = _keys([item.get("name") or "" for item in series])
            for key, item in zip(self.columns, series):
                self.extras[key] = {name: value for name, value in item.items() if name not in (*CHART_FIELDS, "name")}
                for field in CHART_FIELDS:
                    for row, value in zip(self.rows, item.get(field) or []):
                        self.cells.setdefault((row, key), {})[field] = value
        elif kind == "table":
            self.rows = _keys([row[0] for row in block["rows"]])
            self.columns = _keys(block["headers"][1:])
            self.corner = block["headers"][0]
            for row, values in zip(self.rows, block["rows"]):
                for column, value in zip(self.columns, values[1:]):
                    self.cells[row, column] = {"text": value}
        elif kind == "metrics":
            self.rows = _keys([item["label"] for item in block["items"]])
            self.columns = [("", 1)]
            for row, item in zip(self.rows, block["items"]):
                self.extras[row] = {name: value for name, value in item.items() if name not in ("label", "value", "detail")}
                self.cells[row, ("", 1)] = {name: item[name] for name in ("value", "detail") if item.get(name) is not None}
        else:
            raise Unmergeable(kind)


def _renames(base, mine):
    """Labels rewritten by hand, position by position: {key of the table: key on the slide}."""
    if len(base) != len(mine):
        return {}
    return {old: new for old, new in zip(base, mine) if old != new and old not in mine and new not in base}


def _order(base, mine, theirs):
    """The keys of the table with the person's removals, additions and order on top."""
    removed = [key for key in base if key not in mine]
    kept = [key for key in theirs if key not in removed]
    shared = [key for key in base if key in mine and key in kept]
    by_hand = [key for key in mine if key in base and key in kept]
    order = by_hand + [key for key in kept if key not in by_hand] if by_hand != shared else kept
    return (order + [key for key in mine if key not in base and key not in order],
            [key for key in removed if key in theirs])


def _merge_cell(base, mine, theirs, report):
    if mine is None:
        return dict(theirs or {})
    if theirs is None:
        return dict(mine)
    cell = {}
    for field in dict.fromkeys((*theirs, *mine)):
        old, now, new = (side.get(field) if side else None for side in (base, mine, theirs))
        untouched = base is not None and now == old
        value = new if untouched else now
        if value is not None or field in theirs:
            cell[field] = value
        if not untouched and now != new:
            report(field, now, new, old, base is None or old != new)
    return cell


def _remap(block, mine, mine_rows, rows, mine_columns=(), columns=()):
    """Highlights and annotations follow their category or row when the table inserts or reorders some."""
    def place(index, before, after):
        return after.index(before[index]) if index < len(before) and before[index] in after else None

    for name in ("highlight", "highlight_rows"):
        if mine.get(name):
            block[name] = [spot for index in mine[name] if (spot := place(index, mine_rows, rows)) is not None] or None
    if mine.get("annotations"):
        block["annotations"] = [
            {**note, "category": row, "series": column} for note in mine["annotations"]
            if (row := place(note.get("category", 0), mine_rows, rows)) is not None
            and (column := place(note.get("series", 0), mine_columns, columns)) is not None
        ] or None
    return {name: value for name, value in block.items() if value is not None}


def merge(base, mine, theirs, *, discard=False):
    """(merged block, edits kept). ``discard`` drops the edits made to the figures and keeps the rest of the block."""
    kind = theirs["type"]
    if mine.get("type") != kind or (base or {}).get("type", kind) != kind:
        raise Unmergeable(mine.get("type"))
    base = base or theirs
    now, new = Grid(mine), Grid(theirs)
    old = now if discard else Grid(base)
    if discard:
        rows, columns, row_names, column_names, hidden = new.rows, new.columns, {}, {}, []
    else:
        row_names, column_names = _renames(old.rows, now.rows), _renames(old.columns, now.columns)
        back_row = {slide: table for table, slide in row_names.items()}
        back_column = {slide: table for table, slide in column_names.items()}
        now.cells = {(back_row.get(r, r), back_column.get(c, c)): cell for (r, c), cell in now.cells.items()}
        now.extras = {back_row.get(key, back_column.get(key, key)): extra for key, extra in now.extras.items()}
        now.rows = [back_row.get(key, key) for key in now.rows]
        now.columns = [back_column.get(key, key) for key in now.columns]
        rows, hidden = _order(old.rows, now.rows, new.rows)
        columns, _ = _order(old.columns, now.columns, new.columns)
    if not rows or not columns:
        raise Unmergeable("empty")

    edits = [{"row": key[0], "column": "", "field": "row", "value": None, "table": key[0], "clash": False} for key in hidden]

    def label(names, key):
        return names.get(key, key)[0]

    cells = {}
    for row in rows:
        for column in columns:
            spot = row, column
            known = None if discard else now.cells.get(spot)

            def report(field, value, table, before, clash, row=row, column=column):
                edits.append({"row": label(row_names, row), "column": label(column_names, column), "field": field,
                              "value": value, "table": table, "before": before, "clash": clash})
            cells[spot] = _merge_cell(old.cells.get(spot), known, new.cells.get(spot), report)

    block = {name: deepcopy(value) for name, value in mine.items() if name not in (*OWNED, *CONTENT[kind])}
    block["type"] = kind
    for name in OWNED:
        source = mine if mine.get(name) != base.get(name) else theirs
        if source.get(name) is not None:
            block[name] = source[name]
    if kind == "chart":
        block["categories"] = [label(row_names, row) for row in rows]
        block["series"] = []
        for column in columns:
            item = {**new.extras.get(column, {}), **now.extras.get(column, {}), "name": label(column_names, column)}
            for field in CHART_FIELDS:
                if any(field in cells[row, column] for row in rows):
                    item[field] = [cells[row, column].get(field) for row in rows]
            item.setdefault("values", [])
            block["series"].append(item)
    elif kind == "table":
        corner = now.corner if now.corner != old.corner else new.corner
        block["headers"] = [corner, *[label(column_names, column) for column in columns]]
        block["rows"] = [[label(row_names, row), *[cells[row, column].get("text") or "" for column in columns]] for row in rows]
    else:
        block["items"] = [{**new.extras.get(row, {}), **now.extras.get(row, {}), "label": label(row_names, row), **cells[row, ("", 1)]}
                          for row in rows]
    return _remap(block, mine, now.rows, rows, now.columns, columns), edits


def changes(before, after):
    """What moved on the slide: cells with another value, and rows or columns that came or went."""
    if before.get("type") != after["type"]:
        return {"cells": [], "added": [], "removed": []}
    old, new = Grid(before), Grid(after)
    cells = [{"row": row[0], "column": column[0], "field": field, "before": old.cells[row, column].get(field), "after": value}
             for row in new.rows for column in new.columns if (row, column) in old.cells
             for field, value in new.cells.get((row, column), {}).items() if old.cells[row, column].get(field) != value]
    return {"cells": cells, "added": [key[0] for key in new.rows + new.columns if key not in old.rows + old.columns],
            "removed": [key[0] for key in old.rows + old.columns if key not in new.rows + new.columns]}
