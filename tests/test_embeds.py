"""Things of other apps in a slide: the block each becomes, what a changed original proposes and how it leaves in a file."""

from __future__ import annotations

import base64
import hashlib
import io
import zipfile
from urllib.parse import parse_qs, urlsplit

import pytest

from cicero_hoard import decks as store
from cicero_hoard.hoard_link import fam_inlays

T0 = "2027-01-10T09:00:00Z"
SVG = b'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 40 20" width="40" height="20"><rect width="20" height="20" fill="#333"/></svg>'


def png(colour=(120, 90, 40), size=(64, 40)) -> bytes:
    from PIL import Image
    out = io.BytesIO()
    Image.new("RGB", size, colour).save(out, "PNG")
    return out.getvalue()


class Hub:
    """What the Hub answers about things nobody here knows."""

    def __init__(self):
        self.things, self.placed, self.down = {}, [], False

    def put(self, uri, *blocks, title="", revision="1", files=()):
        kept = {}
        for ext, data in files:
            kept[hashlib.sha256(data).hexdigest()] = {"ext": ext, "data": base64.b64encode(data).decode()}
        self.things[uri] = {"title": title, "revision": revision, "blocks": list(blocks), "files": kept}

    def snapshot(self, uri, part):
        t = self.things[uri]
        return {"ok": True, "uri": uri, "part": part, "app": uri.split("/")[2], "app_name": "Tabula's Hoard", "kind": uri.split("/")[3], "taken": T0,
                **t, "seen": fam_inlays.digest(t["blocks"], part)}

    def __call__(self, method, path, body=None, timeout=0, raw=False):
        if self.down:
            return 0, None
        address = urlsplit(path)
        if address.path == "/api/embeds/take":
            asked = {k: v[0] for k, v in parse_qs(address.query).items()}
            return (200, self.snapshot(asked["uri"], asked.get("part", ""))) if asked["uri"] in self.things else (404, {"ok": False, "reason": "not_found", "error": "It is not there."})
        if address.path == "/api/embeds/placed":
            self.placed.append(body)
            return 200, {"ok": True}
        assert address.path == "/api/embeds/check"
        rows = []
        for item in body["items"]:
            if item["uri"] not in self.things:
                rows.append({"state": "gone"})
                continue
            now = self.snapshot(item["uri"], item.get("part", ""))
            rows.append({"state": "same"} if now["seen"] == item["seen"] else {"state": "changed", "snapshot": now})
        return 200, {"ok": True, "items": rows}


def file(data):
    return {"file": hashlib.sha256(data).hexdigest()}


def table(*rows):
    return {"as": "table", "columns": ["Mes", "Ventas"], "rows": [list(r) for r in rows], "total": len(rows)}


def chart(values, picture, drawing=SVG):
    points = ["Enero", "Febrero", "Marzo"]
    return {**table(*zip(points, map(str, values))), "as": "chart", "chart": "bars", "axis": "Mes", "points": points, "series": [{"name": "Ventas", "values": values}],
            "image": file(picture), "vector": file(drawing), "width": 640, "height": 360}


@pytest.fixture
def svc(client):
    return client.app.state.services


@pytest.fixture
def hub(svc):
    svc.inlays._ask = found = Hub()
    return found


@pytest.fixture
def deck(client, svc):
    deck_id = client.post("/api/decks", json={"title": "Trimestre", "brief": "Resultados"}).json()["id"]
    return deck_id, store.add_slide(svc, deck_id, title="Ventas")["id"]


def put(client, deck, uri="", part="", mode="live", **more):
    """What the page does: the family's route brings the thing and the slide takes it."""
    if uri:
        got = client.post("/api/family/embeds", json={"uri": uri, "part": part, "mode": mode, "host": f"hoard://cicero/deck/{deck[0]}"})
        assert got.status_code == 200, got.text
        more["embed"] = got.json()["embed"]
    got = client.post(f"/api/decks/{deck[0]}/slides/{deck[1]}/embeds", json=more)
    assert got.status_code == 200, got.text
    return got.json()


