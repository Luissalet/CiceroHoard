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


def test_update_family_figure_keeps_slide_notes_and_composition(client, monkeypatch):
    from cicero_hoard import decks

    deck_id = client.post("/api/decks", json={"title": "Sample figure deck"}).json()["id"]
    existing = decks.add_asset(client.svc, deck_id, image_bytes(), "initial.png")
    frame = [0.2, 0.1, 0.5, 0.6]
    slide = decks.add_slide(client.svc, deck_id, title="Sample figure", notes="Keep the explanation.",
                           blocks=[{"id": "sample-visual", "type": "image", "asset_id": existing["asset_id"],
                                    "caption": "Keep the caption", "frame": frame}])
    replacement = image_bytes("lime")
    monkeypatch.setattr(family_delivery, "download", lambda svc, asset: (replacement, "replacement.png"))
    figure = sample_asset(replacement, "figure-8", "figure:3")
    payload = {"target": family_delivery.slide_ref(slide), "block_id": "sample-visual", "figure": figure}
    args = sample_envelope(payload, "figure-sample")
    route = f"/api/decks/{deck_id}/slides/{slide['id']}"
    receipt = client.post(route + "/family-figures", json=args).json()
    assert receipt["status"] == "done" and receipt["result"]["revision"] == "2"
    assert client.post(route + "/family-figures", json=args).json() == receipt
    updated = client.get(route).json()
    assert updated["notes"] == slide["notes"] and updated["title"] == slide["title"]
    block = updated["blocks"][0]
    assert block["id"] == "sample-visual" and block["frame"] == frame and block["caption"] == "Keep the caption"
    assert client.get(f"/api/assets/{block['asset_id']}").content == replacement
    assert client.get(route + "/family-figures").json()["items"][0]["asset"] == figure


    chart = decks.add_slide(client.svc, deck_id, title="Sample chart", notes="Keep the chart notes.", blocks=[{
        "id": "sample-chart", "type": "chart", "chart": "bar", "title": "Keep the chart title", "frame": frame,
        "categories": ["Before"], "series": [{"name": "Sample", "values": [4], "color": "#223344"}],
    }])
    chart_data = b'{"categories":["After"],"series":[{"name":"Sample","values":[7]}]}'
    monkeypatch.setattr(family_delivery, "download", lambda svc, asset: (chart_data, "sample-chart.json"))
    chart_asset = {**sample_asset(chart_data, "chart-2"), "mime": "application/json"}
    chart_payload = {"target": family_delivery.slide_ref(chart), "block_id": "sample-chart", "figure": chart_asset}
    chart_route = f"/api/decks/{deck_id}/slides/{chart['id']}"
    done = client.post(chart_route + "/family-figures", json=sample_envelope(chart_payload, "chart-sample")).json()
    assert done["status"] == "done"
    chart_view = client.get(chart_route).json()
    assert chart_view["notes"] == chart["notes"] and chart_view["sources"]
    assert chart_view["blocks"][0]["frame"] == frame and chart_view["blocks"][0]["title"] == "Keep the chart title"
    assert chart_view["blocks"][0]["series"] == [{"name": "Sample", "values": [7.0], "color": "#223344"}]


def test_slide_evidence_matches_cited_numbers_and_keeps_visual_provenance(client):
    from cicero_hoard import decks
    from cicero_hoard.util import jdump

    deck_id = client.post("/api/decks", json={"title": "Sample evidence"}).json()["id"]
    cited = decks.add_source_text(client.svc, deck_id, "Sample citation", "The count was 12.")
    decks.add_source_text(client.svc, deck_id, "Another source", "There were 88 units.")
    quote = {"source": {"uri": "hoard://writer/document/sample", "locator": "line:88", "revision": "doc-5"},
             "excerpt": "The count was 12."}
    client.svc.db.execute("INSERT INTO family_quotes VALUES (?, ?)", (cited["id"], jdump(quote)))
    slide = decks.add_slide(client.svc, deck_id, title="Example", sources=[cited["id"]], blocks=[
        {"type": "text", "text": "The value was 12 and the comparison was 88."},
        {"type": "chart", "id": "sample-chart", "categories": ["Sample"],
         "series": [{"name": "Example", "values": [7]}]},
    ])
    figure = sample_asset(image_bytes(), "figure-6")
    client.svc.db.execute("INSERT INTO family_figures VALUES (?, ?, ?)", (slide["id"], "sample-chart", jdump(figure)))
    result = client.get(f"/api/decks/{deck_id}/slides/{slide['id']}/evidence").json()
    assert result["numbers"] == [{"value": "12", "source_ids": [cited["id"]]},
                                 {"value": "88", "source_ids": []}, {"value": "7", "source_ids": []}]
    assert result["sources"][0]["origin"] == quote["source"]
    assert result["sources"][0]["address"] == "hoard://writer/document/sample#line:88"
    assert result["visuals"][0]["asset"] == figure


def test_family_send_uses_only_the_chosen_slides_and_their_citations(client, monkeypatch):
    from cicero_hoard import decks, family_outbox

    deck_id = client.post("/api/decks", json={"title": "Sample selection send"}).json()["id"]
    cited = decks.add_source_text(client.svc, deck_id, "Sample citation", "The count was 12.")
    other = decks.add_source_text(client.svc, deck_id, "Excluded citation", "The count was 88.")
    first = decks.add_slide(client.svc, deck_id, title="Sample opening", sources=[cited["id"]])
    decks.add_slide(client.svc, deck_id, title="Excluded slide", sources=[other["id"]])
    third = decks.add_slide(client.svc, deck_id, title="Sample results")
    rendered, payloads = [], []

    def pdf(svc, deck):
        rendered.append([(slide["id"], slide["position"]) for slide in deck["slides"]])
        return b"sample revision"

    def pngs(svc, deck):
        rendered.append([(slide["id"], slide["position"]) for slide in deck["slides"]])
        return [image_bytes() for slide in deck["slides"]]

    def upload(svc, project_id, envelope, record, index):
        return {"file": {"uri": f"hoard://atlas/file/sample-{index}", "revision": "bytes"},
                **{key: record[key] for key in ("mime", "sha256", "size_bytes")}}

    def proxy(app, tool, args, timeout):
        payloads.append(args["payload"])
        return {"ok": True, "result": {"status": "done", "request_id": args["request_id"],
                                       "result": {"uri": f"hoard://{app}/record/sample", "revision": "sample"}}}

    monkeypatch.setattr(family_outbox, "_pdf", pdf)
    monkeypatch.setattr(family_outbox, "_pngs", pngs)
    monkeypatch.setattr(family_outbox, "_upload", upload)
    monkeypatch.setattr(client.svc, "family_call", proxy)
    route = f"/api/decks/{deck_id}/family-sends"
    selection = [third["id"], first["id"]]
    request = {"project": {"uri": "hoard://atlas/project/sample", "revision": "project"},
               "dossier": {"uri": "hoard://kafka/dossier/sample", "revision": "dossier"}, "slide_ids": selection}
    for target in ("archive", "campaign", "production"):
        assert client.post(route, json={**request, "destination": target}).json()["status"] == "done"
    assert rendered == [[(third["id"], 1), (first["id"], 2)], [(third["id"], 1)], [(third["id"], 1), (first["id"], 2)]]
    assert [citation["excerpt"] for citation in payloads[0]["citations"]] == ["The count was 12."]
    assert payloads[1]["creative"]["uri"].endswith(third["id"])
    assert [shot["key"] for shot in payloads[2]["shots"]] == selection
    assert all(item["slide_ids"] == selection for item in client.get(route).json()["items"])


def test_renew_figure_from_an_atlas_address_resolves_the_available_revision(client, monkeypatch):
    from cicero_hoard import decks

    deck_id = client.post("/api/decks", json={"title": "Sample Atlas figure"}).json()["id"]
    existing = decks.add_asset(client.svc, deck_id, image_bytes(), "initial.png")
    slide = decks.add_slide(client.svc, deck_id, notes="Keep the explanation.",
                           blocks=[{"id": "sample-visual", "type": "image", "asset_id": existing["asset_id"]}])
    replacement = image_bytes("lime")
    revision = "sha256:" + sha256_hex(replacement)
    address = "hoard://atlas/file/sample-figure"
    calls = []

    def proxy(app, tool, args, timeout=30):
        calls.append((tool, args.get("revision")))
        result = {"state": "available", "ref": {"uri": address, "revision": revision},
                  "download_url": "/api/files/sample-figure/download", "filename": "sample.png", "size_bytes": len(replacement)}
        return {"ok": True, "result": result}

    monkeypatch.setattr(client.svc, "family_call", proxy)
    monkeypatch.setattr(family_delivery.fam_open, "apps", lambda: {"atlas": {"url": "http://localhost"}})
    monkeypatch.setattr(family_delivery, "urlopen", lambda *args, **kwargs: io.BytesIO(replacement))
    payload = {"target": family_delivery.slide_ref(slide), "block_id": "sample-visual",
               "figure": {"uri": address + "#figure:4"}}
    args = sample_envelope(payload, "sample-address")
    route = f"/api/decks/{deck_id}/slides/{slide['id']}/family-figures"
    receipt = client.post(route, json=args).json()
    assert receipt["status"] == "done"
    assert receipt["details"]["figure"]["file"] == {"uri": address, "locator": "figure:4", "revision": revision}
    assert client.post(route, json=args).json() == receipt
    assert calls == [("atlas_file_revision", None), ("atlas_file_download", revision)]
    updated = decks.get_slide(client.svc, deck_id, slide["id"])
    assert updated["notes"] == slide["notes"]
    assert client.get(f"/api/assets/{updated['blocks'][0]['asset_id']}").content == replacement


