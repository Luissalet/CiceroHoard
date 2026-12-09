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


def test_family_style_creates_an_editable_variant_of_the_exact_base(client):
    from cicero_hoard import decks

    base = client.post("/api/decks", json={"title": "Sample style base", "language": "en"}).json()
    slide = decks.add_slide(client.svc, base["id"], title="Sample opening", notes="Keep these notes.")
    route = f"/api/decks/{base['id']}"
    target = client.get(route + "/family-ref").json()
    payload = {"target": target, "base_revision": target["revision"],
               "palette": ["#e6f4f3", "#eeeeee", "#222222"], "typefaces": ["Arial", "Calibri"]}
    envelope = sample_envelope(payload, "style-sample")
    envelope["origin"] = {"uri": "hoard://vitruvius/project/sample-style", "revision": "style-2"}
    done = client.post(route + "/family-style", json=envelope).json()
    assert done["status"] == "done" and done["result"]["uri"] != target["uri"]
    variant = client.get("/api/decks/" + done["details"]["deck_id"]).json()
    assert variant["theme_def"]["colors"]["background"] == "#e6f4f3"
    assert variant["theme_def"]["fonts"] == {"heading": "Arial", "body": "Calibri"}
    assert variant["slides"][0]["notes"] == "Keep these notes." and variant["slides"][0]["id"] != slide["id"]
    assert client.post(route + "/family-style", json=envelope).json() == done
    assert client.get(route).json()["theme"] == base["theme"]
    client.patch(f"{route}/slides/{slide['id']}", json={"notes": "A newer note."})
    stale = client.post(route + "/family-style", json={**envelope, "request_id": "style-stale"}).json()
    assert stale["code"] == "revision_unavailable"
    assert client.get(f"{route}/slides/{slide['id']}").json()["notes"] == "A newer note."


def test_family_sends_prepare_native_material_and_keep_destination_receipts(client, monkeypatch):
    from cicero_hoard import decks, family_outbox

    deck_id = client.post("/api/decks", json={"title": "Sample send"}).json()["id"]
    first = decks.add_slide(client.svc, deck_id, title="Sample opening")
    second = decks.add_slide(client.svc, deck_id, title="Sample close")
    data = b"sample rendition"
    monkeypatch.setattr(family_outbox, "_pdf", lambda *args: data)
    monkeypatch.setattr(family_outbox, "_pngs", lambda svc, deck: [image_bytes() for _ in deck["slides"]])
    calls, registrations = [], []

    def proxy(app, tool, args, timeout):
        if tool == "atlas_file_upload":
            return {"ok": True, "result": {"written": args["size"]}}
        if tool == "register_work_file":
            registrations.append(args)
            result = {"uri": "hoard://atlas/file/sample-" + str(len(registrations)), "revision": args["payload"]["sha256"]}
            return {"ok": True, "result": {"status": "done", "result": result}}
        calls.append((app, tool, args))
        return {"ok": True, "result": {
            "status": "done", "request_id": args["request_id"], "outputs": [],
            "result": {"uri": f"hoard://{app}/record/sample", "locator": "part:2", "revision": "record-3"},
            "details": {},
        }}

    monkeypatch.setattr(client.svc, "family_call", proxy)
    route = f"/api/decks/{deck_id}/family-sends"
    project = {"uri": "hoard://atlas/project/sample", "revision": "project-3"}
    for destination in ("archive", "campaign", "production"):
        payload = {"destination": destination, "project": project, "request_id": f"sample-{destination}",
                   "dossier": {"uri": "hoard://kafka/dossier/sample", "revision": "dossier-4"}}
        result = client.post(route, json=payload).json()
        assert result["status"] == "done"
        assert client.post(route, json=payload).json() == result
        assert client.post(route + "/" + payload["request_id"] + "/retry").json() == result

    archive, campaign, production = calls
    assert [entry[1] for entry in calls] == ["archive_revision", "campaign_draft_from_asset", "production_from_board"]
    assert archive[2]["payload"]["rendered"]["sha256"] == sha256_hex(data)
    assert campaign[2]["payload"]["creative"]["uri"] == "hoard://cicero/slide/" + first["id"]
    assert [shot["source"]["uri"] for shot in production[2]["payload"]["shots"]] == [
        "hoard://cicero/slide/" + first["id"], "hoard://cicero/slide/" + second["id"],
    ]
    assert len(registrations) == 4
    receipts = [item["receipt"] for item in client.get(route).json()["items"]]
    assert len(receipts) == 3 and all(item["result"]["locator"] == "part:2" for item in receipts)
