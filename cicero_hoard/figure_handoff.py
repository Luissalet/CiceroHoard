"""Add or replace a slide visual from an exact family file revision."""

import csv
import io
from concurrent.futures import ThreadPoolExecutor
from itertools import zip_longest
from urllib.parse import quote, urlencode

from pydantic import BaseModel, ValidationError

from . import decks, family_delivery, visual_provenance
from .errors import CiceroError
from .family_delivery import Asset, AtlasFileAddress, DeliveryProblem, Envelope, Ref
from .hoard_link import fam_open
from .models import ChartBlock, MAX_BLOCKS
from .util import jdump, jload


class ChartSelection(AtlasFileAddress):
    block_index: int
    slide_revision: int | None = None
    series_index: int | None = None
    row_number: int | None = None


class ChartExportBody(ChartSelection):
    lang: str = "en"


class FigureInput(BaseModel):
    target: Ref
    figure: Asset | AtlasFileAddress


class FigureAddition(Envelope[FigureInput]):
    project: Ref | None = None


class FigureRevision(FigureInput):
    block_id: str | None = None
    block_index: int | None = None


class FigureReplacement(Envelope[FigureRevision]):
    project: Ref | None = None


def _prepare(svc, envelope):
    figure = envelope.payload.figure
    asset = figure if isinstance(figure, Asset) else family_delivery.resolve_atlas_asset(svc, figure)
    return asset, family_delivery.download(svc, asset)


def _chart(old, value):
    try:
        for previous, incoming in zip(old["series"], value["series"]):
            if previous.get("color"):
                incoming["color"] = previous["color"]
        result = {**old, **{key: value[key] for key in ("categories", "series")}}
        if "unit" in value:
            result["unit"] = value["unit"]
        ChartBlock.model_validate(result)
        return result
    except ValidationError as error:
        raise DeliveryProblem("chart_format") from error


def _chart_columns(chart):
    columns = {("category", 0): chart["categories"]}
    for index, series in enumerate(chart["series"], 1):
        for name in family_delivery.CHART_DATA_FIELDS:
            columns[name, index] = series.get(name) or []
    return columns


def _chart_changes(current, proposed, offset, series_index, row_number, *, page_size=12):
    before_series = [item["name"] for item in current["series"]]
    after_series = [item["name"] for item in proposed["series"]]
    before = _chart_columns(current)
    after = _chart_columns(proposed)
    missing = object()
    offset = max(0, offset)
    total = matched = 0
    sample = []
    for field, series in {**before, **after}:
        for row, (left, right) in enumerate(zip_longest(before.get((field, series), []),
                                                        after.get((field, series), []), fillvalue=missing), 1):
            if left == right:
                continue
            total += 1
            if (series_index is not None and series != series_index) or (row_number is not None and row != row_number):
                continue
            matched += 1
            if offset < matched and (page_size is None or matched <= offset + page_size):
                sample.append({"field": field, "series": series, "row": row,
                               **({"before": left} if left is not missing else {}),
                               **({"after": right} if right is not missing else {})})
    return {"change_count": matched, "total_change_count": total, "changes": sample, "offset": offset,
            "previous_offset": max(0, offset - page_size) if page_size and offset else None,
            "next_offset": offset + page_size if page_size and matched > offset + page_size else None,
            "series_before": before_series, "series_after": after_series,
            "unit_before": current.get("unit"), "unit_after": proposed.get("unit")}


