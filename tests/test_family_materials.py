"""The presentations and themes as things of the family: listed, looked at, taken out, and what the manifest declares."""

from __future__ import annotations

import json
from pathlib import Path

from cicero_hoard.hoard_link import fam_materials as fm

ROOT = Path(__file__).resolve().parent.parent
MARKDOWN = "# Café\n\nOrigen y tueste\n\n# Precios\n\n- Uno\n- Dos\n"


def _manifest():
    return json.loads((ROOT / "faustus-plugin.json").read_text(encoding="utf-8"))


def test_the_declaration_matches_the_tools():
    from cicero_hoard.agent_tools import TOOLS
    read = fm.read_declaration(_manifest())
    assert read["errors"] == [] and read["warnings"] == []
    assert fm.check_tools(read, [{"name": t.name, "inputSchema": t.input_model.model_json_schema()} for t in TOOLS]) == []


def _draw(deck, *, assets, png_dir, **_):
    from PIL import Image
    rows = []
    for i, slide in enumerate(deck["slides"], 1):
        path = Path(png_dir) / f"slide-{i:02d}.png"
        Image.new("RGB", (1280, 720), "navy").save(path)
        rows.append({"id": slide["id"], "png": str(path)})
    return rows


def test_decks_are_listed_shown_and_exported(client):
    svc = client.svc
    svc._visual_measure_fn = _draw
    from cicero_hoard.markdown_import import create
    deck_id = create(svc, MARKDOWN, "Consejo de café")["deck_id"]
    rows = client.get("/api/family/things?q=cafe").json()["things"]
    assert [r["title"] for r in rows] == ["Consejo de café"] and rows[0]["type"] == "deck" and rows[0]["summary"].startswith("2 ")
    uri = rows[0]["uri"]
    assert uri == f"hoard://cicero/deck/{deck_id}"
    view = client.get("/api/family/things/preview", params={"uri": uri}).json()
    assert [b["as"] for b in view["blocks"]] == ["gallery", "text"] and view["blocks"][0]["total"] == 2
    picture = client.get(view["blocks"][0]["images"][0]["src"])
    assert picture.headers["content-type"] == "image/jpeg" and picture.content[:2] == b"\xff\xd8"
    got = client.get("/api/family/material", params={"uri": uri, "type": "text/markdown"}).json()
    assert "Origen y tueste" in Path(got["path"]).read_text(encoding="utf-8") and got["revision"] == rows[0]["revision"]
    again = client.get("/api/family/material", params={"uri": uri, "type": "text/markdown"}).json()
    assert again["path"] == got["path"]                # the same deck, the same file
    assert client.get("/api/family/material", params={"uri": uri, "type": "audio"}).status_code == 406
    svc.db.execute("UPDATE slides SET revision = revision + 1 WHERE deck_id = ?", (deck_id,))
    assert client.get("/api/family/things", params={"uri": uri}).json()["things"][0]["revision"] != rows[0]["revision"]
    assert client.get("/api/family/things/preview", params={"uri": "hoard://cicero/deck/nada"}).status_code == 404


def test_what_the_manifest_says_comes_out_is_in_the_answer(client, monkeypatch):
    from cicero_hoard.agent_tools import TOOLS
    from cicero_hoard.markdown_import import create
    svc = client.svc
    svc._visual_measure_fn = _draw
    deck_id = create(svc, MARKDOWN, "Consejo")["deck_id"]
    kept = type(svc).export
    monkeypatch.setattr(type(svc), "export", lambda self, deck, fmt, **_: kept(self, deck, "md"))     # laying out the sheets needs a browser
    for entry in fm.read_declaration(_manifest())["delivers"]:
        tool = next(t for t in TOOLS if t.name == entry["tool"])
        answer = tool.run(svc, tool.input_model(**fm.fill(entry["args"], {"id": deck_id})))
        assert Path(fm.pick(answer, entry["gives"][0]["path"])).is_file(), entry["tool"]


def test_a_presentation_without_slides_offers_no_format(client):
    deck = client.post("/api/decks", json={"title": "Por empezar"}).json()
    row = next(r for r in client.get("/api/family/things").json()["things"] if r["title"] == "Por empezar")
    assert row["formats"] == [] and deck
    refused = client.get("/api/family/material", params={"uri": row["uri"], "type": "document/pdf"})
    assert refused.status_code == 406 and refused.json()["reason"] == "no_format"


def test_a_theme_is_a_style(client):
    svc = client.svc
    from cicero_hoard import custom_themes, themes
    base = themes.get_theme("claro")
    custom_themes.save_custom(svc, {**base, "id": "marca-1", "name": "Marca"}, source_ref="x", revision="1", warnings=[])
    row = client.get("/api/family/things?type=style").json()["things"][0]
    assert row["title"] == "Marca" and row["kind"] == "theme"
    view = client.get("/api/family/things/preview", params={"uri": row["uri"]}).json()
    assert view["blocks"][0]["as"] == "colors" and len(view["blocks"][0]["items"]) >= 4
    assert client.get("/api/family/material", params={"uri": row["uri"]}).json()["json"]["colors"] == base["colors"]
