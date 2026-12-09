"""Family imports use the selected address and survive repeat requests."""

from cicero_hoard.hoard_link import fam_know


def test_import_family_source_preserves_provenance_and_reuses_the_source(client, monkeypatch):
    address = "hoard://links/link/sample"
    monkeypatch.setattr(fam_know, "get", lambda *args, **kwargs: {
        "ok": True, "result": {"items": [{"uri": address, "title": "Sample experiment"}]},
    })
    monkeypatch.setattr(fam_know, "recall", lambda *args, **kwargs: {
        "ok": True, "result": {"hits": [
            {"uri": "hoard://links/link/other", "snippet": "Unrelated text"},
            {"uri": address, "snippet": "The example recorded four results."},
        ]},
    })
    deck_id = client.post("/api/decks", json={"title": "Sample deck"}).json()["id"]
    route = f"/api/decks/{deck_id}/sources/family"
    result = client.post(route, json={"uri": address})
    assert result.status_code == 201, result.json()
    source = result.json()
    assert source["origin_uri"] == address
    assert client.post(route, json={"uri": address}).json()["id"] == source["id"]
    assert client.get(f"/api/decks/{deck_id}/sources/{source['id']}").json()["text"] == (
        address + "\n\nThe example recorded four results."
    )
    assert client.svc.hub.links[0][:3] == (
        f"hoard://cicero/deck/{deck_id}", address, "uses_source",
    )


def test_search_and_attach_the_selected_family_passage(client, monkeypatch):
    address = "hoard://kafka/document/sample"
    calls = []

    def recall(query, **options):
        calls.append(query)
        assert options["granularity"] == "passage"
        return {"ok": True, "result": {"hits": [
            {"uri": address, "locator": "page:4", "title": "Sample report", "snippet": "The example recorded four results."},
            {"uri": address, "locator": "page:7", "title": "Sample report", "snippet": "The example was reviewed twice."},
        ]}}

    monkeypatch.setattr(fam_know, "recall", recall)
    deck_id = client.post("/api/decks", json={"title": "Sample deck"}).json()["id"]
    result = client.get("/api/family/sources", params={"query": "example"}).json()
    assert [item["uri"] for item in result["items"]] == [address + "#page:4", address + "#page:7"]
    route = f"/api/decks/{deck_id}/sources/family/passage"
    passage = result["items"][1]
    created = client.post(route, json=passage).json()
    assert created["origin_uri"] == address + "#page:7"
    assert client.post(route, json=passage).json()["id"] == created["id"]
    saved = client.get(f"/api/decks/{deck_id}/sources/{created['id']}").json()
    assert saved["text"] == passage["uri"] + "\n\n" + passage["text"]
    assert calls == ["example"]


def test_create_deck_with_its_first_family_source(client):
    route = "/api/decks/family"
    body = {"uri": "hoard://kafka/document/sample#page:4", "title": "Sample report", "text": "The example recorded four results.", "language": "en"}
    result = client.post(route, json=body)
    assert result.status_code == 201, result.json()
    deck, source = (result.json()[key] for key in ("deck", "source"))
    assert deck["title"] == "Sample report" and deck["language"] == "en"
    assert deck["sources"] == [source] and source["origin_uri"] == body["uri"]

    rejected = client.post(route, json={**body, "text": " "})
    assert rejected.status_code == 400
    assert [item["id"] for item in client.get("/api/decks").json()["items"]] == [deck["id"]]



def test_manual_relationship_preserves_locator_and_keeps_source_edges(client, monkeypatch):
    from cicero_hoard import deck_relations

    address = "hoard://kafka/document/sample"
    deck_id = client.post("/api/decks", json={"title": "Sample deck"}).json()["id"]
    root = f"hoard://cicero/deck/{deck_id}"
    edges = {
        (root, address, "uses_source"): {
            "from": root, "to": address, "rel": "uses_source", "to_label": "Sample source",
        }
    }

    def link(orig, target, rel, **labels):
        assert target == address
        edge = {"from": orig, "to": target, "rel": rel, **labels}
        edges[orig, target, rel] = edge
        return {"ok": True, "edge": edge}

    def unlink(orig, target, rel):
        edge = edges.pop((orig, target, rel), None)
        return {"ok": bool(edge), "status": 200 if edge else 404}

    monkeypatch.setattr(client.svc, "_refs_link_fn", link)
    monkeypatch.setattr(deck_relations.fam_refs, "around", lambda *a, **k: {"ok": True, "edges": list(edges.values())})
    monkeypatch.setattr(deck_relations.fam_refs, "unlink", unlink)
    route = f"/api/decks/{deck_id}/family-links"
    exact = address + "#page:4"
    created = client.post(route, json={"uri": exact, "label": "Sample passage"})
    assert created.status_code == 201, created.json()
    assert created.json() == {
        "uri": exact, "label": "Sample passage", "relation": "presentation_link", "removable": True,
    }
    assert edges[root, address, "presentation_link"]["note"] == "locator:page:4"
    assert client.get(route).json()["items"][1] == created.json()
    assert client.delete(route, params={"uri": exact}).json() == {"removed": True}
    assert client.get(route).json()["items"] == [{
        "uri": address, "label": "Sample source", "relation": "uses_source", "removable": False,
    }]



def test_create_presentation_by_family_address_reads_the_document_and_saves_provenance(client, monkeypatch):
    address = "hoard://kafka/document/sample-record#page:3"
    calls = []

    def read(app, name, args, timeout):
        calls.append((app, name, args["doc"]))
        return {"ok": True, "result": {"structure": {"markdown": "# Sample memo\n\nAn invented finding."}}}

    monkeypatch.setattr(client.svc, "family_call", read)
    response = client.post("/api/decks/family-address", json={"uri": address, "language": "en"})
    assert response.status_code == 201, response.json()
    deck, source = (response.json()[key] for key in ("deck", "source"))
    assert calls == [("kafka", "doc_structure", "sample-record")]
    assert deck["title"] == "Sample memo" and deck["language"] == "en"
    assert deck["sources"] == [source] and source["origin_uri"] == address
    content = client.get(f"/api/decks/{deck['id']}/sources/{source['id']}").json()
    assert content["text"] == f"{address}\n\n# Sample memo\n\nAn invented finding."
    assert client.svc.hub.links[0][:3] == (f"hoard://cicero/deck/{deck['id']}", address, "uses_source")



def test_create_presentation_with_several_family_passages_in_selected_order(client):
    passages = [
        {"uri": "hoard://kafka/document/sample#page:3", "title": "Sample closing", "text": "An invented closing."},
        {"uri": "hoard://kafka/document/sample#page:1", "title": "Sample opening", "text": "An invented opening."},
    ]
    response = client.post("/api/decks/family-passages", json={
        "title": "Sample brief", "language": "en", "passages": passages,
    })
    assert response.status_code == 201, response.json()
    deck, sources = (response.json()[key] for key in ("deck", "sources"))
    assert deck["title"] == "Sample brief" and deck["sources"] == sources
    assert [source["origin_uri"] for source in sources] == [passage["uri"] for passage in passages]
    for source, passage in zip(sources, passages):
        stored = client.get(f"/api/decks/{deck['id']}/sources/{source['id']}").json()
        assert stored["text"] == passage["uri"] + "\n\n" + passage["text"]
    assert [link[1] for link in client.svc.hub.links] == [passage["uri"] for passage in passages]