def compare_chart(svc, deck_id, slide_id, block_index, address, *, slide_revision=None, change_offset=0,
                  series_index=None, row_number=None, all_changes=False):
    if slide_revision is None:
        slide = decks.get_slide(svc, deck_id, slide_id)
        slide_revision = slide["revision"]
    else:
        slide = decks.revision_snapshot(svc, deck_id, slide_id, slide_revision)
    blocks = slide["blocks"]
    if not 0 <= block_index < len(blocks) or blocks[block_index]["type"] != "chart":
        raise CiceroError("The chart is no longer available.", code="figure_missing")
    current = blocks[block_index]
    try:
        asset, incoming, filename = family_delivery.read_atlas_chart(svc, address)
        proposed = _chart(current, incoming)
    except DeliveryProblem as error:
        raise CiceroError("Could not compare the saved chart with Atlas.", code=error.code) from error
    return {**family_delivery.chart_sample(asset, incoming, filename),
            "slide_revision": slide_revision,
            "comparison": _chart_changes(current, proposed, change_offset, series_index, row_number,
                                         page_size=None if all_changes else 12)}


CSV_LABELS = {
    "es": {
        "filename": "cambios-grafico.csv",
        "headers": ("Fila", "Serie", "Dato", "Guardado", "Propuesto", "Origen de datos", "Revisión de datos", "Revisión de diapositiva"),
        "category": "Categoría", "values": "Valor", "x_values": "X", "lower": "Inferior", "upper": "Superior",
        "sizes": "Tamaño", "series": "Serie", "null": "Sin dato",
    },
    "en": {
        "filename": "chart-changes.csv",
        "headers": ("Row", "Series", "Field", "Saved", "Proposed", "Data source", "Data revision", "Slide revision"),
        "category": "Category", "values": "Value", "x_values": "X", "lower": "Lower", "upper": "Upper",
        "sizes": "Size", "series": "Series", "null": "No data",
    },
}


def export_chart_changes(svc, deck_id, slide_id, block_index, address, *, slide_revision=None,
                         series_index=None, row_number=None, lang="en"):
    data = compare_chart(svc, deck_id, slide_id, block_index, address, slide_revision=slide_revision,
                         series_index=series_index, row_number=row_number, all_changes=True)
    comparison = data["comparison"]
    source = Ref.model_validate(data["source"])
    copy = CSV_LABELS.get(lang, CSV_LABELS["en"])
    provenance = (source.address(), source.revision, data["slide_revision"])
    before, after = comparison["series_before"], comparison["series_after"]
    series = [(after[i] if i < len(after) else "") or (before[i] if i < len(before) else "") or f"{copy['series']} {i + 1}"
              for i in range(max(len(before), len(after)))]
    stream = io.StringIO(newline="")
    writer = csv.writer(stream)
    writer.writerow(copy["headers"])
    for change in comparison["changes"]:
        index = change["series"]
        old, new = (copy["null"] if change.get(key, "") is None else change.get(key, "") for key in ("before", "after"))
        writer.writerow((change["row"], series[index - 1] if index else "", copy[change["field"]], old, new, *provenance))
    return {"csv": stream.getvalue(), "filename": copy["filename"], "title": data["title"], "source": data["source"],
            "slide_revision": data["slide_revision"], "row_count": comparison["change_count"]}


