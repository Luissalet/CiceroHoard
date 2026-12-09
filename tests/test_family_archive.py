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


def test_archive_timed_speaker_script_from_saved_notes(client, monkeypatch):
    deck_id = client.post("/api/decks", json={"title": "Sample presentation", "language": "en"}).json()["id"]
    decks.add_slide(client.svc, deck_id, title="Opening", notes="Read this sentence aloud.",
                    blocks=[{"type": "text", "text": "Visible-only sample"}])
    decks.add_slide(client.svc, deck_id, title="Closing", notes="These are the backup notes.")
    calls = []

    def archive(app, tool, args, timeout):
        calls.append((app, tool, args))
        return {"ok": True, "result": {"doc": {"id": "sample-script"}}}

    monkeypatch.setattr(client.svc, "family_call", archive)
    result = client.post(f"/api/decks/{deck_id}/rehearsal/archive", json={
        "language": "en", "words_per_minute": 155, "main_slides": 1,
    })
    assert result.status_code == 201, result.json()
    assert result.json() == {"uri": "hoard://kafka/document/sample-script", "title": "Sample presentation — Speaker script"}
    (app, tool, args), = calls
    assert (app, tool) == ("kafka", "doc_add_text")
    text = args["text"]
    assert text.startswith(f"hoard://cicero/deck/{deck_id}\n")
    assert "Words per minute: 155" in text
    assert "Read this sentence aloud." in text and "These are the backup notes." in text
    assert "Support slides" in text and "Visible-only sample" not in text
    assert client.svc.hub.links[0][:3] == (
        f"hoard://cicero/deck/{deck_id}", result.json()["uri"], "archived_as",
    )



def test_archive_selected_slide_text_keeps_order_and_excludes_notes(client, monkeypatch):
    deck_id = client.post("/api/decks", json={"title": "Sample presentation", "language": "en"}).json()["id"]
    first = decks.add_slide(client.svc, deck_id, title="Selected opening", notes="Hidden notes")
    decks.add_slide(client.svc, deck_id, title="Omitted appendix")
    last = decks.add_slide(client.svc, deck_id, title="Selected result")
    calls = []

    def archive(app, tool, args, timeout):
        calls.append((app, tool, args))
        return {"ok": True, "result": {"doc_id": "sample-selection"}}

    monkeypatch.setattr(client.svc, "family_call", archive)
    result = client.post(f"/api/decks/{deck_id}/archive-text", json={"slide_ids": [last["id"], first["id"]]})
    assert result.status_code == 201, result.json()
    assert result.json() == {"uri": "hoard://kafka/document/sample-selection", "title": "Sample presentation — Selection"}
    (app, tool, args), = calls
    assert (app, tool) == ("kafka", "doc_add_text")
    assert args["text"] == f"hoard://cicero/deck/{deck_id}\n\n# Selected result\n\n---\n\n# Selected opening\n"
    assert client.svc.hub.links[0][:3] == (
        f"hoard://cicero/deck/{deck_id}", result.json()["uri"], "archived_as",
    )
