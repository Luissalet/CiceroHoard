"""Family deliveries use native editable records and preserve exact references."""

import io

from PIL import Image

from cicero_hoard import family_delivery
from cicero_hoard.util import sha256_hex


def image_bytes(color="navy"):
    buffer = io.BytesIO()
    Image.new("RGB", (4, 3), color).save(buffer, format="PNG")
    return buffer.getvalue()


def sample_asset(content, revision="figure-7", locator="figure:2"):
    return {"file": {"uri": "hoard://atlas/file/sample-figure", "locator": locator, "revision": revision},
            "mime": "image/png", "size_bytes": len(content), "sha256": sha256_hex(content)}


def sample_envelope(payload, request="deck-demo-1"):
    return {"v": 1, "request_id": request, "flow_id": "sample-flow",
            "origin": {"uri": "hoard://writer/project/sample", "locator": "section:2", "revision": "writer-4"},
            "scope": {"sphere": "work", "project": "sample"},
            "project": {"uri": "hoard://atlas/project/sample", "revision": "project-1"}, "payload": payload}


def test_receive_sections_with_figures_and_exact_citations(client, monkeypatch):
    image = image_bytes()
    figure = sample_asset(image)
    cite = {"source": {"uri": "hoard://nightingale/chart/sample", "locator": "row:4", "revision": "data-5"},
            "excerpt": "The example recorded 12 points."}
    calls = []

    def proxy(app, tool, args, timeout=30):
        calls.append((app, tool, args))
        return {"ok": True, "result": {"state": "available", "download_url": "/api/files/sample-figure/download", "filename": "sample.png"}}

    monkeypatch.setattr(client.svc, "family_call", proxy)
    monkeypatch.setattr(family_delivery.fam_open, "apps", lambda: {"atlas": {"url": "http://localhost"}})
    monkeypatch.setattr(family_delivery, "urlopen", lambda *args, **kwargs: io.BytesIO(image))
    sections = [
        {"key": str(n), "heading": f"Sample section {n}", "body": "Measured 12 points.",
         "citations": [cite], "figures": [figure] if n == 2 else []}
        for n in range(1, 4)
    ]
    args = sample_envelope({"sections": sections, "deck_title": "Sample evidence deck"})
    receipt = client.post("/api/decks/family-sections", json=args).json()
    assert receipt["status"] == "done" and len(receipt["outputs"]) == 3
    assert receipt["details"]["origin"] == args["origin"]
    assert client.post("/api/decks/family-sections", json=args).json() == receipt
    assert client.get("/api/family/deliveries/deck-demo-1").json() == receipt
    assert len(calls) == 1 and calls[0][2]["revision"] == "figure-7"
    deck = client.get("/api/decks/" + receipt["details"]["deck_id"]).json()
    assert [slide["title"] for slide in deck["slides"]] == [section["heading"] for section in sections]
    assert deck["sources"][0]["origin_quote"] == cite
    assert deck["slides"][1]["sources"] == [deck["sources"][0]["id"]]
    block = deck["slides"][1]["blocks"][1]
    figure_row = client.svc.db.one("SELECT asset FROM family_figures WHERE block_id = ?", (block["id"],))
    assert "figure:2" in figure_row["asset"]
    assert client.get(f"/api/assets/{block['asset_id']}").content == image