def test_list_confirmed_receipts_reopens_the_sections_of_a_deck(client):
    sections = [{"key": str(n), "heading": f"Invented section {n}", "body": "Example.",
                 "citations": [], "figures": []} for n in range(1, 4)]
    args = sample_envelope({"sections": sections, "deck_title": "Invented review"}, "history-sample")
    assert client.get("/api/family/deliveries").json() == {"items": [], "next_offset": None}
    receipt = client.post("/api/decks/family-sections", json=args).json()
    deck_id = receipt["details"]["deck_id"]
    result = client.get("/api/family/deliveries", params={"deck_id": deck_id}).json()
    row, = result["items"]
    assert row["kind"] == "sections" and row["request_id"] == "history-sample"
    assert row["origin"] == args["origin"] and row["result"] == receipt["result"]
    assert row["sections"][1]["heading"] == sections[1]["heading"]
    assert row["sections"][1]["slide_ids"] == receipt["details"]["sections"][1]["slide_ids"]
    assert client.get("/api/family/deliveries", params={"deck_id": "unrelated"}).json()["items"] == []


def test_create_editable_style_variant_from_family_design_system(client, monkeypatch):
    from cicero_hoard import decks

    base = client.post("/api/decks", json={"title": "Invented design deck", "language": "en"}).json()
    decks.add_slide(client.svc, base["id"], title="Opening", notes="Retain these notes.")
    colors = {"background": "#151617", "surface": "#252627", "text": "#ffffff", "muted": "#cccccc", "accent": "#99ddef"}
    roles = {"dark": colors, "fonts": {"heading": "Arial", "body": "Calibri"}}

    def proxy(app, tool, args):
        assert (app, tool, args) == ("vitruvius", "tokens_get", {"id": "sample-design"})
        return {"ok": True, "result": {"name": "Sample design", "roles": roles}}

    monkeypatch.setattr(client.svc, "family_call", proxy)
    route = f"/api/decks/{base['id']}"
    choice = {"tokens_id": "sample-design", "mode": "dark"}
    receipt = client.post(route + "/style-variant", json=choice).json()
    assert receipt["status"] == "done" and receipt["details"]["target"] == client.get(route + "/family-ref").json()
    assert receipt["details"]["origin"]["uri"] == "hoard://vitruvius/tokens/sample-design"
    assert client.post(route + "/style-variant", json=choice).json() == receipt
    variant = client.get("/api/decks/" + receipt["details"]["deck_id"]).json()
    assert variant["theme_def"]["colors"]["background"] == "#151617"
    assert variant["theme_def"]["fonts"] == {"heading": "Arial", "body": "Calibri"}
    assert variant["slides"][0]["notes"] == "Retain these notes."
    assert client.get("/api/family/deliveries", params={"deck_id": base["id"]}).json()["items"][0]["result"] == receipt["result"]


def test_atlas_revision_history_uses_the_registered_address(client, monkeypatch):
    address = "hoard://atlas/file/sample-figure#panel%3A2"
    earlier, current = "sha256:" + "1" * 64, "sha256:" + "2" * 64
    history = [{"seq": 2, "revision": current, "size": 24}, {"seq": 1, "revision": earlier, "size": 20}]

    def proxy(app, tool, args):
        assert (app, tool) == ("atlas", "atlas_file_revision")
        assert args["file_id"] == "sample-figure" and "revision" not in args
        return {"ok": True, "result": {"ref": {"uri": address.split("#")[0], "revision": current},
                                       "current": current, "history": history}}

    monkeypatch.setattr(client.svc, "family_call", proxy)
    response = client.get("/api/family/atlas-file-revisions", params={"uri": address})
    assert response.status_code == 200 and response.json() == {"current": current, "items": history}


def test_section_handoff_creates_a_native_chart_with_exact_citation(client, monkeypatch):
    data = b'{"chart":"bar","categories":["Sample A"],"series":[{"name":"Count","values":[12]}]}'
    figure = {**sample_asset(data), "mime": "application/json"}
    monkeypatch.setattr(family_delivery, "download", lambda svc, asset: (data, "sample-chart.json"))
    sections = [{"key": str(n), "heading": f"Sample {n}", "body": "Measured counts.", "citations": [],
                 "figures": [figure] if n == 2 else []} for n in range(1, 4)]
    receipt = client.post("/api/decks/family-sections", json=sample_envelope(
        {"sections": sections, "deck_title": "Sample editable charts"})).json()
    assert receipt["status"] == "done"
    route = "/api/decks/" + receipt["details"]["deck_id"]
    slides = client.get(route).json()["slides"]
    assert [slide["title"] for slide in slides] == ["Sample 1", "Sample 2", "Sample 3"]
    visual = slides[1]["blocks"][1]
    assert visual["type"] == "chart" and visual["series"][0]["values"] == [12]
    assert not slides[0]["sources"] and not slides[2]["sources"]
    result = client.get(f"{route}/slides/{slides[1]['id']}/evidence").json()
    assert {"value": "12", "source_ids": slides[1]["sources"]} in result["numbers"]
    assert result["sources"][0]["origin"] == figure["file"]
    assert result["visuals"][0]["asset"] == figure


def test_restoring_a_slide_recovers_the_figure_and_its_original_reference(client, monkeypatch):
    from cicero_hoard.util import jdump, jload

    first, second = image_bytes("navy"), image_bytes("orange")
    earlier = sample_asset(first, "figure-original", "panel:1")
    latest = sample_asset(second, "figure-new", "panel:2")
    monkeypatch.setattr(family_delivery, "download", lambda svc, asset: (
        (first, "initial.png") if asset.file.revision == "figure-original" else (second, "renewed.png")))
    section = {"key": "sample", "heading": "Example", "body": "Measured counts.", "citations": [], "figures": [earlier]}
    receipt = client.post("/api/decks/family-sections", json=sample_envelope(
        {"sections": [section], "deck_title": "Sample restored visuals"}, "sample-revision-import")).json()
    deck_id = receipt["details"]["deck_id"]
    slide_id = receipt["details"]["sections"][0]["slide_ids"][0]
    route = f"/api/decks/{deck_id}/slides/{slide_id}"
    svc = client.svc
    initial = svc.db.one("SELECT snapshot FROM revisions WHERE slide_id = ? AND revision = 1", (slide_id,))
    snapshot = jload(initial["snapshot"], {})
    block = snapshot["blocks"][1]
    assert snapshot.pop("family_figures")[0]["asset"] == earlier
    svc.db.execute("UPDATE revisions SET snapshot = ? WHERE slide_id = ? AND revision = 1", (jdump(snapshot), slide_id))
    result = client.post(route + "/family-figures", json=sample_envelope({
        "target": {"uri": f"hoard://cicero/slide/{slide_id}", "revision": "1"}, "figure": latest, "block_id": block["id"],
    }, "sample-revision-renew")).json()
    assert result["status"] == "done"
    comparison = client.get(route + "/revisions/1/compare").json()
    assert comparison["before"]["family_figures"][0]["asset"]["file"] == earlier["file"]
    assert comparison["current"]["family_figures"][0]["asset"]["file"] == latest["file"]
    restored = client.post(route + "/revert", json={"revision": 1}).json()
    assert restored["blocks"][1]["asset_id"] == block["asset_id"]
    assert client.get(route + "/family-figures").json()["items"][0]["asset"] == earlier


def test_search_atlas_project_files_returns_names_and_openable_addresses(client, monkeypatch):
    example = {"id": "sample-file", "title": "Sample numbers.json", "exists": True,
               "uri": "hoard://atlas/file/sample-file"}

    def proxy(app, tool, args):
        assert (app, tool) == ("atlas", "atlas_files_search")
        assert args == {"project_id": "sample-project", "query": "numbers", "offset": 12, "limit": 12}
        return {"ok": True, "result": {"files": [example], "has_more": True}}

    monkeypatch.setattr(client.svc, "family_call", proxy)
    result = client.get("/api/family/atlas-project-files", params={
        "project": "hoard://atlas/project/sample-project", "query": "numbers", "offset": 12,
    }).json()
    assert result == {"items": [{"uri": example["uri"], "title": example["title"], "present": True}], "next_offset": 24}


