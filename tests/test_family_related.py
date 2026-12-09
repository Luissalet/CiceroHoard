"""«Related across the family» in Cicero: the routes, the scope the server imposes, and the element in the brief view.

The family memory is never reached: ``fam_know.recall`` and the hub's app list are replaced by invented answers, and the
browser test answers the element's requests itself. All data is invented."""
from __future__ import annotations

import json
import re
import tempfile
import threading
import time
from urllib.parse import parse_qs, urlsplit

import pytest

from cicero_hoard import decks
from cicero_hoard.hoard_link import fam_related
from cicero_hoard.main import RELATED_SCOPE, create_app
from conftest import make_services, new_deck

PERSONAL = {"sphere": "personal", "project": None, "world": None}
WORK = {"sphere": "work", "project": "Atalaya", "world": None}


def hit(uri, title, scope, snippet="", score=0.5):
    return {"uri": uri, "kind": uri.split("/")[3], "title": title, "scope": scope, "by_app": uri.split("/")[2],
            "snippet": snippet, "score": score, "locator": None, "source": {}}


@pytest.fixture
def memory(monkeypatch):
    """A stand-in for the family memory: records each question and answers with invented hits of several apps."""
    asked: list[dict] = []
    hits = [hit("hoard://links/link/7", "Guía de ventas del tercer trimestre", PERSONAL, "Ventas del trimestre por canal", 0.9),
            hit("hoard://kafka/document/41", "Contrato de transporte", PERSONAL, "Renegociar el transporte", 0.8),
            hit("hoard://cicero/source/abc", "Otra fuente de Cicero", PERSONAL, "No debe aparecer", 0.7),
            hit("hoard://talos/digest/meeting-9", "Reunión del proyecto Atalaya", WORK, "Ámbito de trabajo", 0.95)]

    def recall(query, *, scope=None, **kwargs):
        asked.append({"query": query, "scope": scope, **kwargs})
        return {"ok": True, "result": {"hits": hits}}

    monkeypatch.setattr(fam_related._know, "recall", recall)
    monkeypatch.setattr(fam_related, "_apps", lambda timeout: {"links": {"name": "Links's Hoard", "url": "http://127.0.0.1:9"}})
    fam_related.forget()
    yield asked
    fam_related.forget()


def test_the_routes_are_installed_ahead_of_the_single_page_app(client):
    script = client.get("/api/family/related.js")
    assert script.status_code == 200 and "javascript" in script.headers["content-type"]
    assert "customElements.define" in script.text and "hoard-related" in script.text
    paths = [getattr(route, "path", "") for route in client.app.router.routes]
    catch_all = next(i for i, path in enumerate(paths) if "{" in path and path.endswith(":path}"))
    assert paths.index("/api/family/related") < catch_all and paths.index("/api/family/related/open") < catch_all
    # JSON, not the page: the SPA does not swallow the route
    assert client.get("/api/family/related", params={"title": ""}).json()["reason"] == "no_query"


def test_the_server_imposes_the_personal_scope_whatever_the_page_asks(client, memory):
    answer = client.get("/api/family/related", params={"uri": "hoard://cicero/deck/d1", "title": "Revisión trimestral",
                                                         "text": "Ventas del tercer trimestre de la tienda Norte", "scope": "work"})
    assert answer.status_code == 200 and answer.headers["cache-control"] == "no-store"
    body = answer.json()
    assert body["ok"] is True
    assert memory[-1]["scope"] == RELATED_SCOPE == {"sphere": "personal"}
    assert memory[-1]["query"].startswith("Revisión trimestral")
    # other apps only, never Cicero itself, never another sphere; grouped by app with the hub's names
    assert [item["uri"] for item in body["items"]] == ["hoard://links/link/7", "hoard://kafka/document/41"]
    assert [row["app"] for row in body["apps"]] == ["links", "kafka"]
    assert body["apps"][0]["name"] == "Links's Hoard"
    # a JSON scope from the page is ignored too
    client.get("/api/family/related", params={"title": "Otra", "scope": json.dumps(WORK)})
    assert memory[-1]["scope"] == {"sphere": "personal"}