def add_chart_review_slides(svc, deck_id, slide_id, args: ChartExportBody):
    address = AtlasFileAddress(uri=args.uri, revision=args.revision, locator=args.locator)
    report = export_chart_changes(svc, deck_id, slide_id, args.block_index, address,
                                  slide_revision=args.slide_revision, series_index=args.series_index,
                                  row_number=args.row_number, lang=args.lang)
    if not report["row_count"]:
        raise CiceroError("The chart comparison has no matching changes.", code="chart_changes_empty")
    reader = csv.reader(io.StringIO(report["csv"], newline=""))
    headers = next(reader)[:5]
    rows = [[cell[:240] for cell in row[:5]] for row in reader]
    title = "Cambios del gráfico" if args.lang == "es" else "Chart changes"
    source = Ref.model_validate(report["source"])
    baseline = family_delivery.slide_ref({"id": slide_id, "revision": report["slide_revision"]})
    origin = Ref.model_validate(baseline)
    note = (f"Diapositiva de origen {origin.address()} · Revisión {origin.revision}" if args.lang == "es"
            else f"Source slide {origin.address()} · Revision {origin.revision}")
    record = family_delivery.Quote(source=source, excerpt=note + "\n\n" + report["csv"])
    quote_json = jdump(record.model_dump(exclude_none=True))
    batch_key = family_delivery.fingerprint("chart-review", [baseline, title, quote_json])
    rows_per_slide = 7
    with svc.db.transaction():
        existing = svc.db.one(
            "SELECT s.id FROM sources AS s JOIN family_quotes AS q ON q.source_id = s.id "
            "WHERE s.deck_id = ? AND q.quote = ? ORDER BY s.id LIMIT 1", (deck_id, quote_json),
        )
        source_id = existing["id"] if existing else family_delivery.save_quote(svc, deck_id, record, report["title"][:200])
        pages = []
        for offset in range(0, len(rows), rows_per_slide):
            page = rows[offset:offset + rows_per_slide]
            end = offset + len(page)
            pages.append({
                "title": f"{title} · {offset + 1}–{end} / {len(rows)}", "layout": "bullets",
                "blocks": [{"type": "table", "headers": headers, "rows": page, "title": report["title"][:200]}],
                "notes": note, "sources": [source_id],
            })
        result = decks.add_slide_batch(svc, deck_id, batch_key, pages)
        ids = result["receipt"]["slide_ids"]
        comparison = jdump({
            "slide_id": slide_id, "block_index": args.block_index, "slide_revision": report["slide_revision"],
            "source": report["source"], "series_index": args.series_index, "row_number": args.row_number,
        })
        for review_slide_id in ids:
            svc.db.execute("INSERT OR IGNORE INTO chart_review_origins VALUES (?, ?)", (review_slide_id, comparison))
    return {"slide_ids": ids, "source_id": source_id, "replayed": result["replayed"],
            "open_url": f"#/deck/{deck_id}/slides?slide={ids[0]}"}


def chart_review_origin(svc, deck_id, review_slide_id):
    decks._slide_row(svc, deck_id, review_slide_id)
    row = svc.db.one("SELECT origin FROM chart_review_origins WHERE slide_id = ?", (review_slide_id,))
    if row is None:
        return {"comparison": None, "open_url": None}
    comparison = jload(row["origin"], {})
    source_id = comparison["slide_id"]
    source_exists = svc.db.one("SELECT 1 FROM slides WHERE deck_id = ? AND id = ?", (deck_id, source_id))
    params = urlencode({"slide": source_id, "chart_review": review_slide_id})
    url = f"#/deck/{quote(deck_id, safe='')}/slides?{params}" if source_exists else None
    return {"comparison": comparison, "open_url": url}


def _replacement_index(blocks, request):
    index = request.block_index
    if request.block_id:
        index = next((index for index, block in enumerate(blocks) if block.get("id") == request.block_id), None)
    if index is None or not 0 <= index < len(blocks) or blocks[index]["type"] not in ("chart", "image"):
        raise DeliveryProblem("figure_missing")
    return index