def test_insert_family_chart_preserves_the_slide_and_keeps_its_source(client, monkeypatch):
    from cicero_hoard import decks

    deck_id = client.post("/api/decks", json={"title": "Sample insertion"}).json()["id"]
    slide = decks.add_slide(client.svc, deck_id, title="Example", notes="Retain these notes.",
                           blocks=[{"type": "text", "text": "Example caption"}])
    data = b'{"categories":["Count"],"series":[{"name":"Sample","values":[24]}]}'
    figure = {**sample_asset(data), "mime": "application/json"}
    monkeypatch.setattr(family_delivery, "download", lambda svc, asset: (data, "example.json"))
    path = f"/api/decks/{deck_id}/slides/{slide['id']}"
    payload = {"target": {"uri": f"hoard://cicero/slide/{slide['id']}", "revision": "1"}, "figure": figure}
    request = sample_envelope(payload, "sample-add")
    request.pop("project")
    receipt = client.post(path + "/family-figures/add", json=request).json()
    assert receipt["status"] == "done" and receipt["result"]["revision"] == "2"
    assert client.post(path + "/family-figures/add", json=request).json() == receipt
    updated = decks.get_slide(client.svc, deck_id, slide["id"])
    assert updated["notes"] == slide["notes"] and updated["blocks"][0] == slide["blocks"][0]
    assert len(updated["blocks"]) == 2 and updated["blocks"][1]["series"][0]["values"] == [24]
    evidence = client.get(path + "/evidence").json()
    assert evidence["visuals"][0]["asset"] == figure
    assert evidence["sources"][0]["origin"] == figure["file"]


def test_cite_family_passage_attaches_the_existing_locator_to_a_slide(client):
    from cicero_hoard import decks

    deck_id = client.post("/api/decks", json={"title": "Sample citation"}).json()["id"]
    slide = decks.add_slide(client.svc, deck_id, title="Measured 42 points", notes="Retain these notes.")
    path = f"/api/decks/{deck_id}/slides/{slide['id']}"
    passage = {"uri": "hoard://writer/project/sample#section:4", "title": "Example source",
               "text": "The example recorded 42 points.", "expected_revision": 1}
    cited = client.post(path + "/family-citations", json=passage).json()
    assert cited["slide"]["notes"] == slide["notes"]
    assert cited["slide"]["sources"] == [cited["source"]["id"]]
    result = client.get(path + "/evidence").json()
    assert result["numbers"] == [{"value": "42", "source_ids": cited["slide"]["sources"]}]
    assert result["sources"][0]["address"] == passage["uri"]
    replay = client.post(path + "/family-citations", json={**passage, "expected_revision": 2}).json()
    assert replay["slide"]["revision"] == 2 and replay["source"]["id"] == cited["source"]["id"]


def test_repeat_send_reuses_the_destination_with_the_current_slide_order(client, monkeypatch):
    from cicero_hoard import decks, family_outbox

    deck_id = client.post("/api/decks", json={"title": "Sample repeat"}).json()["id"]
    first = decks.add_slide(client.svc, deck_id, title="Example opening")["id"]
    second = decks.add_slide(client.svc, deck_id, title="Example close")["id"]
    orders, delivered = [], []

    def pdf(svc, deck):
        orders.append([slide["id"] for slide in deck["slides"]])
        return b"sample rendition"

    def proxy(svc, app, tool, args, reason):
        if tool == "archive_revision":
            delivered.append(args)
            return {"status": "done", "request_id": args["request_id"], "outputs": [],
                    "result": {"uri": f"hoard://kafka/document/sample-{len(delivered)}", "revision": "doc-1"}, "details": {}}
        raise AssertionError(tool)

    monkeypatch.setattr(family_outbox, "_pdf", pdf)
    monkeypatch.setattr(family_outbox, "_proxy", proxy)
    monkeypatch.setattr(family_outbox, "_upload", lambda *args: {"file": {"uri": "hoard://atlas/file/sample", "revision": "r1"}})
    route = f"/api/decks/{deck_id}/family-sends"
    project = {"uri": "hoard://atlas/project/sample", "revision": "project-3"}
    dossier = {"uri": "hoard://kafka/dossier/sample", "revision": "dossier-4"}
    initial = client.post(route, json={"destination": "archive", "project": project, "dossier": dossier,
                                      "slide_ids": [first, second]}).json()
    assert initial["status"] == "done"
    repeat_route = route + "/" + initial["request_id"] + "/repeat"
    repeat = client.post(repeat_route, json={"slide_ids": [second, first]}).json()
    assert repeat["status"] == "done" and repeat["request_id"] != initial["request_id"]
    assert client.post(repeat_route, json={"slide_ids": [second, first]}).json() == repeat
    assert orders == [[first, second], [second, first]]
    assert delivered[1]["project"] == project and delivered[1]["payload"]["dossier"] == dossier
    assert delivered[1]["payload"]["previous"] == initial["result"]


def test_append_family_sections_preserves_the_deck_order_and_exact_citations(client):
    from cicero_hoard import decks

    deck_id = client.post("/api/decks", json={"title": "Sample append"}).json()["id"]
    first = decks.add_slide(client.svc, deck_id, title="Example opening", notes="Retain these notes.")
    last = decks.add_slide(client.svc, deck_id, title="Example close")
    route = f"/api/decks/{deck_id}"
    target = client.get(route + "/family-ref").json()
    citation = {"source": {"uri": "hoard://writer/project/sample", "locator": "section:7", "revision": "doc-3"},
                "excerpt": "Example count: 36."}
    sections = [{"key": key, "heading": title, "body": "Example count: 36.", "citations": [citation], "figures": []}
                for key, title in [("alpha", "Sample Alpha"), ("beta", "Sample Beta")]]
    request = sample_envelope({"target": target, "after_slide_id": first["id"], "sections": sections}, "sample-append")
    receipt = client.post(route + "/family-sections", json=request).json()
    assert receipt["status"] == "done" and len(receipt["outputs"]) == 2
    assert client.post(route + "/family-sections", json=request).json() == receipt
    slides = client.get(route).json()["slides"]
    assert [slide["title"] for slide in slides] == ["Example opening", "Sample Alpha", "Sample Beta", "Example close"]
    assert slides[0]["notes"] == first["notes"] and slides[-1]["id"] == last["id"]
    assert receipt["details"]["open_url"].endswith("?slide=" + slides[1]["id"])
    data = client.get(f"{route}/slides/{slides[1]['id']}/evidence").json()
    assert data["sources"][0]["origin"] == citation["source"]


def test_create_editable_slides_from_selected_family_passages_with_exact_links(client):
    passages = [{"uri": "hoard://writer/project/sample#section:4", "title": "Sample second", "text": "The example recorded 42 points."},
                {"uri": "hoard://writer/project/sample#section:2", "title": "Sample first", "text": "The example recorded 24 points."}]
    answer = client.post("/api/decks/family-passages", json={"title": "Example review", "passages": passages, "as_slides": True})
    assert answer.status_code == 201
    result = answer.json()
    slides = result["deck"]["slides"]
    assert result["slide_ids"] == [slide["id"] for slide in slides]
    for slide, passage, source in zip(slides, passages, result["sources"], strict=True):
        assert slide["title"] == passage["title"] and slide["blocks"][0]["text"] == passage["text"]
        assert slide["sources"] == [source["id"]] and source["origin_uri"] == passage["uri"]


def test_section_origin_is_available_on_a_received_slide_without_citations(client):
    section = {"key": "sample", "heading": "Example heading", "body": "Example text.", "citations": [], "figures": []}
    request = sample_envelope({"sections": [section], "deck_title": "Example source"}, "sample-received-origin")
    receipt = client.post("/api/decks/family-sections", json=request).json()
    slide_id = receipt["details"]["sections"][0]["slide_ids"][0]
    deck_id = receipt["details"]["deck_id"]
    result = client.get(f"/api/decks/{deck_id}/slides/{slide_id}/evidence").json()
    assert result["sources"] == []
    assert result["section_origin"] == {
        "request_id": request["request_id"], "section_key": "sample", "origin": request["origin"],
        "address": request["origin"]["uri"] + "#" + request["origin"]["locator"],
    }


def test_deck_evidence_reports_missing_sources_for_each_slide(client):
    from cicero_hoard import decks

    deck_id = client.post("/api/decks", json={"title": "Sample coverage"}).json()["id"]
    source = decks.add_source_text(client.svc, deck_id, "Sample source", "The sample measured 42 points.")
    opening = decks.add_slide(client.svc, deck_id, title="Example opening", sources=[source["id"]],
                              blocks=[{"type": "text", "text": "The example recorded 42 points."}])
    chart = decks.add_slide(client.svc, deck_id, title="Example visual", blocks=[
        {"type": "chart", "chart": "bar", "title": "Synthetic chart",
         "categories": ["Sample"], "series": [{"name": "Count", "values": [42]}]},
    ])
    result = client.get(f"/api/decks/{deck_id}/evidence").json()["items"]
    assert [row["slide_id"] for row in result] == [opening["id"], chart["id"]]
    assert result[0]["number_count"] == 1 and not result[0]["missing_numbers"]
    assert result[1]["missing_numbers"] == ["42"]
    assert result[1]["missing_visuals"] == [{"position": 1, "kind": "chart", "label": "Synthetic chart"}]