def test_a_memory_that_is_down_answers_quietly(client, monkeypatch):
    monkeypatch.setattr(fam_related._know, "recall", lambda *a, **k: {"ok": False, "kind": "hub_down"})
    fam_related.forget()
    body = client.get("/api/family/related", params={"title": "Revisión trimestral"}).json()
    assert body["ok"] is False and body["reason"] == "memory_unavailable" and body["items"] == []
    fam_related.forget()


# ---------------------------------------------------------------------------------------------------------------------
# the brief view in a headless browser
# ---------------------------------------------------------------------------------------------------------------------

READY = {"ok": True, "reason": None, "took_ms": 3, "terms": ["ventas", "trimestre"],
         "items": [{"uri": "hoard://links/link/7", "title": "Guía de ventas", "app": "links", "kind": "link",
                    "snippet": "Ventas del trimestre por canal", "when": "2026-11-02T10:00:00Z", "locator": None, "score": 0.9}],
         "apps": [{"app": "links", "name": "Links's Hoard", "url": "", "icon": "", "count": 1}]}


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


def test_the_brief_view_asks_about_the_deck_and_then_about_the_open_source(served):
    from playwright.sync_api import sync_playwright

    from cicero_hoard import visual_review as vr

    svc, base = served
    d = new_deck(svc, title="Revisión trimestral", brief="Ventas del tercer trimestre de la tienda Norte.")
    source = decks.add_source_text(svc, d["id"], "Informe de ventas", "Ventas del tercer trimestre. Septiembre fue el mejor mes.")
    source_id = str(source["id"] if isinstance(source, dict) and "id" in source else decks.deck_view(svc, d["id"])["sources"][0]["id"])
    asked: list[dict] = []

    def answer(route):
        query = {k: v[0] for k, v in parse_qs(urlsplit(route.request.url).query).items()}
        asked.append(query)
        route.fulfill(status=200, content_type="application/json", body=json.dumps(READY))

    with sync_playwright() as p, tempfile.TemporaryDirectory() as profile:
        context = vr._launch(p, profile)
        try:
            page = context.new_page()
            errors: list[str] = []
            page.on("pageerror", lambda error: errors.append(str(error)))
            page.route("**/api/family/related?*", answer)
            page.goto(f"{base}/#/deck/{d['id']}/brief")
            element = page.locator("hoard-related")
            element.wait_for(state="attached", timeout=15000)
            assert element.get_attribute("uri") == f"hoard://cicero/deck/{d['id']}"
            assert element.get_attribute("item-title") == "Revisión trimestral" and element.get_attribute("title") is None
            first = element.element_handle()
            assert element.get_attribute("text-from") == "#cicero-related-text"
            assert element.get_attribute("data-private") is None
            element.scroll_into_view_if_needed()
            page.wait_for_function("document.querySelector('hoard-related').state === 'ready'", timeout=15000)
            assert asked[-1]["uri"] == f"hoard://cicero/deck/{d['id']}" and asked[-1]["title"] == "Revisión trimestral"
            assert "tienda Norte" in asked[-1]["text"] and "scope" not in asked[-1]
            assert "Guía de ventas" in element.evaluate("e => e.shadowRoot.textContent")

            page.get_by_role("button", name=re.compile("Ver texto|Show text")).first.click()
            page.wait_for_function(f"document.querySelector('hoard-related').getAttribute('uri') === "
                                   f"{json.dumps('hoard://cicero/source/' + source_id)}", timeout=10000)
            page.locator("hoard-related").scroll_into_view_if_needed()
            page.wait_for_function("document.querySelector('hoard-related').state === 'ready'", timeout=15000)
            assert asked[-1]["title"] == "Informe de ventas" and "Septiembre" in asked[-1]["text"]
            page.get_by_role("button", name=re.compile("Ocultar texto|Hide text")).first.click()
            page.wait_for_function(f"document.querySelector('hoard-related').getAttribute('uri') === "
                                   f"{json.dumps('hoard://cicero/deck/' + d['id'])}", timeout=10000)
            # one element for the deck and its sources: the same node with new attributes (no remount)
            assert page.evaluate("e => e === document.querySelector('hoard-related')", first)
            assert not errors, errors
        finally:
            context.close()
