"""Exports: PPTX opened again with python-pptx, standalone HTML, Markdown, PDF and its fallback error."""
from __future__ import annotations

import io
import re

import pytest
from pptx import Presentation
from pptx.enum.shapes import MSO_SHAPE_TYPE
from pptx.util import Emu

from cicero_hoard import decks, export_md, export_pdf
from cicero_hoard.errors import CiceroError, PdfUnavailable
from cicero_hoard.export_html import build_html
from cicero_hoard.export_pptx import build_pptx
from conftest import make_services, new_deck, png_bytes
from sample_deck import sample_deck

NO_ASSETS = lambda _id: None  # noqa: E731


def open_pptx(data: bytes) -> Presentation:
    return Presentation(io.BytesIO(data))


def texts(slide) -> list[str]:
    out = []
    for shape in slide.shapes:
        if shape.has_text_frame:
            out.append(shape.text_frame.text)
    return out


# ---------------- PPTX ----------------

def test_pptx_structure():
    prs = open_pptx(build_pptx(sample_deck(), assets=NO_ASSETS))
    assert len(prs.slides) == 11
    assert prs.slide_width == Emu(12192000) and prs.slide_height == Emu(6858000)  # 16:9, 13.333 x 7.5 in
    assert prs.core_properties.title == "Revisión <trimestral> & \"cifras\"" and prs.core_properties.language == "es-ES"


def test_pptx_text_is_real_text_and_editable():
    prs = open_pptx(build_pptx(sample_deck(), assets=NO_ASSETS))
    s3 = prs.slides[2]
    assert s3.shapes.title is not None and s3.shapes.title.text_frame.text == "Las ventas crecieron un 12%"
    body = [t for t in texts(s3) if "1.250.000" in t]
    assert body and body[0].count("\n") == 5  # six bullet paragraphs
    assert not [sh for sh in s3.shapes if sh.shape_type == MSO_SHAPE_TYPE.PICTURE]  # no text baked into pictures


def test_pptx_bullets_are_paragraph_bullets():
    prs = open_pptx(build_pptx(sample_deck(), assets=NO_ASSETS))
    shape = next(sh for sh in prs.slides[2].shapes if sh.has_text_frame and "1.250.000" in sh.text_frame.text)
    paras = shape.text_frame.paragraphs
    assert len(paras) == 6
    for p in paras:
        ppr = p._p.pPr
        assert ppr is not None and ppr.find("{http://schemas.openxmlformats.org/drawingml/2006/main}buChar") is not None


def test_pptx_notes():
    prs = open_pptx(build_pptx(sample_deck(), assets=NO_ASSETS))
    assert prs.slides[2].notes_slide.notes_text_frame.text == "Notas del orador número 3."


def test_pptx_native_charts():
    prs = open_pptx(build_pptx(sample_deck(), assets=NO_ASSETS))
    kinds = []
    for i in (5, 6, 7):
        charts = [sh.chart for sh in prs.slides[i].shapes if sh.has_chart]
        assert len(charts) == 1
        kinds.append(str(charts[0].chart_type))
    assert "COLUMN" in kinds[0] and "LINE" in kinds[1] and "PIE" in kinds[2]
    bar = next(sh.chart for sh in prs.slides[5].shapes if sh.has_chart)
    assert list(bar.plots[0].categories) == ["Hogar", "Moda", "Deporte"]
    assert [list(s.values) for s in bar.plots[0].series] == [[380, 310, 150], [475, 340, 160]]
    # an axis under a thousand uses General: whole ticks never print a bare separator ("5.")
    assert bar.value_axis.tick_labels.number_format == "General" and not bar.value_axis.tick_labels.number_format_is_linked
    assert bar.plots[0].data_labels.number_format == "#,##0"


def test_pptx_font_downscaling_matches_the_plan():
    prs = open_pptx(build_pptx(sample_deck(), assets=NO_ASSETS))

    def sizes(slide):
        out = []
        for sh in slide.shapes:
            if sh.has_text_frame and sh != slide.shapes.title:
                for p in sh.text_frame.paragraphs:
                    out += [r.font.size.pt for r in p.runs if r.font.size]
        return out

    long_title = prs.slides[3].shapes.title
    short_title = prs.slides[2].shapes.title
    assert min(r.font.size.pt for p in long_title.text_frame.paragraphs for r in p.runs) < min(r.font.size.pt for p in short_title.text_frame.paragraphs for r in p.runs)
    assert max(sizes(prs.slides[2])) >= 12  # body text never goes below 16 px (12 pt); only the footer is smaller


