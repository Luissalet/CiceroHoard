"""Exercise the packaged client on invented presentations with an isolated server."""

import re
import tempfile
import threading

import pytest

from cicero_hoard import datasets, decks, visual_review
from cicero_hoard.hoard_link import fam_related
from conftest import new_deck
from test_family_related import READY, served  # noqa: F401


@pytest.mark.parametrize(("width", "lang"), [(1440, "es"), (390, "en")])
def test_family_destinations_are_focused_and_fit_the_viewport(served, tmp_path, width, lang):
    from playwright.sync_api import expect, sync_playwright

    svc, base = served
    title = "Invented " + "LongTitle" * 10
    deck = new_deck(svc, title=title, brief="Invented brief.")
    deck_id = deck["id"]
    text = "😀 Síntesis. This is the exact passage. " + "Invented wrap " * 85
    source = decks.add_source_text(svc, deck_id, "Invented source", text)["id"]
    start = text.index("This")
    stop = text.index(". ", start)
    decks.add_slide(svc, deck_id, title="Invented first slide")
    slide = decks.add_slide(svc, deck_id, title="Invented second slide")["id"]
    dataset = datasets.import_data(svc, datasets.ImportArgs(
        deck_id=deck_id, title="Invented dataset", text="Region,Value\nNorth,2\nSouth,3",
    ))["source_id"]
    with sync_playwright() as p, tempfile.TemporaryDirectory() as profile:
        context = visual_review._launch(p, profile, (width, 900))
        try:
            page = context.new_page()
            page.set_default_timeout(20000)
            page.emulate_media(reduced_motion="reduce")
            page.add_init_script(f"localStorage.setItem('cicero-lang', '{lang}')")
            errors = []
            page.on("pageerror", lambda error: errors.append(str(error)))
            page.on("console", lambda message: errors.append(message.text) if message.type == "error" else None)
            opened = "Abierto desde la familia:" if lang == "es" else "Opened from the family:"
            destinations = [
                (f"deck/{deck_id}?family=1", "h1", title),
                (f"source/{source}?from={start}&to={stop}", "mark", text[start:stop]),
                (f"source/{source}?from=0&to=1", "mark", "😀"),
                (f"source/{dataset}", f"[data-dataset-id='{dataset}']", "2"),
                (f"slide/{slide}", f"[data-slide-id='{slide}']", None),
                ("theme/claro", "h1", "Claro"),
            ]
            for index, (path, selector, label) in enumerate(destinations):
                page.goto(f"{base}/#/{path}")
                target = page.locator(f"{selector}[data-hoard-arrived]")
                expect(target).to_be_focused()
                expect(target).to_have_attribute("tabindex", "-1")
                if label is not None:
                    expect(target).to_contain_text(label)
                expect(page.locator("html")).to_have_attribute("lang", lang)
                expect(page.get_by_role("status").filter(has_text=opened)).to_be_visible()
                assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
                if index in {1, 4, 5}:
                    page.screenshot(path=tmp_path / f"family-{width}-{index}.png")
            expect(page.locator("[data-hoard-arrived]")).to_have_count(0, timeout=8000)
            assert not errors, errors

            for path in ("theme/missing", "source/999999", "slide/missing", "deck/missing?family=1"):
                page.goto(f"{base}/#/{path}")
                expect(page.get_by_role("alert")).to_have_text(
                    "Este elemento ya no está." if lang == "es" else "This item is no longer available."
                )
                expect(page.locator("a.btn[href='#/decks']")).to_be_visible()
        finally:
            context.close()


@pytest.mark.parametrize(("width", "lang"), [(1440, "es"), (390, "en")])
def test_related_handles_slow_down_error_and_empty_and_uses_the_family_relay(served, tmp_path, monkeypatch, width, lang):
    from playwright.sync_api import expect, sync_playwright

    svc, base = served
    deck = new_deck(svc, title="Invented family deck", brief="Invented brief.")
    request_count = 0
    opens = []
    release = threading.Event()

    def related(**kwargs):
        nonlocal request_count
        request_count += 1
        response = (
            READY,
            {"ok": False, "reason": "memory_unavailable"},
            {"ok": False, "reason": "memory_error"},
            {"ok": True, "items": []},
        )[request_count - 1]
        if request_count == 1:
            assert release.wait(15)
        return {"apps": [], **response}

    monkeypatch.setattr(fam_related, "related", related)

    def relay(route):
        request = route.request
        opens.append((request.method, request.post_data_json if request.method == "POST" else request.url))
        route.fulfill(status=200, json={"ok": True, "url": base, "exact": True,
                                       "app": "links", "app_name": "Links", "action": "start", "opened": True})

    with sync_playwright() as p, tempfile.TemporaryDirectory() as profile:
        context = visual_review._launch(p, profile, (width, 900))
        try:
            page = context.new_page()
            page.set_default_timeout(20000)
            page.add_init_script(f"localStorage.setItem('cicero-lang', '{lang}')")
            errors = []
            page.on("pageerror", lambda error: errors.append(str(error)))
            page.on("console", lambda message: errors.append(message.text) if message.type == "error" else None)
            page.route(re.compile(r"/api/family/open(?:\?|$)"), relay)
            page.goto(f"{base}/#/deck/{deck['id']}/brief")
            widget = page.locator("hoard-related")
            widget.scroll_into_view_if_needed()
            slow_text = "Sigue buscando…" if lang == "es" else "Still looking…"
            expect(page.get_by_text(slow_text)).to_be_visible()
            release.set()
            result = widget.get_by_role("link", name=re.compile("Guía de ventas"))
            expect(result).to_be_visible()
            expect(page.get_by_text(slow_text)).to_be_hidden()
            related_label = "Relacionado (1)" if lang == "es" else "Related (1)"
            page.get_by_role("button", name=related_label).press("Enter")
            expect(page.locator("[data-related-for]")).to_be_focused()
            result.press("Enter")
            dialog = page.get_by_role("alertdialog")
            expect(dialog).to_be_visible()
            assert len(opens) == 1 and opens[0][0] == "GET"
            dialog.press("Escape")
            expect(result).to_be_focused()
            result.press("Enter")
            dialog.get_by_role("button", name=re.compile("Arrancar|Start")).press("Enter")
            page.wait_for_function("!document.querySelector('hoard-related').shadowRoot.querySelector('a').hasAttribute('aria-busy')")
            assert [method for method, _ in opens] == ["GET", "GET", "POST"]
            asked = dict(opens[-1][1])
            assert asked.pop("origin")["uri"].startswith("hoard://cicero/deck/")      # where to come back to
            assert asked.pop("mode", "window") == "window"                               # the person is at this computer
            assert asked == {"uri": "hoard://links/link/7", "start": True}
            page.screenshot(path=tmp_path / f"related-{width}.png")
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
            states = (
                "La memoria central no está en marcha." if lang == "es" else "The central memory is not running.",
                "La memoria central no ha podido contestar." if lang == "es" else "The central memory could not answer.",
                "Nada relacionado en otras aplicaciones" if lang == "es" else "Nothing related in other apps",
            )
            widget.evaluate("element => element.refresh()")
            for state in states:
                expect(widget.get_by_text(state)).to_be_visible()
                retry = widget.get_by_role("button", name="Reintentar" if lang == "es" else "Retry")
                if state != states[-1]:
                    retry.press("Enter")
            assert request_count == 4 and not errors, errors
        finally:
            release.set()
            context.close()