def test_slide_sends_list_the_saved_revision_and_skip_slides_added_after_delivery(client, monkeypatch):
    from cicero_hoard import decks, family_outbox

    deck_id = client.post("/api/decks", json={"title": "Sample outgoing"}).json()["id"]
    shown = decks.add_slide(client.svc, deck_id, title="Example opening")
    monkeypatch.setattr(family_outbox, "_pdf", lambda *args: b"sample rendition")
    monkeypatch.setattr(family_outbox, "_upload", lambda *args: {"file": {"uri": "hoard://atlas/file/sample", "revision": "r1"}})

    def proxy(svc, app, tool, args, reason):
        return {"status": "done", "request_id": args["request_id"], "outputs": [],
                "result": {"uri": "hoard://kafka/document/sample", "revision": "doc-1", "locator": "part:2"}, "details": {}}

    monkeypatch.setattr(family_outbox, "_proxy", proxy)
    route = f"/api/decks/{deck_id}"
    receipt = client.post(route + "/family-sends", json={
        "destination": "archive", "project": {"uri": "hoard://atlas/project/sample", "revision": "p1"},
        "dossier": {"uri": "hoard://kafka/dossier/sample", "revision": "d1"},
    }).json()
    assert receipt["status"] == "done"
    decks.patch_slide(client.svc, deck_id, shown["id"], {"notes": "Draft after sending."})
    later = decks.add_slide(client.svc, deck_id, title="Example added later")
    history = client.get(f"{route}/slides/{shown['id']}/family-sends").json()["items"]
    source = family_delivery.slide_ref(shown)
    preview = {"title": shown["title"], "source": source, "url":
               f"/api/decks/{deck_id}/slides/{shown['id']}/revisions/{shown['revision']}/preview.html?receipt={receipt['request_id']}"}
    assert history == [{"source": source, "destination": "archive", "receipt": receipt, "preview": preview}]
    assert client.get(f"{route}/slides/{later['id']}/family-sends").json()["items"] == []


def test_atlas_catalogue_can_supply_a_figure_replacement_without_a_project(client, monkeypatch):
    from cicero_hoard import decks

    deck_id = client.post("/api/decks", json={"title": "Sample catalogue"}).json()["id"]
    slide = decks.add_slide(client.svc, deck_id, title="Example", notes="Retain these notes.", blocks=[
        {"type": "chart", "chart": "bar", "categories": ["Sample"], "series": [{"name": "Count", "values": [42]}]},
    ])
    file = {"id": "sample-file", "title": "Sample totals.json", "exists": True,
            "uri": "hoard://atlas/file/sample-file", "project": "Sample project"}
    data = b'{"categories":["Sample"],"series":[{"name":"Count","values":[24]}]}'
    revision = "sha256:" + sha256_hex(data)

    def proxy(app, tool, args):
        assert app == "atlas"
        if tool == "atlas_catalogue_search":
            assert args == {"query": "totals", "offset": 0}
            return {"ok": True, "result": {"files": [file], "has_more": False}}
        assert tool == "atlas_file_revision" and args["file_id"] == file["id"]
        return {"ok": True, "result": {"state": "available", "ref": {"uri": file["uri"], "revision": revision},
                                       "filename": file["title"], "size_bytes": len(data)}}

    monkeypatch.setattr(client.svc, "family_call", proxy)
    monkeypatch.setattr(family_delivery, "download", lambda svc, asset: (data, file["title"]))
    result = client.get("/api/family/atlas-files", params={"query": "totals"}).json()
    assert result == {"items": [{"uri": file["uri"], "title": file["title"], "present": True,
                                 "project_title": "Sample project"}], "next_offset": None}
    request = sample_envelope({"target": family_delivery.slide_ref(slide), "block_index": 0,
                               "figure": {"uri": result["items"][0]["uri"]}}, "sample-catalogue")
    request.pop("project")
    receipt = client.post(f"/api/decks/{deck_id}/slides/{slide['id']}/family-figures", json=request).json()
    assert receipt["status"] == "done" and receipt["details"]["figure"]["file"]["revision"] == revision
    assert decks.get_slide(client.svc, deck_id, slide["id"])["notes"] == slide["notes"]


def test_design_system_preview_renders_the_selected_style_without_creating_a_deck(client, monkeypatch):
    from cicero_hoard import custom_themes, decks

    deck_id = client.post("/api/decks", json={"title": "Sample preview"}).json()["id"]
    slide = decks.add_slide(client.svc, deck_id, title="Example opening")
    monkeypatch.setattr(custom_themes, "read_design_system", lambda *args: {"roles": {
        "dark": {"background": "#223344", "surface": "#283848", "text": "#ffffff", "muted": "#bbbbbb",
                 "accent": "#99ddff", "accent2": "#bbddff"},
        "fonts": {"heading": "Arial", "body": "Arial"}, "radius": {"md": 8},
    }})
    route = f"/api/decks/{deck_id}"
    target = client.get(route + "/family-ref").json()
    preview = client.get(route + "/style-variant-preview", params={"tokens_id": "sample", "mode": "dark"}).json()
    assert preview["slide"]["id"] == slide["id"]
    assert preview["source"]["uri"].endswith("/sample")
    assert "#223344" in preview["html"] and "Example opening" in preview["html"]
    assert client.get(route + "/family-ref").json() == target
    assert len(client.get("/api/decks").json()["items"]) == 1


def test_family_link_search_can_link_a_result_with_its_original_locator(client, monkeypatch):
    from cicero_hoard import deck_relations

    deck_id = client.post("/api/decks", json={"title": "Sample relations"}).json()["id"]
    root = f"hoard://cicero/deck/{deck_id}"
    target = "hoard://writer/project/sample"
    hits = [{"uri": root, "title": "Example review"}, {"uri": target, "title": "Example report", "locator": "section:7"}]

    def read(query, **options):
        assert query == "report" and options["with_title"] and options["granularity"] == "document"
        return {"ok": True, "result": {"hits": hits}}

    def link(from_uri, to_uri, rel, **labels):
        assert (from_uri, to_uri, rel, labels["note"]) == (root, target, "presentation_link", "locator:section:7")
        return {"ok": True, "edge": {"from": from_uri, "to": to_uri, "rel": rel, **labels}}

    monkeypatch.setattr(deck_relations.fam_know, "recall", read)
    monkeypatch.setattr(client.svc, "refs_link", link)
    route = f"/api/decks/{deck_id}"
    result = client.get(route + "/family-link-candidates", params={"query": "report"}).json()
    assert result == {"items": [{"uri": target + "#section:7", "label": "Example report"}]}
    stored = client.post(route + "/family-links", json=result["items"][0]).json()
    assert stored["uri"] == target + "#section:7" and stored["label"] == "Example report"


def test_search_received_deliveries_finds_a_section_beyond_the_first_page(client):
    def receive(heading, title, request_id):
        section = {"key": "sample", "heading": heading, "body": "Fictitious notes.", "citations": [], "figures": []}
        return client.post("/api/decks/family-sections", json=sample_envelope(
            {"sections": [section], "deck_title": title}, request_id)).json()

    earlier = receive("Diagnóstico técnico", "Sample results", "sample-history-old")
    for n in range(10):
        receive("Fictitious recent section", f"Sample {n}", f"sample-history-{n}")
    page = client.get("/api/family/deliveries").json()
    assert len(page["items"]) == 10 and page["next_offset"] == 10
    assert all(item["request_id"] != earlier["request_id"] for item in page["items"])
    result = client.get("/api/family/deliveries", params={"query": "diagnostico section:2"}).json()
    assert result["next_offset"] is None
    found, = result["items"]
    assert found["request_id"] == earlier["request_id"]
    assert found["sections"][0]["slide_ids"] == earlier["details"]["sections"][0]["slide_ids"]


def test_direct_slide_send_records_only_the_saved_slide(client, monkeypatch):
    from cicero_hoard import decks, family_outbox

    deck_id = client.post("/api/decks", json={"title": "Sample direct send"}).json()["id"]
    opening = decks.add_slide(client.svc, deck_id, title="Example opening")
    chosen = decks.add_slide(client.svc, deck_id, title="Example chosen", notes="Saved note.")
    transmitted = []
    monkeypatch.setattr(family_outbox, "_pngs", lambda svc, view: [b"synthetic graphic" for slide in view["slides"]])
    monkeypatch.setattr(family_outbox, "_upload", lambda *args: {"file": {"uri": "hoard://atlas/file/sample", "revision": "r1"}})

    def proxy(svc, app, tool, args, reason):
        transmitted.append(args["payload"]["shots"])
        return {"status": "done", "request_id": args["request_id"], "outputs": [],
                "result": {"uri": "hoard://prospero/production/sample", "revision": "prod-1"}, "details": {}}

    monkeypatch.setattr(family_outbox, "_proxy", proxy)
    route = f"/api/decks/{deck_id}/slides"
    receipt = client.post(f"{route}/{chosen['id']}/family-sends", json={
        "destination": "production", "project": {"uri": "hoard://atlas/project/sample", "revision": "p1"},
        "slide_ids": [opening["id"]],
    }).json()
    assert receipt["status"] == "done"
    assert [[shot["source"] for shot in batch] for batch in transmitted] == [[family_delivery.slide_ref(chosen)]]
    assert client.get(f"{route}/{opening['id']}/family-sends").json()["items"] == []
    history = client.get(f"{route}/{chosen['id']}/family-sends").json()["items"]
    assert history[0]["receipt"] == receipt and history[0]["source"] == family_delivery.slide_ref(chosen)