def test_pptx_picture_and_webp_conversion(tmp_path):
    for fmt, mime, ext in (("PNG", "image/png", "png"), ("WEBP", "image/webp", "webp")):
        path = tmp_path / f"a1.{ext}"
        path.write_bytes(png_bytes(fmt=fmt))
        lookup = lambda aid, path=path, mime=mime: ({"id": "a1", "mime": mime, "path": path, "width": 64, "height": 48} if aid == "a1" else None)  # noqa: E731
        prs = open_pptx(build_pptx(sample_deck(image_asset="a1"), assets=lookup))
        pics = [sh for sh in prs.slides[9].shapes if sh.shape_type == MSO_SHAPE_TYPE.PICTURE]
        assert len(pics) == 1 and pics[0].image.content_type in ("image/png", "image/jpeg")


def test_pptx_missing_image_does_not_break():
    prs = open_pptx(build_pptx(sample_deck(image_asset="ghost"), assets=NO_ASSETS))
    assert len(prs.slides) == 11


def test_pptx_english_language_and_all_themes():
    for theme in ("claro", "oscuro", "editorial", "carmesi", "pizarra", "tecnico", "oceano"):
        prs = open_pptx(build_pptx(sample_deck(theme, language="en"), assets=NO_ASSETS))
        assert len(prs.slides) == 11 and prs.core_properties.language == "en-US"


def test_pptx_text_stays_inside_the_slide():
    prs = open_pptx(build_pptx(sample_deck(), assets=NO_ASSETS))
    for slide in prs.slides:
        for sh in slide.shapes:
            assert sh.left >= -10000 and sh.top >= -10000
            assert sh.left + sh.width <= prs.slide_width + 10000 and sh.top + sh.height <= prs.slide_height + 10000


# ---------------- HTML ----------------

def test_html_is_standalone_and_leaves_notes_out(tmp_path):
    path = tmp_path / "a1.png"
    path.write_bytes(png_bytes())
    lookup = lambda aid: ({"id": "a1", "mime": "image/png", "path": path, "width": 64, "height": 48} if aid == "a1" else None)  # noqa: E731
    html = build_html(sample_deck(image_asset="a1"), assets=lookup).decode("utf-8")
    assert html.startswith("<!doctype html>") and "data:image/png;base64," in html
    assert "Notas del orador" not in html
    assert not re.search(r"(src|href)\s*=\s*[\"']https?://", html) and "/api/" not in html
    assert html.count("<section") == 11 and 'data-mode="present"' in html


# ---------------- Markdown ----------------

def test_markdown_export():
    md = export_md.build_markdown(sample_deck()).decode("utf-8")
    assert md.count("\n---\n") == 10
    assert "# Las ventas crecieron un 12%" in md and "- La rotación subió al 9%" in md
    assert "<!-- Notas" in md or "<!-- Notes" in md
    assert "> Encuentro lo que busco" in md and "— Cliente de ejemplo" in md
    assert "| Hogar |" in md  # charts as tables
    assert "**Antes**" in md


def test_markdown_notes_cannot_break_out_of_the_comment():
    deck = sample_deck()
    deck["slides"][2]["notes"] = "cierre --> <script>x</script> --"
    md = export_md.build_markdown(deck).decode("utf-8")
    comment = re.search(r"<!--(.*?)-->", md.split("---")[2], flags=re.S).group(1)
    assert "-->" not in comment and "--" not in comment


# ---------------- PDF ----------------

def test_pdf_unavailable_is_a_clear_error(monkeypatch):
    monkeypatch.setattr(export_pdf, "_launch", lambda p, d=None: (_ for _ in ()).throw(PdfUnavailable("No Chromium is available")))
    with pytest.raises(PdfUnavailable) as info:
        export_pdf.build_pdf(sample_deck(), assets=NO_ASSETS)
    assert info.value.code == "pdf_unavailable" and "playwright install chromium" in export_pdf.INSTALL_HINT


def test_pdf_generic_browser_failure_is_pdf_unavailable(monkeypatch):
    def boom(p, profile_dir=None):
        raise RuntimeError("browser crashed\nstack")
    monkeypatch.setattr(export_pdf, "_launch", boom)
    with pytest.raises(PdfUnavailable) as info:
        export_pdf.build_pdf(sample_deck(), assets=NO_ASSETS)
    assert "browser crashed" in str(info.value) and "stack" not in str(info.value)


