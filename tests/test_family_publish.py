"""Memory publication sends a stable deck card with only its public fields."""

from cicero_hoard import decks
from cicero_hoard.hoard_link import fam_know


def test_publish_memory_updates_one_card_without_speaker_notes(client, monkeypatch):
    received = []

    def remember(item, *, idempotency_key, timeout_s):
        received.append((item, idempotency_key))
        return {"ok": True}

    monkeypatch.setattr(fam_know, "remember", remember)
    deck_id = client.post("/api/decks", json={"title": "Sample deck", "brief": "Summary of the experiment"}).json()["id"]
    decks.add_slide(client.svc, deck_id, title="Results", notes="Speaker notes")
    route = f"/api/decks/{deck_id}/memory"
    result = client.post(route)
    assert result.status_code == 200 and result.json()["status"] == "published"
    assert client.post(route).json()["uri"] == result.json()["uri"]
    client.patch(f"/api/decks/{deck_id}", json={"title": "Updated sample deck"})
    assert client.post(route).json()["uri"] == result.json()["uri"]
    assert {item["uri"] for item, _ in received} == {f"hoard://cicero/deck/{deck_id}"}
    assert received[0][1] == received[1][1] != received[2][1]
    assert received[2][0]["title"] == "Updated sample deck"
    assert received[2][0]["text"] == "Summary of the experiment"
    assert "Speaker notes" not in repr(received)