def test_append_searched_passages_as_slides_in_selection_order(client):
    from cicero_hoard import decks

    deck_id = client.post("/api/decks", json={"title": "Sample append"}).json()["id"]
    existing = decks.add_slide(client.svc, deck_id, title="Example opening", notes="Retain these notes.")
    passages = [{"uri": "hoard://writer/project/sample#section:4", "title": "Sample second", "text": "The example recorded 42 points."},
                {"uri": "hoard://writer/project/sample#section:2", "title": "Sample first", "text": "The example recorded 24 points."}]
    route = f"/api/decks/{deck_id}"
    request = {"passages": passages, "batch_key": "sample-append-passages"}
    result = client.post(route + "/family-passages", json=request).json()
    replay = client.post(route + "/family-passages", json=request).json()
    assert replay["replayed"] and replay["slide_ids"] == result["slide_ids"]
    view = client.get(route).json()
    opening, *added = view["slides"]
    assert opening["id"] == existing["id"] and opening["notes"] == existing["notes"]
    assert [slide["id"] for slide in added] == result["slide_ids"]
    sources = {source["id"]: source["origin_uri"] for source in view["sources"]}
    assert [(slide["blocks"][0]["text"], sources[slide["sources"][0]]) for slide in added] == [
        (passage["text"], passage["uri"]) for passage in passages]


def test_atlas_chart_preview_reads_a_sample_of_the_exact_revision(client, monkeypatch):
    address = "hoard://atlas/file/sample-chart"
    content = b'{"title":"Local sample","unit":"items","categories":["A","B","C","D","E","F"],"series":[{"name":"Count","values":[0,1,null,3,4,5]}]}'
    revision = "sha256:" + sha256_hex(content)
    calls = []

    def proxy(app, tool, args):
        calls.append((app, tool, args.get("revision")))
        return {"ok": True, "result": {
            "state": "available", "ref": {"uri": address, "revision": revision},
            "download_url": "/sample-chart/current", "filename": "sample.json", "size_bytes": len(content),
        }}

    monkeypatch.setattr(client.svc, "family_call", proxy)
    monkeypatch.setattr(family_delivery.fam_open, "apps", lambda: {"atlas": {"url": "http://localhost"}})
    monkeypatch.setattr(family_delivery, "urlopen", lambda *args, **kwargs: io.BytesIO(content))

    response = client.get("/api/family/atlas-chart-preview", params={"uri": address + "#chart:2"})
    assert response.status_code == 200
    assert response.json() == {
        "source": {"uri": address, "revision": revision, "locator": "chart:2"}, "title": "Local sample", "unit": "items",
        "point_count": 6, "sample_count": 5, "categories": ["A", "B", "C", "D", "E"],
        "series": [{"name": "Count", "values": [0, 1, None, 3, 4]}],
    }
    assert calls == [("atlas", "atlas_file_revision", None), ("atlas", "atlas_file_download", revision)]
    assert client.svc.db.one("SELECT count(*) AS total FROM family_receipts")["total"] == 0


def test_deck_figure_revisions_compares_each_atlas_file_once(client, monkeypatch):
    from cicero_hoard import decks, visual_provenance

    deck_id = client.post("/api/decks", json={"title": "Sample chart revisions"}).json()["id"]
    source_uri = "hoard://atlas/file/sample-chart"
    current = "sha256:" + "a" * 64
    calls = []

    for index, revision in enumerate(("sha256:" + "b" * 64, current)):
        block = {"id": "sample-chart", "type": "chart", "title": f"Sample {index + 1}",
                 "categories": ["Sample"], "series": [{"name": "Count", "values": [index]}]}
        slide = decks.add_slide(client.svc, deck_id, title=f"Example {index + 1}", blocks=[block])
        visual_provenance.remember(client.svc, slide["id"], slide["blocks"][0], {
            "file": {"uri": source_uri, "revision": revision, "locator": "chart:2"},
            "mime": "application/json", "sha256": revision[7:], "size_bytes": 100,
        })

    def proxy(app, tool, args):
        calls.append((app, tool, args["file_id"]))
        return {"ok": True, "result": {"state": "available", "ref": {"uri": source_uri, "revision": current},
                                       "filename": "sample.json", "size_bytes": 100}}

    monkeypatch.setattr(client.svc, "family_call", proxy)
    response = client.get(f"/api/decks/{deck_id}/figure-revisions")
    assert response.status_code == 200
    older, up_to_date = response.json()["items"]
    assert older["slide_position"] == 1 and older["block_id"] == "sample-chart"
    assert older["source"]["revision"] != older["current_revision"] == current
    assert up_to_date["source"]["revision"] == up_to_date["current_revision"]
    assert calls == [("atlas", "atlas_file_revision", "sample-chart")]


def test_confirmed_family_send_exposes_settings_for_an_editable_destination(client, monkeypatch):
    from cicero_hoard import decks, family_outbox

    deck_id = client.post("/api/decks", json={"title": "Sample saved destination"}).json()["id"]
    decks.add_slide(client.svc, deck_id, title="Sample opening")
    monkeypatch.setattr(family_outbox, "_pngs", lambda svc, view: [b"synthetic graphic"])
    monkeypatch.setattr(family_outbox, "_upload", lambda *args: {"file": {"uri": "hoard://atlas/file/sample", "revision": "r1"}})

    def send(svc, app, tool, envelope, reason):
        return {"status": "done", "request_id": envelope["request_id"], "outputs": [],
                "result": {"uri": "hoard://prospero/production/sample", "revision": "prod-1"}, "details": {}}

    monkeypatch.setattr(family_outbox, "_proxy", send)
    route = f"/api/decks/{deck_id}/family-sends"
    settings = {
        "project": {"uri": "hoard://atlas/project/sample", "revision": "p1", "locator": "part:2"},
        "scope": {"sphere": "work", "project": "sample", "world": "fictitious"},
        "duration_ms": 7300, "frame_rate": 30,
        "style": {"uri": "hoard://vitruvius/design-system/sample", "revision": "style-2"},
    }
    receipt = client.post(route, json={"destination": "production", "request_id": "sample-settings", **settings}).json()
    assert receipt["status"] == "done"
    item, = client.get(route).json()["items"]
    assert item["receipt"] == receipt and item["settings"] == settings


def test_chart_comparison_reports_a_change_beyond_the_atlas_sample(client, monkeypatch):
    from cicero_hoard import decks

    deck_id = client.post("/api/decks", json={"title": "Sample chart comparison"}).json()["id"]
    categories = ["A", "B", "C", "D", "E", "F"]
    content = b'{"categories":["A","B","C","D","E","F"],"series":[{"name":"Count","values":[1,2,3,4,5,null]}]}'
    slide = decks.add_slide(client.svc, deck_id, title="Example chart", blocks=[{
        "type": "chart", "categories": categories, "series": [{"name": "Count", "values": [1, 2, 3, 4, 5, 6]}],
    }])
    address = "hoard://atlas/file/sample-comparison"
    revision = "sha256:" + sha256_hex(content)

    def proxy(app, tool, args):
        return {"ok": True, "result": {"state": "available", "ref": {"uri": address, "revision": revision},
                                       "download_url": "/sample-data", "filename": "sample.json", "size_bytes": len(content)}}

    monkeypatch.setattr(client.svc, "family_call", proxy)
    monkeypatch.setattr(family_delivery.fam_open, "apps", lambda: {"atlas": {"url": "http://localhost"}})
    monkeypatch.setattr(family_delivery, "urlopen", lambda *args, **kwargs: io.BytesIO(content))
    route = f"/api/decks/{deck_id}/slides/{slide['id']}/family-chart-comparison"
    response = client.get(route, params={"uri": address + "#chart:2", "block_index": 0})
    assert response.status_code == 200
    view = response.json()
    assert view["source"] == {"uri": address, "locator": "chart:2", "revision": revision}
    assert view["slide_revision"] == slide["revision"] and view["sample_count"] == 5
    assert view["comparison"]["change_count"] == 1
    assert view["comparison"]["changes"] == [{"field": "values", "series": 1, "row": 6, "before": 6, "after": None}]
    assert decks.get_slide(client.svc, deck_id, slide["id"]) == slide


def test_create_archive_dossier_uses_the_confirmed_reference_for_delivery(client, monkeypatch):
    from cicero_hoard import decks, family_outbox

    deck_id = client.post("/api/decks", json={"title": "Sample archive delivery", "language": "en"}).json()["id"]
    slide = decks.add_slide(client.svc, deck_id, title="Example opening")
    monkeypatch.setattr(family_outbox, "_pdf", lambda *args: b"synthetic pdf")
    monkeypatch.setattr(family_outbox, "_upload", lambda *args: {"file": {"uri": "hoard://atlas/file/sample", "revision": "r1"}})
    dossier = {"uri": "hoard://kafka/dossier/synthetic", "revision": "sample-d1", "locator": "section:2"}
    sent = []

    def proxy(svc, app, tool, args, reason):
        assert app == "kafka"
        if tool == "kafka_dossier_prepare":
            assert args == {"question": "Fictitious dossier", "lang": "en"}
            return {"reference": dossier}
        sent.append(args["payload"]["dossier"])
        return {"status": "done", "request_id": args["request_id"], "outputs": [],
                "result": {"uri": "hoard://kafka/document/sample", "revision": "r1"}, "details": {}}

    monkeypatch.setattr(family_outbox, "_proxy", proxy)
    route = f"/api/decks/{deck_id}"
    target = client.post(route + "/archive-dossier", json={"title": "Fictitious dossier"})
    assert target.status_code == 201 and target.json()["reference"] == dossier
    receipt = client.post(route + f"/slides/{slide['id']}/family-sends", json={
        "destination": "archive", "project": {"uri": "hoard://atlas/project/sample", "revision": "p1"},
        "dossier": target.json()["reference"],
    }).json()
    assert receipt["status"] == "done" and sent == [dossier]


