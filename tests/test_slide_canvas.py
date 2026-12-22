"""The slide written on the slide: what each text says about its place, and the page driven like a person does."""

import tempfile

import pytest

from cicero_hoard import decks, visual_review
from conftest import new_deck
from test_family_related import served  # noqa: F401

BLOCKS = [
    {"type": "bullets", "items": ["First point", "Second point"]},
    {"type": "table", "headers": ["A", "B"], "rows": [["1", "2"]]},
]


def test_the_draft_is_drawn_with_the_place_of_every_text_and_nothing_is_saved(client):
    deck = client.post("/api/decks", json={"title": "Invented"}).json()
    slide = client.post(f"/api/decks/{deck['id']}/slides", json={"layout": "bullets", "title": "Saved", "blocks": BLOCKS}).json()
    slide = slide.get("slide", slide)
    base = f"/api/decks/{deck['id']}/slides/{slide['id']}"
    drawn = client.post(f"{base}/draft.html", json={"title": "", "layout": "two_column", "blocks": [BLOCKS[1], {"type": "text", "text": "One\nTwo"}, {"type": "text", "text": ""}]})
    assert drawn.status_code == 200
    html = drawn.text
    assert 'data-edit="title" data-hint' in html                     # an empty title can be pressed and written
    assert 'data-block="0"' in html and 'data-edit="headers/1"' in html and 'data-edit="rows/0/1"' in html
    assert 'data-block="1"' in html and 'data-edit="text/1"' in html and 'data-block="2"' in html
    assert client.get(base).json()["title"] == "Saved"
    plain = client.get(f"{base}/preview.html").text
    assert "data-edit" not in plain and "data-hint" not in plain     # what is exported and shown has no marks


def test_the_library_draws_a_presentation_without_slides(client):
    deck = client.post("/api/decks", json={"title": "Nothing yet"}).json()
    assert "Nothing yet" in client.get(f"/api/decks/{deck['id']}/cover.html").text


@pytest.fixture
def page(served, tmp_path):  # noqa: F811
    from playwright.sync_api import sync_playwright

    svc, base = served
    with sync_playwright() as p, tempfile.TemporaryDirectory() as profile:
        context = visual_review._launch(p, profile, (1440, 900))
        try:
            page = context.new_page()
            page.set_default_timeout(15000)
            page.add_init_script("localStorage.setItem('cicero-lang', 'en')")
            page.errors = []
            page.on("pageerror", lambda error: page.errors.append(str(error)))
            yield svc, base, page
            assert not page.errors
        finally:
            context.close()


def _open(svc, base, page, *slides):
    deck = new_deck(svc, title="Invented deck")["id"]
    ids = [decks.add_slide(svc, deck, **slide)["id"] for slide in slides]
    page.goto(f"{base}/#/deck/{deck}/slides?slide={ids[0]}")
    canvas = page.frame_locator(".lienzo iframe")
    canvas.locator("[data-edit]").first.wait_for()
    return deck, ids, canvas


def test_writing_splitting_joining_and_undoing_on_the_slide(page):
    from playwright.sync_api import expect

    svc, base, tab = page
    deck, (slide,), canvas = _open(svc, base, tab, {"title": "Before", "blocks": BLOCKS[:1]})
    canvas.locator('[data-edit="title"]').click()
    tab.keyboard.press("Control+a")
    tab.keyboard.type("After")
    canvas.locator('[data-edit="items/1"]').click()
    tab.keyboard.press("End")
    tab.keyboard.press("Enter")
    tab.keyboard.type("Third point")
    expect(canvas.locator('[data-edit="items/2"]')).to_have_text("Third point")
    tab.keyboard.press("Home")
    tab.keyboard.press("Backspace")
    expect(canvas.locator('[data-edit="items/1"]')).to_have_text("Second pointThird point")
    tab.keyboard.press("Escape")
    expect(tab.get_by_role("button", name="Save", exact=True)).to_be_enabled()
    tab.keyboard.press("Control+z")
    expect(canvas.locator('[data-edit="items/2"]')).to_have_text("Third point")
    tab.keyboard.press("Control+s")
    expect(tab.get_by_role("button", name="Saved", exact=True)).to_be_visible()
    saved = decks.get_slide(svc, deck, slide)
    assert saved["title"] == "After"
    assert saved["blocks"][0]["items"] == ["First point", "Second point", "Third point"]