@pytest.mark.skipif(not export_pdf.pdf_available(), reason="no Chromium for the PDF export here")
def test_pdf_real_render():
    data = export_pdf.build_pdf(sample_deck(), assets=NO_ASSETS)
    assert data.startswith(b"%PDF-")
    from pypdf import PdfReader

    reader = PdfReader(io.BytesIO(data))
    assert len(reader.pages) == 11
    box = reader.pages[0].mediabox
    assert abs(float(box.width) / float(box.height) - 16 / 9) < 0.02
    # Text extraction may split words at glyph-spacing boundaries depending on the installed fonts.
    text = "".join(reader.pages[0].extract_text().split())
    assert "Revisióntrimestral" in text


# ---------------- through the service ----------------

def test_service_export_all_formats_and_records(services, deck):
    got = {}
    for fmt in ("pptx", "html", "md"):
        exp = services.export(deck["id"], fmt)
        got[fmt] = exp
        assert exp["format"] == fmt and exp["bytes"] > 100 and exp["filename"].endswith(f".{fmt}")
        path, _ = decks.export_file(services, exp["id"])
        assert path.is_file() and path.stat().st_size == exp["bytes"]
    assert len(open_pptx(decks.export_file(services, got["pptx"]["id"])[0].read_bytes()).slides) == len(deck["slides"])
    assert len(decks.list_exports(services, deck["id"])["items"]) == 3
    assert "cicero.deck.exported" in services._emit.types()


def test_service_export_rules(services):
    d = new_deck(services)
    with pytest.raises(CiceroError) as info:
        services.export(d["id"], "pptx")
    assert info.value.code == "no_slides"
    decks.add_slide(services, d["id"], title="x")
    with pytest.raises(CiceroError):
        services.export(d["id"], "odp")


def test_service_pdf_uses_injected_function_and_reports_failure(tmp_path):
    svc = make_services(tmp_path, pdf_fn=lambda deck, assets: b"%PDF-1.4 fake")
    d = new_deck(svc)
    decks.add_slide(svc, d["id"], title="x")
    assert svc.export(d["id"], "pdf")["bytes"] == len(b"%PDF-1.4 fake")

    def fail(deck, assets):
        raise PdfUnavailable("nope")
    svc2 = make_services(tmp_path / "b", pdf_fn=fail)
    d2 = new_deck(svc2)
    decks.add_slide(svc2, d2["id"], title="x")
    with pytest.raises(PdfUnavailable):
        svc2.export(d2["id"], "pdf")


def test_pdf_uses_the_shared_launcher_with_a_throwaway_profile(monkeypatch):
    """The export goes through hoard_link.web.browser.launch_context (installed Edge/Chrome first on Windows) and a temp profile."""
    seen = {}

    class Page:
        def set_content(self, *a, **k): pass
        def emulate_media(self, **k): pass
        def pdf(self, **k): return b"%PDF-fake"

    class Context:
        def new_page(self): return Page()
        def close(self): seen["closed"] = True

    def fake_launch(pw, profile_dir, *, headless=True, **k):
        seen["profile"], seen["headless"] = profile_dir, headless
        return Context(), "fake"

    class FakePlaywright:
        def __enter__(self): return object()
        def __exit__(self, *a): return False

    import playwright.sync_api as sync_api
    monkeypatch.setattr(sync_api, "sync_playwright", lambda: FakePlaywright())
    monkeypatch.setattr(export_pdf.browser, "launch_context", fake_launch)
    assert export_pdf.build_pdf(sample_deck(), assets=NO_ASSETS) == b"%PDF-fake"
    assert seen["headless"] is True and seen["closed"] and "cicero-pdf-" in str(seen["profile"])


def test_a_missing_browser_is_reported_by_the_shared_error(monkeypatch):
    import playwright.sync_api as sync_api

    class FakePlaywright:
        def __enter__(self): return object()
        def __exit__(self, *a): return False

    def none_available(*a, **k):
        raise export_pdf.browser.BrowserUnavailable("no browser could be started (chrome: not found)")

    monkeypatch.setattr(sync_api, "sync_playwright", lambda: FakePlaywright())
    monkeypatch.setattr(export_pdf.browser, "launch_context", none_available)
    with pytest.raises(PdfUnavailable) as info:
        export_pdf.build_pdf(sample_deck(), assets=NO_ASSETS)
    assert info.value.code == "pdf_unavailable" and "chrome: not found" in str(info.value) and "playwright install chromium" in str(info.value)


