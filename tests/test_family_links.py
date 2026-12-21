"""«Enlaces de la familia» in Cicero: the open/describe routes and the script, mounted ahead of the single page app and
behind the guard, and the brief view linking a family URI written in a source and in the brief. The hub and the
memory are never reached: fam_open's calls are replaced by invented answers. All data is invented."""
from __future__ import annotations

import json
import re
import tempfile
import threading
import time

import pytest

from cicero_hoard import decks
from cicero_hoard.hoard_link import fam_open
from cicero_hoard.main import create_app
from conftest import make_services, new_deck

URI = "hoard://kafka/document/41"


def test_the_routes_are_installed_ahead_of_the_single_page_app(client):
    script = client.get(fam_open.SCRIPT_PATH)
    assert script.status_code == 200 and "javascript" in script.headers["content-type"]
    assert "hoardLinks" in script.text and "customElements" in script.text
    paths = [getattr(route, "path", "") for route in client.app.router.routes]
    catch_all = next(i for i, path in enumerate(paths) if path.endswith(":path}") and not path.startswith("/api/"))
    for path in (fam_open.OPEN_PATH, fam_open.OPEN_PATH + fam_open.DESCRIBE_SUFFIX, fam_open.SCRIPT_PATH):
        assert paths.index(path) < catch_all, path
    bad = client.get(fam_open.OPEN_PATH, params={"uri": "not a uri"})
    assert bad.status_code == 400 and bad.json() == {"ok": False, "reason": "bad_uri"}
    assert bad.headers["cache-control"] == "no-store"


def test_resolve_describe_and_open_relay_the_shared_answers(client, monkeypatch):
    calls = []
    monkeypatch.setattr(fam_open, "open_target", lambda uri, locator=None, **kw: calls.append(("resolve", uri, locator, kw.get("full")))
                        or {"ok": True, "url": "http://127.0.0.1:5200/#/documentos/41", "app": "kafka", "exact": True})
    monkeypatch.setattr(fam_open, "describe", lambda uri, **kw: calls.append(("describe", uri))
                        or {"ok": True, "uri": uri, "app": "kafka", "title": "Contrato de transporte", "known": True})
    monkeypatch.setattr(fam_open, "open_in_app", lambda uri, locator=None, **kw: calls.append(("open", uri, locator, kw.get("start")))
                        or {"ok": False, "status": 409, "code": "not_running", "action": "start"})
    got = client.get(fam_open.OPEN_PATH, params={"uri": URI, "locator": "page:3"})
    assert got.status_code == 200 and got.json()["exact"] is True
    assert client.get(fam_open.OPEN_PATH + "/describe", params={"uri": URI}).json()["title"] == "Contrato de transporte"
    posted = client.post(fam_open.OPEN_PATH, json={"uri": URI, "start": "yes"})
    assert posted.status_code == 409 and posted.json()["code"] == "not_running"
    assert calls == [("resolve", URI, "page:3", True), ("describe", URI), ("open", URI, None, False)]


def test_the_routes_stay_behind_the_guard(client):
    cross = client.post(fam_open.OPEN_PATH, json={"uri": URI}, headers={"Origin": "http://evil.example"})
    assert cross.status_code == 403
    foreign = client.get(fam_open.OPEN_PATH, params={"uri": URI}, headers={"Host": "evil.example"})
    assert foreign.status_code >= 400


@pytest.fixture
def served(tmp_path):
    import uvicorn

    from cicero_hoard.hoard_link import net

    svc = make_services(tmp_path)
    port = net.free_port()
    server = uvicorn.Server(uvicorn.Config(create_app(svc.config, svc), host="127.0.0.1", port=port, log_level="warning"))
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    deadline = time.monotonic() + 20
    while not server.started and time.monotonic() < deadline:
        time.sleep(0.05)
    assert server.started, "the app did not start"
    try:
        yield svc, f"http://127.0.0.1:{port}"
    finally:
        server.should_exit = True
        thread.join(timeout=10)


def test_the_brief_view_links_the_uris_of_a_source_and_of_the_brief(served):
    from playwright.sync_api import sync_playwright

    from cicero_hoard import visual_review as vr

    svc, base = served
    d = new_deck(svc, title="Revisión trimestral", brief=f"Partir del contrato {URI} y de las ventas.")
    decks.add_source_text(svc, d["id"], "Informe de ventas", f"Ver también {URI}#page:3, firmado en septiembre.")

    def describe(route):
        route.fulfill(status=200, content_type="application/json",
                      body=json.dumps({"ok": True, "uri": URI, "app": "kafka", "kind": "document", "id": "41",
                                       "title": "Contrato de transporte", "app_name": "Kafka's Hoard", "known": True}))

    with sync_playwright() as p, tempfile.TemporaryDirectory() as profile:
        context = vr._launch(p, profile)
        try:
            page = context.new_page()
            errors: list[str] = []
            page.on("pageerror", lambda error: errors.append(str(error)))
            page.route("**/api/family/open/describe?*", describe)
            page.goto(f"{base}/#/deck/{d['id']}/brief")
            # the brief is a textarea (never linked): its URIs are listed, linked, under it
            under = page.locator("[data-links-of] a.hoard-uri")
            under.first.wait_for(timeout=15000)
            assert under.first.get_attribute("data-hoard-uri") == URI
            page.get_by_role("button", name=re.compile("Ver texto|Show text")).first.click()
            link = page.locator("[data-source-id] a.hoard-uri")
            link.first.wait_for(timeout=15000)
            assert link.first.get_attribute("data-hoard-uri") == URI
            assert link.first.get_attribute("data-hoard-locator") == "page:3"
            page.wait_for_function("document.querySelector('[data-source-id] a.hoard-uri').textContent.includes('Contrato de transporte')",
                                   timeout=15000)
            box = page.locator("[data-source-id] [data-family-links]").first
            assert "firmado en septiembre" in box.inner_text()
            # closing and opening again links it again (a new block, no React text update over split nodes)
            page.get_by_role("button", name=re.compile("Ocultar texto|Hide text")).first.click()
            page.get_by_role("button", name=re.compile("Ver texto|Show text")).first.click()
            page.locator("[data-source-id] a.hoard-uri").first.wait_for(timeout=15000)
            assert not errors, errors
        finally:
            context.close()