def test_confirmed_receipt_opens_the_saved_slide_revision_after_an_edit(client, monkeypatch):
    from cicero_hoard import decks, family_outbox

    deck_id = client.post("/api/decks", json={"title": "Sample sent slide"}).json()["id"]
    slide = decks.add_slide(client.svc, deck_id, title="Original example",
                           blocks=[{"type": "text", "text": "Original slide body"}])
    monkeypatch.setattr(family_outbox, "_pdf", lambda *args: b"synthetic pdf")
    monkeypatch.setattr(family_outbox, "_upload", lambda *args: {"file": {"uri": "hoard://atlas/file/sample", "revision": "r1"}})

    def send(svc, app, tool, args, reason):
        return {"status": "done", "request_id": args["request_id"], "outputs": [],
                "result": {"uri": "hoard://kafka/document/sample", "revision": "sample-d1"}, "details": {}}

    monkeypatch.setattr(family_outbox, "_proxy", send)
    route = f"/api/decks/{deck_id}"
    sent = route + f"/slides/{slide['id']}/family-sends"
    assert client.post(sent, json={
        "destination": "archive", "project": {"uri": "hoard://atlas/project/sample", "revision": "p1"},
        "dossier": {"uri": "hoard://kafka/dossier/synthetic", "revision": "d1"},
    }).json()["status"] == "done"
    decks.patch_slide(client.svc, deck_id, slide["id"], {
        "title": "Later example", "blocks": [{"type": "text", "text": "Later slide body"}],
    })
    preview, = client.get(route + "/family-sends").json()["items"][0]["sent_previews"]
    assert client.get(sent).json()["items"][0]["preview"] == preview
    assert preview["title"] == "Original example" and preview["source"] == family_delivery.slide_ref(slide)
    rendered = client.get(preview["url"])
    assert rendered.status_code == 200 and "Original slide body" in rendered.text and "Later slide body" not in rendered.text


def test_chart_comparison_pages_and_filters_the_same_saved_revision(client, monkeypatch):
    from cicero_hoard import decks

    deck_id = client.post("/api/decks", json={"title": "Sample chart pagination"}).json()["id"]
    categories = [f"Sample {i}" for i in range(1, 17)]
    block = {"type": "chart", "categories": categories, "series": [
        {"name": "Count", "values": list(range(1, 17))},
        {"name": "Checked", "values": [5] * 16},
    ]}
    slide = decks.add_slide(client.svc, deck_id, title="Example chart", blocks=[block])
    proposal = {**block, "series": [
        {"name": "Count", "values": list(range(101, 117))},
        {"name": "Checked", "values": [5] * 15 + [7]},
    ]}
    content = family_delivery.jdump(proposal).encode()
    address = "hoard://atlas/file/sample-pagination"
    revision = "sha256:" + sha256_hex(content)

    def proxy(app, tool, args):
        return {"ok": True, "result": {"state": "available", "ref": {"uri": address, "revision": revision},
                                       "download_url": "/sample-data", "filename": "sample.json", "size_bytes": len(content)}}

    monkeypatch.setattr(client.svc, "family_call", proxy)
    monkeypatch.setattr(family_delivery.fam_open, "apps", lambda: {"atlas": {"url": "http://localhost"}})
    monkeypatch.setattr(family_delivery, "urlopen", lambda *args, **kwargs: io.BytesIO(content))
    route = f"/api/decks/{deck_id}/slides/{slide['id']}/family-chart-comparison"
    params = {"uri": address, "block_index": 0}
    first = client.get(route, params=params).json()
    assert first["comparison"]["change_count"] == 17 and first["comparison"]["next_offset"] == 12

    decks.patch_slide(client.svc, deck_id, slide["id"], {"blocks": [proposal]})
    params.update(revision=first["source"]["revision"], slide_revision=first["slide_revision"])
    second = client.get(route, params={**params, "change_offset": 12}).json()["comparison"]
    assert second["previous_offset"] == 0 and second["next_offset"] is None
    assert [change["row"] for change in second["changes"]] == [13, 14, 15, 16, 16]
    filtered = client.get(route, params={**params, "series_index": 2, "row_number": 16}).json()["comparison"]
    assert filtered["changes"] == [{"field": "values", "series": 2, "row": 16, "before": 5, "after": 7}]


def test_archive_dossier_lookup_reads_only_the_chosen_reference(client, monkeypatch):
    from cicero_hoard import family_outbox

    calls = []

    def proxy(svc, app, tool, args, reason):
        assert (app, tool) == ("kafka", "kafka_dossier_status")
        calls.append(args)
        if args["detail"] == "index":
            return {"dossiers": [
                {"id": "dos_sample", "question": "Revisión ficticia", "source_count": 1},
                {"id": "dos_other", "question": "Other sample"},
            ]}
        return {"status": {"id": "dos_sample", "question": "Revisión ficticia", "updated_ts": 12.5,
                           "sources": [{"title": "Synthetic document metadata"}]}}

    monkeypatch.setattr(family_outbox, "_proxy", proxy)
    route = "/api/family/archive-dossiers"
    matches = client.get(route, params={"query": "revision ficticia"}).json()
    assert matches["items"] == [{"id": "dos_sample", "title": "Revisión ficticia"}]
    chosen = client.get(route + "/dos_sample").json()
    assert chosen == {"reference": {"uri": "hoard://kafka/dossier/dos_sample", "revision": "12.5"},
                      "title": "Revisión ficticia"}
    assert calls == [{"detail": "index"}, {"detail": "state", "dossier": "dos_sample"}]


def test_sent_preview_returns_to_the_receipt_that_opened_it(client, monkeypatch):
    from html import unescape

    from cicero_hoard import decks, family_outbox

    deck_id = client.post("/api/decks", json={"title": "Sample receipt return"}).json()["id"]
    slide = decks.add_slide(client.svc, deck_id, title="Example opening")
    monkeypatch.setattr(family_outbox, "_pdf", lambda *args: b"synthetic pdf")
    monkeypatch.setattr(family_outbox, "_upload", lambda *args: {"file": {"uri": "hoard://atlas/file/sample", "revision": "r1"}})

    def send(svc, app, tool, args, reason):
        return {"status": "done", "request_id": args["request_id"], "outputs": [],
                "result": {"uri": "hoard://kafka/document/sample", "revision": "r1"}, "details": {}}

    monkeypatch.setattr(family_outbox, "_proxy", send)
    route = f"/api/decks/{deck_id}/slides/{slide['id']}/family-sends"
    for key in ("first-delivery", "second-delivery"):
        receipt = client.post(route, json={
            "destination": "archive", "project": {"uri": "hoard://atlas/project/sample", "revision": "p1"},
            "dossier": {"uri": "hoard://kafka/dossier/synthetic", "revision": "d1"}, "request_id": key,
        }).json()
        assert receipt["status"] == "done"

    second, first = client.get(route).json()["items"]
    assert second["preview"]["url"] != first["preview"]["url"]
    rendered = client.get(first["preview"]["url"] + "&lang=en")
    assert rendered.status_code == 200 and "Back to delivery receipt" in rendered.text
    editor = f"/#/deck/{deck_id}/slides?slide={slide['id']}&receipt=first-delivery"
    assert editor in unescape(rendered.text) and "receipt=second-delivery" not in rendered.text


def test_chart_csv_exports_all_filtered_differences_with_exact_revisions(client, monkeypatch):
    import csv

    from cicero_hoard import decks

    deck_id = client.post("/api/decks", json={"title": "Sample chart export"}).json()["id"]
    categories = [f"Sample {i}" for i in range(1, 17)]
    block = {"type": "chart", "categories": categories, "series": [
        {"name": "Count", "values": list(range(1, 17))},
        {"name": "Checked", "values": [5] * 16},
    ]}
    slide = decks.add_slide(client.svc, deck_id, title="Example chart", blocks=[block])
    proposal = {**block, "series": [
        {"name": "Count", "values": list(range(101, 117))},
        {"name": "Checked", "values": [5] * 15 + [7]},
    ]}
    content = family_delivery.jdump(proposal).encode()
    address = "hoard://atlas/file/sample-export"
    revision = "sha256:" + sha256_hex(content)

    def proxy(app, tool, args):
        return {"ok": True, "result": {"state": "available", "ref": {"uri": address, "revision": revision},
                                       "download_url": "/sample-data", "filename": "sample.json", "size_bytes": len(content)}}

    monkeypatch.setattr(client.svc, "family_call", proxy)
    monkeypatch.setattr(family_delivery.fam_open, "apps", lambda: {"atlas": {"url": "http://localhost"}})
    monkeypatch.setattr(family_delivery, "urlopen", lambda *args, **kwargs: io.BytesIO(content))
    route = f"/api/decks/{deck_id}/slides/{slide['id']}/family-chart-comparison/csv"
    response = client.get(route, params={"uri": address + "#chart:2", "revision": revision, "block_index": 0,
                                         "slide_revision": slide["revision"], "series_index": 1})
    assert response.status_code == 200 and response.headers["content-disposition"].endswith('"chart-changes.csv"')
    rows = list(csv.DictReader(io.StringIO(response.content.decode("utf-8-sig"))))
    assert len(rows) == 16 and {row["Series"] for row in rows} == {"Count"}
    last = rows[-1]
    assert (float(last.pop("Saved")), float(last.pop("Proposed"))) == (16.0, 116.0)
    assert last == {"Row": "16", "Series": "Count", "Field": "Value", "Data source": address + "#chart:2",
                    "Data revision": revision, "Slide revision": str(slide["revision"])}