def test_leaving_a_slide_keeps_what_was_written(page):
    from playwright.sync_api import expect

    svc, base, tab = page
    deck, (first, second), canvas = _open(svc, base, tab, {"title": "One", "blocks": BLOCKS[:1]}, {"title": "Two", "blocks": []})
    canvas.locator('[data-edit="items/0"]').click()
    tab.keyboard.press("Control+a")
    tab.keyboard.type("Rewritten")
    tab.locator(".tira button").nth(1).click()
    expect(tab.locator(".mesa")).to_have_attribute("data-slide-id", second)
    assert decks.get_slide(svc, deck, first)["blocks"][0]["items"][0] == "Rewritten"
    canvas.locator('[data-edit="title"]').click()
    tab.get_by_label("Speaker notes").last.fill("A few words to say")
    tab.locator(".tira button").nth(0).click()
    expect(tab.locator(".mesa")).to_have_attribute("data-slide-id", first)
    assert decks.get_slide(svc, deck, second)["notes"] == "A few words to say"


def test_a_slide_changed_in_another_window_keeps_both(page):
    from playwright.sync_api import expect

    svc, base, tab = page
    deck, (first, _second), canvas = _open(svc, base, tab, {"title": "One", "notes": "Before"}, {"title": "Two"})
    canvas.locator('[data-edit="title"]').click()
    tab.keyboard.press("Control+a")
    tab.keyboard.type("Mine")
    decks.patch_slide(svc, deck, first, {"title": "Theirs", "notes": "Theirs too"})
    tab.keyboard.press("Control+s")
    expect(tab.get_by_text("This slide was changed in another window")).to_be_visible()
    slide = decks.get_slide(svc, deck, first)
    assert slide["title"] == "Mine" and slide["notes"] == "Theirs too"
    assert len(decks.list_revisions(svc, deck, first)["items"]) == 3


def test_a_slide_that_is_gone_lets_the_person_leave(page):
    svc, base, tab = page
    deck, (first, _second), canvas = _open(svc, base, tab, {"title": "One"}, {"title": "Two"})
    canvas.locator('[data-edit="title"]').click()
    tab.keyboard.press("Control+a")
    tab.keyboard.type("Mine")
    decks.delete_slide(svc, deck, first)
    asked = []
    tab.on("dialog", lambda dialog: (asked.append(dialog.message), dialog.accept()))
    tab.get_by_role("tab", name="Theme").click()
    tab.wait_for_url("**/theme")
    assert asked


def test_a_block_is_placed_by_hand(page):
    from playwright.sync_api import expect

    svc, base, tab = page
    deck, (slide,), canvas = _open(svc, base, tab, {"title": "One", "blocks": [BLOCKS[0], {"type": "text", "text": "Beside"}]})
    tab.get_by_role("button", name="Place by hand").click()
    canvas.locator('[data-edit="text/0"]').click()
    tab.keyboard.press("Escape")
    grip = tab.locator(".marco > b")
    box = grip.bounding_box()
    tab.mouse.move(box["x"] + 8, box["y"] + 8)
    tab.mouse.down()
    tab.mouse.move(box["x"] + 308, box["y"] + 60, steps=6)
    tab.mouse.up()
    tab.keyboard.press("Control+s")
    expect(tab.get_by_role("button", name="Saved", exact=True)).to_be_visible()
    saved = decks.get_slide(svc, deck, slide)
    assert saved["layout"] == "freeform"
    assert saved["blocks"][1]["frame"][0] == 0 or saved["blocks"][1]["frame"][0] > .1
    assert all(block["frame"] for block in saved["blocks"])
