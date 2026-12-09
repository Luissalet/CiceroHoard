"""A presentation copy owns editable slides, citations and assets."""

from io import BytesIO

from PIL import Image

from cicero_hoard import decks


def test_duplicate_deck_remaps_references_and_keeps_the_copy_editable(client):
    svc = client.svc
    original = client.post("/api/decks", json={"title": "Sample presentation", "language": "en"}).json()
    deck_id = original["id"]
    source = decks.add_source_text(svc, deck_id, "Sample source", "The experiment measured 4 units.")
    image = BytesIO()
    Image.new("RGB", (4, 4), "red").save(image, format="PNG")
    asset = decks.add_asset(svc, deck_id, image.getvalue(), "sample.png")["asset_id"]
    first = decks.add_slide(svc, deck_id, title="Summary")
    decks.add_slide(
        svc, deck_id, title="Evidence", notes="Explain the example.", sources=[source["id"]],
        blocks=[{"type": "image", "asset_id": asset, "action": {"kind": "slide", "slide_id": first["id"]}}],
    )

    svc.animations_set(deck_id, {"slides": {first["id"]: {"mode": "none"}}})
    response = client.post(f"/api/decks/{deck_id}/duplicate")
    assert response.status_code == 201, response.json()
    copy = response.json()
    assert copy["title"] == "Sample presentation (copy)"
    assert copy["id"] != deck_id
    copied_source = copy["sources"][0]["id"]
    assert copied_source != source["id"]
    copied_slide = copy["slides"][1]
    copied_asset = copied_slide["blocks"][0]["asset_id"]
    assert copied_asset != asset
    assert copied_slide["sources"] == [copied_source]
    assert copied_slide["blocks"][0]["action"]["slide_id"] == copy["slides"][0]["id"]
    assert copied_slide["notes"] == "Explain the example."
    assert svc.animations_get(copy["id"])["slides"] == {copy["slides"][0]["id"]: {"mode": "none"}}
    decks.delete_deck(svc, deck_id, confirm=True)
    assert decks.asset_info(svc, copied_asset)["path"].read_bytes() == image.getvalue()
    assert svc.export(copy["id"], "pptx")["bytes"] > 0