def test_chart_comparison_is_archived_with_its_source_and_requested_filter(client, monkeypatch):
    from cicero_hoard import decks, family_outbox

    deck_id = client.post("/api/decks", json={"title": "Sample chart dossier"}).json()["id"]
    slide = decks.add_slide(client.svc, deck_id, title="Example chart", blocks=[{
        "type": "chart", "categories": ["Sample A", "Sample B"],
        "series": [{"name": "Count", "values": [2, 4]}],
    }])
    content = b'{"title":"Example data","categories":["Sample A","Sample B"],"series":[{"name":"Count","values":[7,11]}]}'
    address = "hoard://atlas/file/sample-dossier"
    revision = "sha256:" + sha256_hex(content)
    dossier = {"uri": "hoard://kafka/dossier/synthetic", "revision": "sample-d1", "locator": "section:2"}
    deliveries = []

    def atlas(app, tool, args):
        return {"ok": True, "result": {"state": "available", "ref": {"uri": address, "revision": revision},
                                       "download_url": "/sample-data", "filename": "sample.json", "size_bytes": len(content)}}

    def archive(svc, app, tool, args, reason):
        assert (app, tool) == ("kafka", "kafka_dossier_add_citation")
        assert args["dossier"] == "synthetic"
        deliveries.append(args["citation"])
        return {"status": "done", "request_id": "sample-receipt", "result": dossier, "outputs": [], "details": {}}

    monkeypatch.setattr(client.svc, "family_call", atlas)
    monkeypatch.setattr(family_delivery.fam_open, "apps", lambda: {"atlas": {"url": "http://localhost"}})
    monkeypatch.setattr(family_delivery, "urlopen", lambda *args, **kwargs: io.BytesIO(content))
    monkeypatch.setattr(family_outbox, "_proxy", archive)
    route = f"/api/decks/{deck_id}/slides/{slide['id']}/family-chart-comparison/archive"
    answer = client.post(route, json={"uri": address + "#chart:2", "revision": revision, "block_index": 0,
                                      "slide_revision": slide["revision"], "row_number": 2, "dossier": dossier})
    assert answer.status_code == 200 and answer.json()["result"] == dossier
    citation, = deliveries
    assert citation["source"] == {"uri": address, "revision": revision, "locator": "chart:2"}
    assert citation["excerpt"].startswith("Source slide hoard://cicero/slide/" + slide["id"])
    assert "2,Count,Value,4,11.0," in citation["excerpt"]
    assert "1,Count,Value," not in citation["excerpt"]


def test_slide_receipt_resumes_the_original_delivery_after_a_slide_edit(client, monkeypatch):
    from cicero_hoard import decks, family_outbox

    deck_id = client.post("/api/decks", json={"title": "Sample resume"}).json()["id"]
    slide = decks.add_slide(client.svc, deck_id, title="Example opening")
    monkeypatch.setattr(family_outbox, "_pdf", lambda *args: b"synthetic pdf")
    uploads, sent = [], []

    def upload(*args):
        uploads.append(True)
        return {"file": {"uri": "hoard://atlas/file/sample", "revision": "r1"}}

    def proxy(svc, app, tool, args, reason):
        if tool == "family_delivery_get":
            return {"status": "missing", "request_id": args["request_id"]}
        sent.append(args)
        if len(sent) == 1:
            return {"status": "failed", "request_id": args["request_id"], "retryable": True,
                    "code": "destination_unavailable"}
        return {"status": "done", "request_id": args["request_id"], "outputs": [],
                "result": {"uri": "hoard://kafka/document/sample", "revision": "r1"}, "details": {}}

    monkeypatch.setattr(family_outbox, "_upload", upload)
    monkeypatch.setattr(family_outbox, "_proxy", proxy)
    route = f"/api/decks/{deck_id}"
    sent_route = route + f"/slides/{slide['id']}/family-sends"
    failed = client.post(sent_route, json={
        "destination": "archive", "project": {"uri": "hoard://atlas/project/sample", "revision": "p1"},
        "dossier": {"uri": "hoard://kafka/dossier/synthetic", "revision": "d1"},
    }).json()
    assert failed["retryable"] and failed["status"] == "failed"
    decks.patch_slide(client.svc, deck_id, slide["id"], {"title": "Edited example"})
    resumed = client.post(route + f"/family-sends/{failed['request_id']}/retry").json()
    assert resumed["status"] == "done" and resumed["request_id"] == failed["request_id"]
    assert uploads == [True] and len(sent) == 2 and sent[0] == sent[1]
    item, = client.get(sent_route).json()["items"]
    assert item["receipt"] == resumed and item["source"] == family_delivery.slide_ref(slide)


def test_chart_review_slides_keep_editable_tables_and_exact_source(client, monkeypatch):
    from cicero_hoard import decks

    deck_id = client.post("/api/decks", json={"title": "Sample chart review"}).json()["id"]
    categories = [f"Sample {i}" for i in range(1, 10)]
    block = {"type": "chart", "categories": categories, "series": [{"name": "Count", "values": list(range(1, 10))}]}
    slide = decks.add_slide(client.svc, deck_id, title="Example chart", blocks=[block])
    proposal = {**block, "series": [{"name": "Count", "values": list(range(11, 20))}]}
    content = family_delivery.jdump(proposal).encode()
    address = "hoard://atlas/file/sample-review"
    revision = "sha256:" + sha256_hex(content)

    def proxy(app, tool, args):
        return {"ok": True, "result": {"state": "available", "ref": {"uri": address, "revision": revision},
                                       "download_url": "/sample-data", "filename": "sample.json", "size_bytes": len(content)}}

    monkeypatch.setattr(client.svc, "family_call", proxy)
    monkeypatch.setattr(family_delivery.fam_open, "apps", lambda: {"atlas": {"url": "http://localhost"}})
    monkeypatch.setattr(family_delivery, "urlopen", lambda *args, **kwargs: io.BytesIO(content))
    route = f"/api/decks/{deck_id}/slides/{slide['id']}/family-chart-comparison/review"
    body = {"uri": address + "#chart:2", "revision": revision, "block_index": 0, "slide_revision": slide["revision"]}
    response = client.post(route, json=body)
    assert response.status_code == 200
    result = response.json()
    assert len(result["slide_ids"]) == 2 and result["open_url"].endswith(result["slide_ids"][0])
    view = decks.deck_view(client.svc, deck_id)
    source, = view["sources"]
    assert source["id"] == result["source_id"]
    assert source["origin_quote"]["source"] == {"uri": address, "revision": revision, "locator": "chart:2"}
    assert view["slides"][0]["blocks"] == slide["blocks"]
    first, last = view["slides"][1:]
    assert first["sources"] == last["sources"] == [source["id"]]
    table, = last["blocks"]
    assert table["type"] == "table" and table["rows"][-1][0:3] == ["9", "Count", "Value"]
    assert list(map(float, table["rows"][-1][-2:])) == [9, 19]
    replay = client.post(route, json=body).json()
    assert replay["replayed"] and replay["slide_ids"] == result["slide_ids"]


def test_chart_archive_receipt_stays_in_both_delivery_histories(client, monkeypatch):
    from cicero_hoard import decks, family_outbox

    deck_id = client.post("/api/decks", json={"title": "Sample chart receipt"}).json()["id"]
    slide = decks.add_slide(client.svc, deck_id, title="Example chart", blocks=[{
        "type": "chart", "categories": ["Sample"], "series": [{"name": "Count", "values": [2]}],
    }])
    location = f"/api/decks/{deck_id}"
    sent = location + f"/slides/{slide['id']}/family-sends"
    archive = location + f"/slides/{slide['id']}/family-chart-comparison/archive"
    source = {"uri": "hoard://atlas/file/sample-review", "revision": "sample-file", "locator": "chart:2"}
    destination = {"uri": "hoard://kafka/dossier/synthetic", "revision": "sample-d1", "locator": "section:2"}
    receipt = {"status": "done", "request_id": "sample-chart-receipt", "result": destination, "outputs": [], "details": {}}
    monkeypatch.setattr(family_outbox, "export_chart_changes", lambda *args, **kwargs: {
        "title": "Example data", "source": source, "slide_revision": slide["revision"], "csv": "Row,Value\n1,7\n", "row_count": 1,
    })
    monkeypatch.setattr(family_outbox, "_proxy", lambda *args, **kwargs: receipt)
    body = {"uri": source["uri"], "revision": source["revision"], "block_index": 0, "dossier": destination}
    assert client.post(archive, json=body).json() == receipt
    assert client.post(archive, json=body).json() == receipt
    row, = client.get(sent).json()["items"]
    summary, = client.get(location + "/family-sends").json()["items"]
    assert row["receipt"] == summary["receipt"] == receipt
    assert row["source"] == family_delivery.slide_ref(slide)
    assert row["comparison"] == summary["comparison"] == {"title": "Example data", "source": source, "row_count": 1}
    assert row["preview"] == summary["sent_previews"][0]
    assert "settings" not in summary