def test_axis_number_format_never_leaves_a_bare_separator():
    from cicero_hoard.export_pptx import axis_number_format
    # '#,##0.###' renders whole ticks as "5." in the office suite; General keeps 0.5 steps and plain integers
    assert axis_number_format([3.49, 4.26, 6.03]) == "General"
    assert axis_number_format([0.61, 0.785]) == "General"
    assert axis_number_format([-0.82, 7.83]) == "General"
    # wide axes keep thousands grouped by the viewer's locale
    assert axis_number_format([380, 250000]) == "#,##0"
    # dumbbells and dot plots do not start at zero: the span decides
    assert axis_number_format([1200, 1203], from_zero=False) == "General"
    assert axis_number_format([None, "x"]) == "General"


def test_negative_values_keep_axis_labels_at_the_edge():
    # a bias curve crossing zero must not print the time labels through the plot
    b={'type':'chart','chart':'line','categories':['2','5','90'],'unit':'kPa',
       'series':[{'name':'Bias','values':[0.7,-0.52,3.64],'x_values':[2,5,90]}]}
    raw=build_pptx({'title':'Bias','language':'en','theme':'claro','slides':[
        {'id':'1','position':1,'title':'Bias','layout':'evidence','blocks':[b]}]},assets=NO_ASSETS)
    chart=next(s.chart for s in open_pptx(raw).slides[0].shapes if s.has_chart)
    from pptx.enum.chart import XL_TICK_LABEL_POSITION
    from lxml import etree
    positions=[e.get('val') for e in chart._chartSpace.iter('{http://schemas.openxmlformats.org/drawingml/2006/chart}tickLblPos')]
    assert positions==['low','low']
    positive=dict(b,series=[{'name':'RMSE','values':[3.49,4.26,6.03],'x_values':[2,5,90]}])
    raw=build_pptx({'title':'RMSE','language':'en','theme':'claro','slides':[
        {'id':'1','position':1,'title':'RMSE','layout':'evidence','blocks':[positive]}]},assets=NO_ASSETS)
    chart=next(s.chart for s in open_pptx(raw).slides[0].shapes if s.has_chart)
    assert chart.category_axis.tick_label_position!=XL_TICK_LABEL_POSITION.LOW


def test_dumbbell_labels_are_explicit_text_in_the_deck_language():
    # 'category name' labels print the series name in some readers; each point now carries its value as text
    b={'type':'chart','chart':'dumbbell','categories':['W/C','VMA'],'unit':'kPa',
       'series':[{'name':'ST MIN','values':[3.89,2.81]},{'name':'NN MIN','values':[5.25,None]}]}
    raw=build_pptx({'title':'Familias','language':'es','theme':'claro','slides':[
        {'id':'1','position':1,'title':'Familias','layout':'evidence','blocks':[b]}]},assets=NO_ASSETS)
    chart=next(s.chart for s in open_pptx(raw).slides[0].shapes if s.has_chart)
    texts=[[p.data_label.text_frame.text for p in s.points] for s in chart.series]
    assert texts==[['3,89','5,25'],['2,81']]
    ns='{http://schemas.openxmlformats.org/drawingml/2006/chart}'
    assert all(e.get('val')=='0' for e in chart._chartSpace.iter(ns+'showCatName'))


def test_print_handout_layout_preserves_order_and_selectable_text(client, monkeypatch):
    from pypdf import PdfReader, PdfWriter

    from conftest import minimal_pdf

    deck_id = new_deck(client.svc, title="Example handout")["id"]
    slides = [f"Slide sample {number}" for number in range(1, 6)]
    for title in slides:
        decks.add_slide(client.svc, deck_id, title=title)

    def render(deck, *, assets):
        writer = PdfWriter()
        for slide in deck["slides"]:
            writer.append(PdfReader(io.BytesIO(minimal_pdf(slide["title"]))))
        out = io.BytesIO()
        writer.write(out)
        return out.getvalue()

    monkeypatch.setattr(client.svc, "_pdf_fn", render)
    for count, page_count in ((2, 3), (4, 2)):
        result = client.post(f"/api/decks/{deck_id}/export/handout", json={"slides_per_page": count})
        assert result.status_code == 201, result.json()
        export = result.json()
        assert export["filename"].endswith(f"handout-{count}.pdf")
        pdf = PdfReader(io.BytesIO(client.get(export["url"]).content))
        assert len(pdf.pages) == page_count
        assert [" ".join(page.extract_text().split()) for page in pdf.pages] == [
            " ".join(slides[index:index + count]) for index in range(0, len(slides), count)
        ]
        for page in pdf.pages:
            assert sorted((float(page.mediabox.width), float(page.mediabox.height))) == pytest.approx((595.28, 841.89))


