"""A presentation says where it is left and opens there again: the packaged client with a stand-in for the family's place.js."""

import tempfile

import pytest

from cicero_hoard import decks, visual_review
from conftest import new_deck
from test_family_related import READY, served  # noqa: F401

# The real place.js of the shared package writes over what it finds: each look gives the stand-in again.
PLACE = ("(() => { const track = (uri, options) => { window.told = { uri, options, over: false }; return () => { window.told.over = true; }; };"
         " Object.defineProperty(window, 'hoardPlace', { get: () => ({ track }), set() {} }); })();")


@pytest.mark.parametrize("width", [1440, 390])
def test_a_deck_is_left_and_taken_up_again(served, width):  # noqa: F811
    from playwright.sync_api import sync_playwright

    svc, base = served
    deck = new_deck(svc, title="Marea baja", brief="Invented brief.")
    deck_id = deck["id"]
    first = decks.add_slide(svc, deck_id, title="Por qué ahora", blocks=[{"type": "bullets", "items": ["El faro cierra en enero"]}])["id"]
    second = decks.add_slide(svc, deck_id, title="Lo que falta")["id"]
    decks.set_approval(svc, deck_id, first, True)
    with sync_playwright() as p, tempfile.TemporaryDirectory() as profile:
        context = visual_review._launch(p, profile, (width, 900))
        try:
            page = context.new_page()
            page.set_default_timeout(20000)
            page.add_init_script("localStorage.setItem('cicero-lang', 'es');" + PLACE)
            page.goto(f"{base}/#/deck/{deck_id}/slides?slide={first}")
            page.wait_for_function("window.told")
            told = page.evaluate("({uri: told.uri, title: told.options.title(), text: told.options.text(), where: told.options.where(), left: told.options.left(), view: told.options.view()})")
            assert told["uri"] == f"hoard://cicero/deck/{deck_id}" and told["title"] == "Marea baja" and told["where"] == "Por qué ahora"
            assert "El faro cierra en enero" in told["text"] and told["view"] == {"tab": "slides", "slide": first}
            assert "Sin contenido: Lo que falta" in told["left"] and any("por aprobar" in line for line in told["left"])
            # the address said where to go: opening it does not take the person elsewhere; asking for it does
            page.evaluate(f"told.options.restore({{tab: 'slides', slide: '{second}'}})")
            page.wait_for_timeout(200)
            assert f"slide={first}" in page.url
            page.evaluate(f"told.options.restore({{tab: 'slides', slide: '{second}'}}, {{}}, true)")
            page.wait_for_function("told.options.where() === 'Lo que falta'")

            # opened from outside, without a place: where it was left
            page.goto(f"{base}/#/decks")
            page.wait_for_function("told.over")
            page.evaluate("window.told = null")
            page.goto(f"{base}/#/deck/{deck_id}?family=1")
            page.wait_for_function("window.told")
            assert page.evaluate("told.options.view().tab") == "brief"
            page.evaluate(f"told.options.restore({{tab: 'slides', slide: '{second}'}})")
            page.wait_for_function("told.options.view().tab === 'slides' && told.options.where() === 'Lo que falta'")
            assert not page.evaluate("told.over"), "changing the tab is still being on it"
            # a slide that is gone: the tab, without failing
            page.evaluate("told.options.restore({tab: 'slides', slide: 'gone'}, {}, true)")
            page.wait_for_function("told.options.where() === 'Por qué ahora'")
        finally:
            context.close()