def test_each_thing_becomes_the_block_that_suits_it(client, svc, hub, deck):
    picture = png()
    hub.put("hoard://tabula/table/v", table(("Enero", 1200), ("Febrero", 1.5)), title="Ventas por mes")
    hub.put("hoard://tabula/table/c", chart([3, 4.5, None], picture), title="Curva", files=[("png", picture), ("svg", SVG)])
    hub.put("hoard://vitruvius/piece/p", {"as": "mesh", "image": file(picture), "size_mm": [40.0, 25.0, 8.5]}, title="Escuadra", files=[("png", picture)])
    hub.put("hoard://atlas/anchor/q", {"as": "text", "text": "El plazo vence el 3 de marzo.", "quote": True}, title="Contrato")
    hub.put("hoard://saga/note/n", {"as": "text", "text": "- Uno\n- Dos", "format": "markdown"}, title="Lista")
    hub.put("hoard://saga/character/a", {"as": "facts", "items": [{"label": {"es": "Ojos", "en": "Eyes"}, "value": "verdes"}, {"label": {"es": "Oficio", "en": "Trade"}, "value": "cartógrafa"}]}, title="Alba")
    made = {uri: put(client, deck, f"hoard://{uri}", part)["slide"]["blocks"][-1]
            for uri, part in (("tabula/table/v", "rows=1-2"), ("tabula/table/c", "show=bars"), ("vitruvius/piece/p", ""), ("atlas/anchor/q", ""), ("saga/note/n", ""), ("saga/character/a", ""))}
    assert [b["type"] for b in made.values()] == ["table", "chart", "image", "quote", "bullets", "table"]
    assert made["tabula/table/v"]["headers"] == ["Mes", "Ventas"] and made["tabula/table/v"]["rows"] == [["Enero", "1200"], ["Febrero", "1,5"]]
    assert made["tabula/table/c"]["series"][0]["values"] == [3, 4.5, None] and made["tabula/table/c"]["categories"] == ["Enero", "Febrero", "Marzo"]
    assert made["vitruvius/piece/p"]["caption"] == "Escuadra, 40 × 25 × 8,5 mm"
    assert made["saga/character/a"]["headers"] == ["Ojos", "verdes"] and made["saga/character/a"]["rows"] == [["Oficio", "cartógrafa"]]
    assert all(b["embed"]["seen"] and b["embed"]["mode"] == "live" for b in made.values())


def test_a_changed_original_arrives_as_a_proposal_and_keeps_the_look_of_the_block(client, svc, hub, deck):
    deck_id, slide_id = deck
    picture = png()
    uri, host = "hoard://tabula/table/c", f"hoard://cicero/deck/{deck_id}"
    hub.put(uri, chart([3, 4, 5], picture), title="Curva", files=[("png", picture), ("svg", SVG)])
    block = put(client, deck, uri, "show=bars")["slide"]["blocks"][0]
    block.update(chart="line", frame=[0.1, 0.2, 0.5, 0.4])
    block["series"][0]["color"] = "#aa5500"
    store.patch_slide(svc, deck_id, slide_id, {"blocks": [block]})

    def look():
        return client.post("/api/family/embeds/check", json={"host": host}).json()["items"][0]
    assert look()["state"] == "same"
    hub.put(uri, chart([3, 4, 9], png((10, 10, 10))), title="Curva", revision="2", files=[("png", png((10, 10, 10))), ("svg", SVG)])
    row = look()
    assert row["state"] == "changed" and row["decided"] == "pending"
    assert store.get_slide(svc, deck_id, slide_id)["blocks"][0]["series"][0]["values"] == [3, 4, 5]
    assert client.post(f"/api/family/proposals/{row['proposal']}/decide", json={"keep": [row["change"]]}).status_code == 200
    now = store.get_slide(svc, deck_id, slide_id)["blocks"][0]
    assert now["series"][0]["values"] == [3, 4, 9] and now["series"][0]["color"] == "#aa5500"
    assert now["chart"] == "line" and now["frame"] == block["frame"] and now["id"] == block["id"]
    assert look()["state"] == "same"


def test_a_fixed_one_says_it_changed_and_proposes_nothing(client, svc, hub, deck):
    uri = "hoard://tabula/table/v"
    hub.put(uri, table(("Enero", 1)), title="Ventas")
    put(client, deck, uri, mode="fixed")
    hub.put(uri, table(("Enero", 2)), title="Ventas", revision="2")
    row = client.post("/api/family/embeds/check", json={"host": f"hoard://cicero/deck/{deck[0]}"}).json()["items"][0]
    assert row["state"] == "changed" and "proposal" not in row and row["reason"]
    hub.things.clear()
    assert client.post("/api/family/embeds/check", json={"host": f"hoard://cicero/deck/{deck[0]}"}).json()["items"][0]["state"] == "gone"
    hub.down = True
    assert client.post("/api/family/embeds/check", json={"host": f"hoard://cicero/deck/{deck[0]}"}).json()["items"][0]["state"] == "unknown"
    seen = store.get_slide(svc, *deck)["blocks"][0]["embed"]["seen"]
    assert client.get(f"/api/family/embeds/{seen}").json()["blocks"][0]["rows"] == [["Enero", 1]]
    refused = client.post("/api/family/embeds", json={"uri": "hoard://tabula/table/otra"})
    assert refused.status_code == 503 and refused.json()["reason"] == "hub_down"


def test_another_part_goes_in_the_same_place(client, svc, hub, deck):
    uri = "hoard://tabula/table/v"
    hub.put(uri, table(("Enero", 1), ("Febrero", 2)), title="Ventas")
    first = put(client, deck, uri)
    embed = client.post("/api/family/embeds", json={"uri": uri, "part": "rows=1", "host": f"hoard://cicero/deck/{deck[0]}"}).json()["embed"]
    again = put(client, deck, embed=embed, block_id=first["block_id"])
    assert [b["id"] for b in again["slide"]["blocks"]] == [first["block_id"]]
    assert again["slide"]["blocks"][0]["embed"]["part"] == "rows=1-1"


