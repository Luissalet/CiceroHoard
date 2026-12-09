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
