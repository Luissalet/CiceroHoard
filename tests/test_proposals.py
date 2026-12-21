"""An agent proposes changes to a presentation; the person keeps some, discards some, edits one meanwhile and undoes one."""

from __future__ import annotations

import pytest

from cicero_hoard import decks as store
from cicero_hoard import proposals as adapter
from cicero_hoard.hoard_link.fam_proposals import diff

NOTES = ("Las ventas suben un 12 % en el trimestre. El margen se mantiene en el 31 %. Falta cerrar el dato de Lisboa. "
         "Hay que dar las gracias al equipo de campo. La siguiente revisión es en marzo.")


@pytest.fixture
def svc(client):
    return client.app.state.services


@pytest.fixture
def deck(client, svc):
    deck_id = client.post("/api/decks", json={"title": "Trimestre", "brief": "Resultados"}).json()["id"]
    slides = [store.add_slide(svc, deck_id, title="Resultados", layout="title", subtitle="Tercer trimestre"),
              store.add_slide(svc, deck_id, title="Ventas", notes=NOTES, blocks=[{"type": "bullets", "items": ["Suben un 12 %", "Hogar aporta el 38 %", "Septiembre fue el mejor mes"]}]),
              store.add_slide(svc, deck_id, title="Margen", blocks=[{"type": "text", "text": "El margen aguanta."}, {"type": "metrics", "items": [{"value": "31 %", "label": "Margen"}]}]),
              store.add_slide(svc, deck_id, title="Relleno"), store.add_slide(svc, deck_id, title="Cierre", notes="Gracias.")]
    return deck_id, [s["id"] for s in slides]


def agent(client, svc, session="run-1"):
    def call(name, **arguments):
        res = client.post("/api/agent/call", json={"name": name, "arguments": arguments, "reason": "Lo pide el encargo"},
                          headers={"Authorization": f"Bearer {svc.token}", "X-Agent-Id": "faustus", "X-Agent-Session": session})
        assert res.status_code == 200, res.text
        return res.json()
    return call


def test_ten_changes_five_kept_four_discarded_one_stale_one_undone(client, svc, deck):
    deck_id, ids = deck
    call = agent(client, svc)
    uri = f"hoard://cicero/deck/{deck_id}"
    pid = call("proposal_open", uri=uri, request="Déjala en ocho minutos y corrige las cifras")["id"]
    before = store.deck_view(svc, deck_id)

    call("deck_update", deck_id=deck_id, title="Trimestre en ocho minutos")
    call("slide_update", deck_id=deck_id, slide_id=ids[1], title="Las ventas suben un 9 %",
         notes=NOTES.replace("12 %", "9 %").replace("Falta cerrar el dato de Lisboa. ", ""),
         blocks=[{"type": "bullets", "items": ["Suben un 9 %", "Hogar aporta el 38 %", "Septiembre fue el mejor mes del año"]}])
    new = call("slide_add", deck_id=deck_id, after_id=ids[2], title="Riesgos", blocks=[{"type": "bullets", "items": ["Rotación al 9 %"]}])["id"]
    call("slide_update", deck_id=deck_id, slide_id=new, title="Riesgos y plazos")
    call("slide_delete", deck_id=deck_id, slide_id=ids[3], confirm=True)
    call("slide_update", deck_id=deck_id, slide_id=ids[2], title="El margen aguanta")
    call("slides_reorder", deck_id=deck_id, order=[ids[0], ids[2], new, ids[1], ids[4]])
    seen = call("deck_get", deck_id=deck_id)
    assert [s["title"] for s in seen["slides"]] == ["Resultados", "El margen aguanta", "Riesgos y plazos", "Las ventas suben un 9 %", "Cierre"]
    after = store.deck_view(svc, deck_id)
    assert after["slides"] == before["slides"] and after["title"] == "Trimestre"           # the real one has not moved
    assert len(svc.db.query("SELECT * FROM revisions WHERE slide_id = ?", (ids[1],))) == 1

    call("proposal_ready", proposal=pid, summary="Cambio las cifras y añado los riesgos")
    got = client.get(f"/api/family/proposals/{pid}").json()
    by_label = {(c["label"], c["op"]) for c in got["changes"]}
    assert got["counts"]["total"] == 10 and got["status"] == "ready", by_label
    assert ("Diapositiva 2, viñetas", "set") in by_label and ("Presentación, título", "set") in by_label

    def n_of(**want):
        return next(c["n"] for c in got["changes"] if all((c[k] or "") == v if k != "has" else v in str(c["before"]) for k, v in want.items()))

    client.patch(f"/api/decks/{deck_id}/slides/{ids[2]}", json={"title": "Margen bruto"})      # the person edits one meanwhile
    title, figures = n_of(path=f"slides/{ids[1]}/title"), n_of(path=f"slides/{ids[1]}/notes", has="12 %")
    lisbon, bullet = n_of(path=f"slides/{ids[1]}/notes", has="Lisboa"), next(c["n"] for c in got["changes"] if "blocks" in c["path"])
    risks, filler, stale = n_of(path=f"slides/{new}"), n_of(op="delete"), n_of(path=f"slides/{ids[2]}/title")
    keep = [title, figures, bullet, risks, filler]
    rest = [c["n"] for c in got["changes"] if c["n"] not in (*keep, stale)]
    assert lisbon in rest and len(rest) == 4

    page = client.get(f"/api/decks/{deck_id}/slides/{new}/preview.html", params={"proposal": pid})
    assert page.status_code == 200 and "Riesgos y plazos" in page.text
    assert client.get(f"/api/decks/{deck_id}/slides/{new}/preview.html").status_code == 404

    out = client.post(f"/api/family/proposals/{pid}/decide", json={"keep": keep, "discard": rest}).json()
    assert len(out["kept"]) == 5 and len(out["discarded"]) == 4 and not out["failed"], out
    assert out["proposal"]["counts"] == {"total": 10, "pending": 0, "kept": 5, "discarded": 4, "stale": 1} and out["proposal"]["status"] == "closed"
    view = store.deck_view(svc, deck_id)
    assert [s["title"] for s in view["slides"]] == ["Resultados", "Las ventas suben un 9 %", "Margen bruto", "Riesgos y plazos", "Cierre"]
    sales = view["slides"][1]
    assert "un 9 %" in sales["notes"] and "Lisboa" in sales["notes"] and sales["blocks"][0]["items"][0] == "Suben un 9 %"
    assert view["slides"][3]["id"] == new and view["title"] == "Trimestre"
    reasons = [r["reason"] for r in client.get(f"/api/decks/{deck_id}/slides/{ids[1]}/revisions").json()["items"]]
    assert reasons.count("proposal") == 3

    undone = client.post(f"/api/family/proposals/{pid}/undo", json={"changes": [filler]}).json()
    assert undone["proposal"]["status"] == "ready" and undone["proposal"]["counts"]["pending"] == 1
    assert [s["id"] for s in store.deck_view(svc, deck_id)["slides"]].count(ids[3]) == 1


