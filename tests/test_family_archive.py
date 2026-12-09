"""The text archive receives a document with a direct return address."""

from cicero_hoard import decks


def test_archive_visible_slide_text_creates_a_family_document(client, monkeypatch):
    deck_id = client.post("/api/decks", json={"title": "Sample presentation"}).json()["id"]
    decks.add_slide(client.svc, deck_id, title="Visible title", notes="Speaker notes")
    calls = []

    def archive(app, tool, args, timeout):
        calls.append((app, tool, args))
        return {"ok": True, "result": {"doc_id": "d_sample"}}

    monkeypatch.setattr(client.svc, "family_call", archive)
    result = client.post(f"/api/decks/{deck_id}/archive-text")
    assert result.status_code == 201, result.json()
    assert result.json()["uri"] == "hoard://kafka/document/d_sample"
    (app, tool, args), = calls
    assert (app, tool) == ("kafka", "doc_add_text")
    assert "# Visible title" in args["text"] and "Speaker notes" not in args["text"]
    assert args["text"].startswith(f"hoard://cicero/deck/{deck_id}")
    assert client.svc.hub.links[0][:3] == (
        f"hoard://cicero/deck/{deck_id}", result.json()["uri"], "archived_as",
    )
