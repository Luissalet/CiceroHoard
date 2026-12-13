"""Print imposition for folded double-sided A4 sheets."""
import io

import pytest
from pypdf import PdfReader, PdfWriter

from cicero_hoard import decks
from cicero_hoard.pdf_handout import booklet_plan
from conftest import minimal_pdf, new_deck


@pytest.mark.parametrize("count", [1, 4, 5, 8, 13, 30])
@pytest.mark.parametrize("binding", ["left", "right"])
def test_fold_and_read(count, binding):
    sheets = booklet_plan(count, binding)["sheets"]
    assert len(sheets) == (count + 3) // 4
    first = 1 if binding == "left" else 0
    reading = []
    for sheet in sheets:
        reading.extend([sheet["front"][first], sheet["back"][1 - first]])
    for sheet in reversed(sheets):
        reading.extend([sheet["back"][first], sheet["front"][1 - first]])
    assert reading == list(range(1, count + 1)) + [None] * (-count % 4)


def test_preview_is_read_only_and_export_matches(client, monkeypatch):
    deck = new_deck(client.svc)["id"]
    for i in range(1, 9):
        decks.add_slide(client.svc, deck, title=f"Panel {i}")
    ids = [s["id"] for s in decks.deck_view(client.svc, deck)["slides"]]
    selected = [ids[n - 1] for n in (6, 8, 1, 3, 5)]
    url = f"/api/decks/{deck}/export/booklet"
    body = {"binding": "right", "slide_ids": selected}
    history = f"/api/decks/{deck}/exports"
    old = client.get(history).json()
    renders = []

    def render(data, *, assets):
        writer = PdfWriter()
        renders.append([s["id"] for s in data["slides"]])
        for slide in data["slides"]:
            writer.append(PdfReader(io.BytesIO(minimal_pdf(slide["title"]))))
        out = io.BytesIO()
        writer.write(out)
        return out.getvalue()

    monkeypatch.setattr(client.svc, "_pdf_fn", render)
    preview = client.post(url+"/preview", json=body).json()
    assert preview["booklet"]["sheets"] == [
        {"sheet": 1, "front": [1, None], "back": [None, 2]},
        {"sheet": 2, "front": [3, None], "back": [5, 4]},
    ]
    assert not renders and old == client.get(history).json()
    result = client.post(url, json=body)
    assert result.status_code == 201
    export = result.json()
    for key in ("slide_ids", "flip", "binding"):
        assert preview["booklet"][key] == export["booklet"][key]
    for s, t in zip(preview["booklet"]["sheets"], export["booklet"]["sheets"], strict=True):
        assert all(t[k] == v for k, v in s.items())
    assert renders == [selected]
    pdf = PdfReader(io.BytesIO(client.get(export["url"]).content))
    assert len(pdf.pages) == 4
    assert all(p.mediabox.width > p.mediabox.height for p in pdf.pages)
    assert [" ".join(p.extract_text().split()) for p in pdf.pages] == [
        "Panel 6", "Panel 8", "Panel 1", "Panel 5 Panel 3",
    ]
    assert ids == [s["id"] for s in decks.deck_view(client.svc, deck)["slides"]]


@pytest.mark.parametrize("body", [
    {"flip": "bottom"},
    {"slide_ids": []},
    {"slide_ids": ["one", "one"]},
    {"binding": "bottom"},
])
def test_invalid_booklet(client, body):
    deck = new_deck(client.svc)["id"]
    assert client.post(f"/api/decks/{deck}/export/booklet", json=body).status_code in (400, 422)