def test_pending_delivery_summary_links_to_the_saved_slide_receipt(client, monkeypatch):
    from cicero_hoard import decks, family_outbox

    deck_id = client.post("/api/decks", json={"title": "Sample pending review"}).json()["id"]
    slide = decks.add_slide(client.svc, deck_id, title="Example opening")
    monkeypatch.setattr(family_outbox, "_pdf", lambda *args: b"synthetic pdf")
    monkeypatch.setattr(family_outbox, "_upload", lambda *args: {"file": {"uri": "hoard://atlas/file/sample", "revision": "r1"}})

    def send(svc, app, tool, args, reason):
        key = args["request_id"]
        if key == "confirmed":
            return {"status": "done", "request_id": key, "outputs": [],
                    "result": {"uri": "hoard://kafka/document/sample", "revision": "r1"}, "details": {}}
        if key == "working":
            return {"status": "pending", "request_id": key}
        return {"status": "failed", "request_id": key, "retryable": key == "recoverable",
                "code": "destination_unavailable"}

    monkeypatch.setattr(family_outbox, "_proxy", send)
    route = f"/api/decks/{deck_id}"
    sent = route + f"/slides/{slide['id']}/family-sends"
    for key in ("confirmed", "terminal", "recoverable", "working"):
        client.post(sent, json={
            "destination": "archive", "project": {"uri": "hoard://atlas/project/sample", "revision": "p1"},
            "dossier": {"uri": "hoard://kafka/dossier/synthetic", "revision": "d1"}, "request_id": key,
        })
    pending = client.get(route + "/family-pending-sends").json()["items"]
    assert [item["receipt"]["request_id"] for item in pending] == ["working", "recoverable"]
    assert pending[1]["open_url"] == f"/#/deck/{deck_id}/slides?slide={slide['id']}&receipt=recoverable"
    assert pending[1]["source"] == family_delivery.slide_ref(slide)


def test_chart_review_origin_keeps_revisions_and_filters_after_source_edit(client, monkeypatch):
    from cicero_hoard import decks

    deck_id = client.post("/api/decks", json={"title": "Sample chart origin"}).json()["id"]
    slide = decks.add_slide(client.svc, deck_id, title="Example chart", blocks=[{
        "type": "chart", "categories": ["Sample"], "series": [{"name": "Count", "values": [2]}],
    }])
    content = b'{"categories":["Sample"],"series":[{"name":"Count","values":[7]}]}'
    address = "hoard://atlas/file/sample-review"
    revision = "sha256:" + sha256_hex(content)

    def proxy(app, tool, args):
        return {"ok": True, "result": {"state": "available", "ref": {"uri": address, "revision": revision},
                                       "download_url": "/sample-data", "filename": "sample.json", "size_bytes": len(content)}}

    monkeypatch.setattr(client.svc, "family_call", proxy)
    monkeypatch.setattr(family_delivery.fam_open, "apps", lambda: {"atlas": {"url": "http://localhost"}})
    monkeypatch.setattr(family_delivery, "urlopen", lambda *args, **kwargs: io.BytesIO(content))
    route = f"/api/decks/{deck_id}/slides/"
    request = {"uri": address + "#chart:2", "revision": revision, "block_index": 0, "row_number": 1, "series_index": 1}
    review_id, = client.post(route + f"{slide['id']}/family-chart-comparison/review", json=request).json()["slide_ids"]
    decks.patch_slide(client.svc, deck_id, slide["id"], {"blocks": [{"type": "text", "text": "Later content"}]})

    result = client.get(route + review_id + "/chart-review-origin").json()
    origin = result["comparison"]
    assert result["open_url"] == f"#/deck/{deck_id}/slides?slide={slide['id']}&chart_review={review_id}"
    assert origin == {"slide_id": slide["id"], "slide_revision": slide["revision"], "block_index": 0,
                      "source": {"uri": address, "revision": revision, "locator": "chart:2"}, "row_number": 1, "series_index": 1}
    params = {**request, "slide_revision": origin["slide_revision"]}
    comparison = client.get(route + f"{slide['id']}/family-chart-comparison", params=params).json()["comparison"]
    assert comparison["changes"] == [{"field": "values", "row": 1, "series": 1, "before": 2, "after": 7}]


def test_reuse_received_section_recovers_the_original_citation_and_figure(client, monkeypatch):
    from cicero_hoard import decks

    target = client.post("/api/decks", json={"title": "Sample other presentation"}).json()["id"]
    origin = {"uri": "hoard://writer/project/sample", "revision": "writer-r1", "locator": "section:2"}
    data = b'{"categories":["Sample"],"series":[{"name":"Count","values":[7]}]}'
    figure = {"uri": "hoard://atlas/file/sample-reuse", "revision": "sha256:" + sha256_hex(data), "locator": "chart:2"}
    asset = {"file": figure, "mime": "application/json", "sha256": sha256_hex(data), "size_bytes": len(data)}
    monkeypatch.setattr(family_delivery, "download", lambda svc, file: (data, "sample-chart.json"))
    packet = {
        "v": 1, "request_id": "sample-before-reuse", "flow_id": "sample-flow", "origin": origin,
        "scope": {"sphere": "work"}, "project": {"uri": "hoard://atlas/project/sample", "revision": "p1"},
        "payload": {"deck_title": "Sample received", "sections": [
            {"key": "other", "heading": "Other section", "body": "Other material", "citations": [], "figures": []},
            {"key": "selected", "heading": "Selected section", "body": "Original passage",
             "citations": [{"source": origin, "excerpt": "Example citation"}], "figures": [asset]},
        ]},
    }
    source = client.post("/api/decks/family-sections", json=packet).json()
    assert source["status"] == "done"
    source_slide, = source["details"]["sections"][1]["slide_ids"]
    decks.patch_slide(client.svc, source["details"]["deck_id"], source_slide,
                      {"blocks": [{"type": "text", "text": "Later editor change"}]})

    route = "/api/family/deliveries/sample-before-reuse/reuse-section"
    body = {"deck_id": target, "section_index": 1}
    reused = client.post(route, json=body).json()
    assert reused["status"] == "done" and reused["details"]["project"] == packet["project"]
    assert client.post(route, json=body).json() == reused
    slides = decks.deck_view(client.svc, target)
    slide, = slides["slides"]
    assert slide["title"] == "Selected section" and slide["blocks"][0]["text"] == "Original passage"
    assert slide["blocks"][1]["series"][0]["values"] == [7]
    assert [item["origin_quote"]["source"] for item in slides["sources"]] == [origin, figure]


def test_library_counts_only_pending_deliveries_until_they_finish(client, monkeypatch):
    from cicero_hoard import decks, family_outbox

    deck_id = client.post("/api/decks", json={"title": "Synthetic delivery"}).json()["id"]
    other_id = client.post("/api/decks", json={"title": "Synthetic second deck"}).json()["id"]
    slide = decks.add_slide(client.svc, deck_id, title="Example opening")
    monkeypatch.setattr(family_outbox, "_pdf", lambda *args: b"synthetic pdf")
    monkeypatch.setattr(family_outbox, "_upload", lambda *args: {"file": {"uri": "hoard://atlas/file/sample", "revision": "r1"}})
    attempts = set()

    def send(svc, app, tool, args, reason):
        key = args["request_id"]
        if tool == "family_delivery_get":
            return {"status": "missing", "request_id": key}
        if key == "working":
            return {"status": "pending", "request_id": key}
        if key == "confirmed" or key in attempts:
            return {"status": "done", "request_id": key, "outputs": [],
                    "result": {"uri": "hoard://kafka/document/sample", "revision": "r1"}, "details": {}}
        attempts.add(key)
        return {"status": "failed", "request_id": key, "retryable": key == "recoverable",
                "code": "destination_unavailable"}

    monkeypatch.setattr(family_outbox, "_proxy", send)
    route = f"/api/decks/{deck_id}"
    for key in ("confirmed", "terminal", "recoverable", "working"):
        client.post(route + f"/slides/{slide['id']}/family-sends", json={
            "destination": "archive", "project": {"uri": "hoard://atlas/project/sample", "revision": "p1"},
            "dossier": {"uri": "hoard://kafka/dossier/synthetic", "revision": "d1"}, "request_id": key,
        })

    def library_counts():
        return {deck["id"]: deck["pending_deliveries"] for deck in client.get("/api/decks").json()["items"]}

    assert library_counts() == {deck_id: 2, other_id: 0}
    assert client.post(route + "/family-sends/recoverable/retry").json()["status"] == "done"
    assert library_counts() == {deck_id: 1, other_id: 0}