def test_the_presentation_leaves_with_a_real_table_a_real_chart_and_the_picture(client, svc, hub, deck):
    from pptx import Presentation
    picture = png()
    hub.put("hoard://tabula/table/v", table(("Enero", 1200)), title="Ventas por mes")
    hub.put("hoard://tabula/table/c", chart([3, 4, 5], picture), title="Curva", files=[("png", picture), ("svg", SVG)])
    hub.put("hoard://vitruvius/piece/p", {"as": "mesh", "image": file(picture), "size_mm": [40, 25, 8]}, title="Escuadra", files=[("png", picture)])
    for uri, part in (("tabula/table/v", ""), ("tabula/table/c", "show=bars"), ("vitruvius/piece/p", "")):
        put(client, deck, f"hoard://{uri}", part)
    made = client.post(f"/api/decks/{deck[0]}/export", json={"format": "pptx"})
    assert made.status_code == 201, made.text
    data = client.get(f"/api/exports/{made.json()['id']}/file").content
    shapes = [s for slide in Presentation(io.BytesIO(data)).slides for s in slide.shapes]
    assert any(s.has_table and s.table.cell(1, 0).text == "Enero" for s in shapes if getattr(s, "has_table", False))
    assert any(s.has_chart and list(s.chart.plots[0].series[0].values) == [3, 4, 5] for s in shapes if getattr(s, "has_chart", False))
    assert any(n.startswith("ppt/media/") for n in zipfile.ZipFile(io.BytesIO(data)).namelist())


def test_an_agent_embeds_with_one_tool(client, svc, hub, deck):
    hub.put("hoard://tabula/table/v", table(("Enero", 1)), title="Ventas")
    got = client.post("/api/agent/call", json={"name": "slide_embed", "arguments": {"deck_id": deck[0], "slide_id": deck[1], "uri": "hoard://tabula/table/v", "part": "rows=1"}, "reason": "Lo pide el encargo"},
                      headers={"Authorization": f"Bearer {svc.token}", "X-Agent-Id": "faustus", "X-Agent-Session": "run-1"})
    assert got.status_code == 200, got.text
    assert store.get_slide(svc, *deck)["blocks"][0]["embed"]["part"] == "rows=1-1"
    svc.inlays._telling and __import__("time").sleep(0.2)
    assert hub.placed and hub.placed[-1]["title"] == "Trimestre" and hub.placed[-1]["items"][0]["uri"] == "hoard://tabula/table/v"


def test_a_note_in_markdown_is_words_in_the_slide_and_not_signs(client, svc, hub, deck):
    hub.put("hoard://saga/note/n", {"as": "text", "text": "## Dudas\n\n- El **color** de la cubierta.\n- El peso del [papel](http://x.es).", "format": "markdown"}, title="Acta")
    hub.put("hoard://saga/note/m", {"as": "text", "text": "# Acta\n\nSe aprueba el *presupuesto*.\n\n- Uno", "format": "markdown"}, title="Acta")
    first = put(client, deck, "hoard://saga/note/n", "section=Dudas")["slide"]["blocks"][-1]
    assert first["type"] == "bullets" and first["items"] == ["El color de la cubierta.", "El peso del papel."]
    second = put(client, deck, "hoard://saga/note/m")["slide"]["blocks"][-1]
    assert second["type"] == "text" and second["text"] == "Acta\nSe aprueba el presupuesto.\n• Uno"


def test_what_does_not_fit_in_a_slide_is_said(client, svc, hub, deck):
    hub.put("hoard://tabula/table/l", {"as": "table", "columns": [f"c{i}" for i in range(14)], "rows": [[r] * 14 for r in range(200)], "total": 200}, title="Larga")
    block = put(client, deck, "hoard://tabula/table/l")["slide"]["blocks"][-1]
    assert len(block["rows"]) == 30 and len(block["headers"]) == 10 and block["title"] == "Larga (30 de 200 filas, 10 de 14 columnas)"


def test_a_deadline_is_its_date_and_a_person_the_portrait_with_what_is_known(client, svc, hub, deck):
    picture = png()
    facts = {"as": "facts", "items": [{"label": {"es": "Vence", "en": "Due"}, "value": "3 mar 2027"}, {"label": {"es": "Importe", "en": "Amount"}, "value": "66,90 €"}]}
    for uri, kind in (("hoard://kafka/deadline/d", "deadline"), ("hoard://saga/person/p", "character")):
        hub.put(uri, {"as": "image", "src": file(picture)}, facts, title="Garantía", files=[("png", picture)])
        hub.things[uri]["type"] = kind
    due, person = (put(client, deck, uri)["slide"]["blocks"][-1] for uri in ("hoard://kafka/deadline/d", "hoard://saga/person/p"))
    assert due["type"] == "table" and due["headers"] == ["Vence", "3 mar 2027"] and due["rows"] == [["Importe", "66,90 €"]]
    assert person["type"] == "image" and person["caption"] == "Garantía. Vence: 3 mar 2027, Importe: 66,90 €"