def _write(svc, envelope, file, written):
    request = envelope.payload
    target = fam_open.parse(request.target.uri)
    if not target or (target["app"], target["kind"]) != ("cicero", "slide"):
        raise DeliveryProblem("revision_unavailable")
    row = svc.db.one("SELECT deck_id FROM slides WHERE id = ?", (target["id"],))
    if not row:
        raise DeliveryProblem("revision_unavailable", True)
    deck_id = row["deck_id"]
    slide = decks.get_slide(svc, deck_id, target["id"])
    if str(slide["revision"]) != request.target.revision:
        raise DeliveryProblem("revision_unavailable", True)
    blocks = slide["blocks"]
    index = _replacement_index(blocks, request) if isinstance(request, FigureRevision) else len(blocks)
    if index == len(blocks) and len(blocks) >= MAX_BLOCKS:
        raise DeliveryProblem("slide_blocks_full")
    old = blocks[index] if index < len(blocks) else None
    asset, (data, filename) = file
    kind = old["type"] if old else ("chart" if asset.mime == "application/json" else "image")
    patch = {"expected_revision": slide["revision"], "blocks": blocks}
    if kind == "chart":
        if asset.mime != "application/json":
            raise DeliveryProblem("chart_format")
        value = family_delivery.chart_from_bytes(data)
        block = _chart(old, value) if old else value
        source_id = family_delivery.save_chart_source(svc, deck_id, asset, filename, block)
        patch["sources"] = [*slide["sources"], source_id]
    else:
        block = {**(old or {"type": "image"}),
                 "asset_id": family_delivery.save_image(svc, deck_id, asset, data, filename, written)}
    block["id"] = block.get("id") if old and block.get("id") else decks.new_id()
    blocks[index:index + 1] = [block]
    visual_provenance.remember(svc, slide["id"], block, asset.model_dump(exclude_none=True))
    updated = decks.patch_slide(svc, deck_id, slide["id"], patch, reason="edited")
    return family_delivery.slide_ref(updated), [], {
        "deck_id": deck_id, "block_id": block["id"], "figure": asset.model_dump(exclude_none=True),
        "open_url": f"#/deck/{deck_id}/slides?slide={slide['id']}",
        **(envelope.model_dump(include={"project", "scope"}, exclude_none=True) if isinstance(envelope, FigureAddition) else {}),
    }


def _apply(svc, envelope, operation):
    with svc.data_link_lock:
        receipt = family_delivery.receive(svc, operation, envelope, _prepare, _write)
    if receipt["status"] == "done":
        svc.refs_link(receipt["result"]["uri"], receipt["details"]["figure"]["file"]["uri"], "derived_from")
    return receipt


def apply(svc, envelope: FigureReplacement):
    return _apply(svc, envelope, "replace_family_figure")


def insert(svc, envelope: FigureAddition):
    return _apply(svc, envelope, "insert_family_figure")


def figures(svc, deck_id, slide_id):
    slide = decks.get_slide(svc, deck_id, slide_id)
    return {"items": visual_provenance.visible(svc, slide_id, slide["blocks"]),
            **family_delivery.project_context(svc, deck_id)}


def _current_revision(svc, uri):
    try:
        return family_delivery.resolve_atlas_asset(svc, AtlasFileAddress(uri=uri)).file.revision
    except DeliveryProblem:
        return None


def review_revisions(svc, deck_id):
    decks._deck_row(svc, deck_id)
    rows = svc.db.query(
        "SELECT id, title, position, blocks FROM slides WHERE deck_id = ? "
        "AND EXISTS (SELECT 1 FROM family_figures WHERE slide_id = slides.id) ORDER BY position",
        (deck_id,),
    )
    items = []
    for row in rows:
        blocks = jload(row["blocks"], [])
        saved = {item["block_id"]: item["asset"]["file"] for item in visual_provenance.visible(svc, row["id"], blocks)}
        for position, block in enumerate(blocks, 1):
            ref = saved.get(block.get("id"))
            if not ref:
                continue
            parsed = fam_open.parse(ref["uri"])
            if not parsed or (parsed["app"], parsed["kind"]) != ("atlas", "file"):
                continue
            items.append({
                "slide_id": row["id"], "slide_title": row["title"], "slide_position": row["position"],
                "block_id": block["id"], "block_position": position, "kind": block["type"],
                "label": block.get("caption") or block.get("title") or "", "source": ref, "file_uri": parsed["uri"],
            })
    if items:
        files = list(dict.fromkeys(item["file_uri"] for item in items))
        with ThreadPoolExecutor(max_workers=4) as executor:
            latest = dict(zip(files, executor.map(lambda uri: _current_revision(svc, uri), files)))
        for item in items:
            item["current_revision"] = latest[item.pop("file_uri")]
    return {"items": items}