def test_a_document_goes_out_and_back_the_same(svc, deck):
    deck_id, ids = deck
    doc = adapter.load(svc, deck_id)
    assert doc["slides"][1]["blocks"][0]["items"] == "Suben un 12 %\nHogar aporta el 38 %\nSeptiembre fue el mejor mes"
    raw = store.get_slide(svc, deck_id, ids[1])["blocks"]
    assert [adapter._block_in(b) for b in adapter.blocks_out(raw)] == raw
    assert diff(doc, adapter.load(svc, deck_id)) == []


def test_by_hand_and_whole_calls(client, svc, deck):
    deck_id, ids = deck
    call = agent(client, svc, "run-2")
    pid = call("proposal_open", uri=f"hoard://cicero/deck/{deck_id}", request="Cambios sueltos")["id"]
    block = f"slides/{ids[2]}/blocks/_1/items"
    call("proposal_add", proposal=pid, changes=[
        {"path": block, "after": [{"value": "33 %", "label": "Margen"}], "reason": "Cifra nueva"},
        {"path": f"slides/{ids[4]}/subtitle", "after": "Y ahora, preguntas"}, {"path": "slides/nueva", "after": {"title": "Anexo", "layout": "bullets"}}])
    out = call("slides_approve", deck_id=deck_id, approved=True)
    assert out["proposed"] is True
    got = client.get(f"/api/family/proposals/{pid}").json()
    assert [c["op"] for c in got["changes"]] == ["set", "set", "insert", "call"] and got["changes"][0]["label"] == "Diapositiva 3, cifras"
    done = client.post(f"/api/family/proposals/{pid}/decide", json={"keep": "all"}).json()
    assert len(done["kept"]) == 4 and not done["failed"], done
    view = store.deck_view(svc, deck_id)
    assert view["slides"][2]["blocks"][1]["items"][0]["value"] == "33 %" and view["slides"][5]["title"] == "Anexo"
    assert all(s["status"] == "approved" for s in view["slides"])
    client.post(f"/api/family/proposals/{pid}/undo", json={})
    view = store.deck_view(svc, deck_id)
    assert len(view["slides"]) == 5 and view["slides"][2]["blocks"][1]["items"][0]["value"] == "31 %" and not view["slides"][4]["subtitle"]