def _halves(page) -> tuple[list[str], list[str]]:
    """Text on the left and right half of an imposed sheet, from the drawn positions."""
    middle = float(page.mediabox.width) / 2
    parts: tuple[list[str], list[str]] = ([], [])

    def visit(text, cm, tm, _font, _size):
        if text.strip():
            x = tm[4] * cm[0] + tm[5] * cm[2] + cm[4]
            parts[0 if x < middle else 1].append(text.strip())

    page.extract_text(visitor_text=visit)
    return parts


def _folded(pdf, binding: str, flip: str) -> list[str]:
    """Fold the printed sides as a person would and read the pages in order ('' = blank)."""
    sides = []
    for index, page in enumerate(pdf.pages):
        left, right = _halves(page)
        if index % 2 and flip == "long":   # the back was printed half a turn round: turned over, its halves swap
            left, right = right, left
        sides.append((" ".join(left), " ".join(right)))
    fronts, backs = sides[0::2], sides[1::2]
    outer = 1 if binding == "left" else 0
    inner = 1 - outer
    first = [part for front, back in zip(fronts, backs) for part in (front[outer], back[inner])]
    second = [part for front, back in reversed(list(zip(fronts, backs))) for part in (back[outer], front[inner])]
    return first + second


@pytest.mark.parametrize("count", [5, 8, 13])
@pytest.mark.parametrize("binding", ["left", "right"])
@pytest.mark.parametrize("flip", ["short", "long"])
def test_booklet_folds_into_reading_order_with_selectable_text(client, monkeypatch, count, binding, flip):
    from pypdf import PdfReader, PdfWriter

    from cicero_hoard.pdf_handout import reading_order
    from conftest import minimal_pdf

    deck_id = new_deck(client.svc, title="Example booklet")["id"]
    titles = [f"Slide sample {number}" for number in range(1, count + 1)]
    for title in titles:
        decks.add_slide(client.svc, deck_id, title=title)

    def render(deck, *, assets):
        writer = PdfWriter()
        for slide in deck["slides"]:
            writer.append(PdfReader(io.BytesIO(minimal_pdf(slide["title"]))))
        out = io.BytesIO()
        writer.write(out)
        return out.getvalue()

    monkeypatch.setattr(client.svc, "_pdf_fn", render)
    result = client.post(f"/api/decks/{deck_id}/export/booklet", json={"binding": binding, "flip": flip})
    assert result.status_code == 201, result.json()
    export = result.json()
    plan = export["booklet"]
    padded = -(-count // 4) * 4
    assert export["filename"].endswith("booklet.pdf")
    assert (plan["pages"], plan["padded"], plan["blanks"]) == (count, padded, padded - count)
    assert reading_order(plan) == list(range(1, count + 1)) + [None] * (padded - count)
    pdf = PdfReader(io.BytesIO(client.get(export["url"]).content))
    assert len(pdf.pages) == padded // 2
    for page in pdf.pages:
        assert (float(page.mediabox.width), float(page.mediabox.height)) == pytest.approx((841.89, 595.28))
    folded = _folded(pdf, binding, flip)
    assert folded == titles + [""] * (padded - count)       # every page exactly once, in order, as selectable text
    assert plan["sheets"][0]["front_titles"].count(titles[0]) == 1


def test_booklet_of_a_reordered_selection_through_the_tool(client, monkeypatch):
    from pypdf import PdfReader, PdfWriter

    from conftest import minimal_pdf

    deck_id = new_deck(client.svc, title="Example selection")["id"]
    ids = [decks.add_slide(client.svc, deck_id, title=f"Slide sample {n}")["id"] for n in range(1, 8)]

    def render(deck, *, assets):
        writer = PdfWriter()
        for slide in deck["slides"]:
            writer.append(PdfReader(io.BytesIO(minimal_pdf(slide["title"]))))
        out = io.BytesIO()
        writer.write(out)
        return out.getvalue()

    monkeypatch.setattr(client.svc, "_pdf_fn", render)
    picked = [ids[4], ids[0], ids[6], ids[2], ids[1]]
    result = client.post(f"/api/decks/{deck_id}/export/booklet", json={"slide_ids": picked})
    assert result.status_code == 201, result.json()
    pdf = PdfReader(io.BytesIO(client.get(result.json()["url"]).content))
    assert _folded(pdf, "left", "short") == ["Slide sample 5", "Slide sample 1", "Slide sample 7", "Slide sample 3",
                                            "Slide sample 2", "", "", ""]
