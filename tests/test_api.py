"""The HTTP surface end to end (no network, fake model): guard, decks, sources, outline, slides, assets, exports, settings, agent, PWA."""
from __future__ import annotations

import io
import json

import pytest
from fastapi.testclient import TestClient
from starlette import formparsers
from starlette.requests import Request

from cicero_hoard import agent_tools
from cicero_hoard.api.sources import read_upload
from cicero_hoard.errors import CiceroError
from cicero_hoard import main as main_mod
from cicero_hoard.main import create_app
from conftest import SOURCE_TEXT, FakeLink, make_services, png_bytes
from test_extract import _docx


def mk(client, **kw):
    body = {"title": "Trimestre", "brief": "Resultados", "slide_count": 6}
    body.update(kw)
    r = client.post("/api/decks", json=body)
    assert r.status_code == 201, r.text
    return r.json()


def full_deck(client):
    d = mk(client)
    did = d["id"]
    assert client.post(f"/api/decks/{did}/sources", json={"title": "Informe", "text": SOURCE_TEXT}).status_code == 201
    assert client.post(f"/api/decks/{did}/outline/generate").status_code == 200
    r = client.post(f"/api/decks/{did}/slides/generate")
    assert r.status_code == 200
    return client.get(f"/api/decks/{did}").json()


# ---------------- health, status, guard ----------------

def test_health_and_status(client):
    h = client.get("/api/health").json()
    assert h["service"] == "cicero-hoard" and h["counts"]["decks"] == 0 and "hoard_link" in h
    s = client.get("/api/status").json()
    assert s["service"] == "cicero-hoard" and "model" in s and "pdf_available" in s and s["schema"] >= 1


def test_guard_rejects_foreign_hosts_and_origins(client):
    assert client.get("/api/health", headers={"Host": "evil.example"}).status_code == 403
    assert client.get("/api/health", headers={"Origin": "http://evil.example"}).status_code == 403
    assert client.post("/api/decks", json={"title": "x"}, headers={"Sec-Fetch-Site": "cross-site", "Sec-Fetch-Mode": "cors"}).status_code == 403
    assert client.get("/api/health", headers={"Host": "localhost:5194"}).status_code == 200
    assert client.get("/api/health", headers={"Origin": "http://localhost:5173"}).status_code == 200


def test_allowed_hosts_env_extends_the_guard(tmp_path):
    svc = make_services(tmp_path, allowed_hosts=("hub.example",))
    with TestClient(create_app(svc.config, svc), base_url="http://127.0.0.1") as c:
        assert c.get("/api/health", headers={"Host": "hub.example"}).status_code == 200


# ---------------- decks ----------------

def test_deck_crud_and_validation(client):
    d = mk(client, title="Uno")
    assert d["status"] == "draft" and len(d["id"]) == 26
    assert client.get("/api/decks").json()["items"][0]["title"] == "Uno"
    assert client.get(f"/api/decks/{d['id']}").json()["slides"] == []
    p = client.patch(f"/api/decks/{d['id']}", json={"title": "Dos", "theme": "oscuro"})
    assert p.status_code == 200 and p.json()["title"] == "Dos" and p.json()["theme"] == "oscuro"
    assert client.patch(f"/api/decks/{d['id']}", json={"theme": "nope"}).status_code == 400
    assert client.post("/api/decks", json={"title": ""}).status_code == 400
    assert client.post("/api/decks", json={"title": "x", "slide_count": 99}).status_code == 400
    assert client.post("/api/decks", json={"title": "x", "surprise": 1}).status_code == 400
    assert client.post("/api/decks", content=b"not json", headers={"content-type": "application/json"}).status_code == 400
    assert client.get("/api/decks/missing").status_code == 404
    assert client.get("/api/decks/missing").json()["error"]


def test_delete_needs_confirm(client):
    d = mk(client)
    r = client.delete(f"/api/decks/{d['id']}")
    assert r.status_code == 400 and "confirm" in r.json()["error"].lower()
    assert client.delete(f"/api/decks/{d['id']}?confirm=true").status_code == 200
    assert client.get(f"/api/decks/{d['id']}").status_code == 404


# ---------------- sources ----------------

def test_sources_json_and_multipart(client):
    d = mk(client)
    did = d["id"]
    r = client.post(f"/api/decks/{did}/sources", json={"title": "Pegado", "text": "Hola con 12 cosas"})
    assert r.status_code == 201 and r.json()["id"] == 1 and r.json()["kind"] == "text"
    up = client.post(f"/api/decks/{did}/sources", files={"file": ("informe.docx", _docx(["Contenido subido"]), "application/octet-stream")}, data={"title": "Mi informe"})
    assert up.status_code == 201 and up.json()["kind"] == "docx" and up.json()["title"] == "Mi informe"
    assert [s["id"] for s in client.get(f"/api/decks/{did}/sources").json()["items"]] == [1, 2]
    got = client.get(f"/api/decks/{did}/sources/1", params={"offset": 5, "max_chars": 200}).json()
    assert got["text"].startswith("con 12") and got["offset"] == 5
    assert client.get(f"/api/decks/{did}/sources/99").status_code == 404
    assert client.get(f"/api/decks/{did}/sources/abc").status_code == 400
    assert client.delete(f"/api/decks/{did}/sources/1").status_code == 200
    assert client.post(f"/api/decks/missing/sources", json={"text": "x"}).status_code == 404


def test_sources_rejections(client):
    did = mk(client)["id"]
    assert client.post(f"/api/decks/{did}/sources", json={"text": "   "}).status_code == 400
    assert client.post(f"/api/decks/{did}/sources", content=b"nope", headers={"content-type": "application/json"}).status_code == 400
    assert client.post(f"/api/decks/{did}/sources", files={"file": ("a.exe", b"MZ....", "application/octet-stream")}).status_code == 400
    assert client.post(f"/api/decks/{did}/sources", files={"other": ("a.txt", b"hola", "text/plain")}).status_code == 400
    assert client.post(f"/api/decks/{did}/sources", files={"file": ("a.pdf", b"not a pdf", "application/pdf")}).status_code == 400


def test_upload_size_limit(tmp_path):
    svc = make_services(tmp_path, max_upload_bytes=2048)
    with TestClient(create_app(svc.config, svc), base_url="http://127.0.0.1") as c:
        did = mk(c)["id"]
        rejected = c.post(f"/api/decks/{did}/sources", files={"file": ("a.txt", b"a" * 4000, "text/plain")})
        assert rejected.status_code == 413 and rejected.json()["code"] == "too_large"
        assert c.post(f"/api/decks/{did}/sources", files={"file": ("a.txt", b"a" * 2048, "text/plain")}).status_code == 201


@pytest.mark.asyncio
async def test_chunked_upload_stops_at_body_limit_and_closes_spool(monkeypatch):
    header = (b'--limit\r\nContent-Disposition: form-data; name="file"; filename="sample.txt"'
              b'\r\nContent-Type: text/plain\r\n\r\n')
    first = header + b'a' * 1024
    second = b'b' * (1024 * 1024 + 2048)
    chunks = iter((first, second, b'\r\n--limit--\r\n'))
    received = 0
    opened = []
    create_spool = formparsers.SpooledTemporaryFile

    def track_spool(*args, **kwargs):
        spool = create_spool(*args, **kwargs)
        opened.append(spool)
        return spool

    async def receive():
        nonlocal received
        body = next(chunks)
        received += 1
        return {"type": "http.request", "body": body, "more_body": received < 3}

    monkeypatch.setattr(formparsers, "SpooledTemporaryFile", track_spool)
    request = Request({"type": "http", "headers": [(b"content-type", b"multipart/form-data; boundary=limit")]}, receive)
    try:
        with pytest.raises(CiceroError) as rejected:
            await read_upload(request, 2048)
        assert rejected.value.status == 413 and rejected.value.code == "too_large"
        assert received == 2
        assert len(opened) == 1 and opened[0].closed
    finally:
        for spool in opened:
            spool.close()

@pytest.mark.parametrize("language,message", [
    ("es-ES", "El archivo supera el límite de 100 bytes."),
    ("en-GB", "The file exceeds the limit of 100 bytes."),
])
def test_model_upload_uses_configured_limit(tmp_path, language, message):
    svc = make_services(tmp_path, max_upload_bytes=100)
    with TestClient(create_app(svc.config, svc), base_url="http://127.0.0.1") as client:
        deck_id = client.post("/api/decks", json={"title": "Synthetic scene"}).json()["id"]
        url = f"/api/decks/{deck_id}/models/upload"
        scene = b'{"asset":{"version":"2.0"},"nodes":[{}]}'
        rejected = client.post(url, files={"file": ("sample.gltf", scene.ljust(101), "model/gltf+json")},
                               headers={"Accept-Language": language})
        assert rejected.status_code == 413
        assert rejected.json() == {"code": "too_large", "error": message}
        assert not svc.config.assets_dir.exists()
        accepted = client.post(url, files={"file": ("sample.gltf", scene.ljust(100), "model/gltf+json")})
        assert accepted.status_code == 200 and accepted.json()["asset_id"]


# ---------------- outline and slides ----------------

def test_generation_flow_and_status(client):
    d = full_deck(client)
    assert d["status"] == "review" and len(d["slides"]) == 6 and d["model_used"] == "fake-model"
    did = d["id"]
    s2 = d["slides"][1]
    r = client.post(f"/api/decks/{did}/slides/{s2['id']}/approve")
    assert r.status_code == 200 and r.json()["status"] == "approved"
    for s in client.get(f"/api/decks/{did}").json()["slides"]:
        client.post(f"/api/decks/{did}/slides/{s['id']}/approve")
    assert client.get(f"/api/decks/{did}").json()["status"] == "ready"
    assert client.post(f"/api/decks/{did}/slides/{s2['id']}/unapprove").json()["status"] == "draft"
    assert client.get(f"/api/decks/{did}").json()["status"] == "review"


def test_outline_put_and_slides_reorder(client):
    d = full_deck(client)
    did = d["id"]
    items = [{"id": o["id"], "title": o["title"], "purpose": o["purpose"], "points": o["points"]} for o in d["outline"]]
    items[1]["title"] = "Título nuevo"
    r = client.put(f"/api/decks/{did}/outline", json={"items": items})
    assert r.status_code == 200 and r.json()["outline"][1]["title"] == "Título nuevo" and r.json()["outline"][1]["id"] == items[1]["id"]
    assert client.put(f"/api/decks/{did}/outline", json={"items": [{"title": ""}]}).status_code == 400
    order = [s["id"] for s in d["slides"]]
    rev = client.post(f"/api/decks/{did}/slides/reorder", json={"order": list(reversed(order))})
    assert rev.status_code == 200 and [s["id"] for s in rev.json()["slides"]] == list(reversed(order))
    assert client.post(f"/api/decks/{did}/slides/reorder", json={"order": order[:2]}).status_code == 400


def test_slide_edit_revisions_revert_regenerate(client):
    d = full_deck(client)
    did, sid = d["id"], d["slides"][2]["id"]
    p = client.patch(f"/api/decks/{did}/slides/{sid}", json={"title": "Nueva", "notes": "Mis notas"})
    assert p.status_code == 200 and p.json()["revision"] == 2 and p.json()["status"] == "draft"
    assert client.patch(f"/api/decks/{did}/slides/{sid}", json={}).status_code == 400
    assert client.patch(f"/api/decks/{did}/slides/{sid}", json={"layout": "poster"}).status_code == 400
    revs = client.get(f"/api/decks/{did}/slides/{sid}/revisions").json()["items"]
    assert [r["revision"] for r in revs] == [2, 1] and revs[0]["reason"] == "edited"
    rv = client.post(f"/api/decks/{did}/slides/{sid}/revert", json={"revision": 1})
    assert rv.status_code == 200 and rv.json()["revision"] == 3 and rv.json()["title"] != "Nueva"
    assert client.post(f"/api/decks/{did}/slides/{sid}/revert", json={"revision": 99}).status_code == 404
    client.svc.link_sync.responder = lambda m: json.dumps({"layout": "bullets", "title": "Reescrita", "blocks": [{"type": "bullets", "items": ["a", "b"]}],
                                                           "notes": "n", "sources": [1]})
    rg = client.post(f"/api/decks/{did}/slides/{sid}/regenerate", json={"feedback": "otro enfoque"})
    assert rg.status_code == 200 and rg.json()["title"] == "Reescrita" and rg.json()["revision"] == 4


def test_regenerate_without_model_is_400_with_code(fallback_client):
    c = fallback_client
    d = full_deck(c)
    r = c.post(f"/api/decks/{d['id']}/slides/{d['slides'][1]['id']}/regenerate", json={"feedback": "x"})
    assert r.status_code == 400 and r.json()["code"] == "model_unavailable"


def test_fallback_flow_over_http(fallback_client):
    c = fallback_client
    did = mk(c)["id"]
    c.post(f"/api/decks/{did}/sources", json={"title": "Informe", "text": SOURCE_TEXT})
    o = c.post(f"/api/decks/{did}/outline/generate").json()
    assert o["generator"] == "fallback"
    s = c.post(f"/api/decks/{did}/slides/generate").json()
    assert s["generator"] == "fallback" and len(s["slides"]) == len(o["outline"])


def test_outline_failure_is_400_with_code(tmp_path):
    svc = make_services(tmp_path, link=FakeLink(["basura", "más basura"]))
    with TestClient(create_app(svc.config, svc), base_url="http://127.0.0.1") as c:
        did = mk(c)["id"]
        c.post(f"/api/decks/{did}/sources", json={"text": SOURCE_TEXT})
        r = c.post(f"/api/decks/{did}/outline/generate")
        assert r.status_code == 400 and r.json()["code"] == "generation_failed"


def test_slide_add_delete(client):
    did = mk(client)["id"]
    a = client.post(f"/api/decks/{did}/slides")  # no body at all
    assert a.status_code == 201 and a.json()["position"] == 1
    b = client.post(f"/api/decks/{did}/slides", json={"title": "Dos", "layout": "quote", "blocks": [{"type": "quote", "text": "hola"}], "after_id": a.json()["id"]})
    assert b.status_code == 201 and b.json()["position"] == 2 and b.json()["layout"] == "quote"
    assert client.post(f"/api/decks/{did}/slides", json={"blocks": [{"type": "bullets", "items": ["x"] * 20}]}).status_code == 400
    assert client.post(f"/api/decks/{did}/slides", json={"after_id": "ghost"}).status_code == 404
    assert client.delete(f"/api/decks/{did}/slides/{a.json()['id']}").status_code == 200
    assert client.get(f"/api/decks/{did}/slides/{b.json()['id']}").json()["position"] == 1


def test_slide_blocks_reference_existing_images(client):
    did = mk(client)["id"]
    r = client.post(f"/api/decks/{did}/slides", json={"layout": "image_text", "blocks": [{"type": "image", "asset_id": "ghost"}]})
    assert r.status_code == 400


# ---------------- assets and images ----------------

def test_assets_upload_and_fetch(client):
    did = mk(client)["id"]
    up = client.post(f"/api/decks/{did}/assets", files={"file": ("foto.png", png_bytes(120, 80), "image/png")})
    assert up.status_code == 201
    aid = up.json()["asset_id"]
    got = client.get(f"/api/assets/{aid}")
    assert got.status_code == 200 and got.headers["content-type"] == "image/png" and got.headers["x-content-type-options"] == "nosniff"
    assert client.get("/api/assets/ghost").status_code == 404
    assert client.post(f"/api/decks/{did}/assets", files={"file": ("x.png", b"not an image", "image/png")}).status_code == 400
    assert client.post(f"/api/decks/{did}/assets", files={"file": ("x.txt", b"hola", "text/plain")}).status_code == 400


def test_slide_image_from_studio_and_without_studio(client, tmp_path):
    did = mk(client)["id"]
    s = client.post(f"/api/decks/{did}/slides", json={"title": "Foto", "image_prompt": "un puente al amanecer"}).json()
    r = client.post(f"/api/decks/{did}/slides/{s['id']}/image")
    assert r.status_code == 200 and any(b["type"] == "image" for b in r.json()["blocks"]) and r.json()["layout"] == "image_text"
    from cicero_hoard.errors import ImageStudioUnavailable

    client.svc.image_studio.error = ImageStudioUnavailable("No image studio is reachable.")
    s2 = client.post(f"/api/decks/{did}/slides", json={"title": "Otra"}).json()
    r2 = client.post(f"/api/decks/{did}/slides/{s2['id']}/image", json={"prompt": "algo"})
    assert r2.status_code == 400 and r2.json()["code"] == "image_studio_unavailable"
    r3 = client.post(f"/api/decks/{did}/slides/{s2['id']}/image")  # no prompt anywhere
    assert r3.status_code == 400


# ---------------- check, previews ----------------

def test_check_and_previews(client):
    d = full_deck(client)
    did = d["id"]
    issues = client.get(f"/api/decks/{did}/check").json()["issues"]
    assert issues and all({"slide_id", "kind", "severity", "message"} <= set(i) for i in issues)
    p = client.get(f"/api/decks/{did}/preview.html")
    assert p.status_code == 200 and p.headers["content-type"].startswith("text/html") and p.text.count("<section") == 6
    assert "default-src 'none'" in p.headers["content-security-policy"] and p.headers["cache-control"] == "no-store"
    one = client.get(f"/api/decks/{did}/slides/{d['slides'][2]['id']}/preview.html")
    assert one.status_code == 200 and one.text.count("<section") == 1
    assert client.get(f"/api/decks/{did}/slides/ghost/preview.html").status_code == 404
    assert client.get("/api/decks/ghost/preview.html").status_code == 404


def test_preview_escapes_content(client):
    did = mk(client, title="<script>alert(1)</script>")["id"]
    client.post(f"/api/decks/{did}/slides", json={"title": "<img src=x onerror=alert(1)>", "blocks": [{"type": "text", "text": "<b>x</b>"}]})
    html = client.get(f"/api/decks/{did}/preview.html").text
    assert "<script>alert(1)" not in html and "<img src=x" not in html and "<b>x</b>" not in html


def test_preview_serves_uploaded_images_same_origin(client):
    did = mk(client)["id"]
    aid = client.post(f"/api/decks/{did}/assets", files={"file": ("f.png", png_bytes(), "image/png")}).json()["asset_id"]
    client.post(f"/api/decks/{did}/slides", json={"layout": "image_text", "title": "Foto", "blocks": [{"type": "image", "asset_id": aid}]})
    assert f"/api/assets/{aid}" in client.get(f"/api/decks/{did}/preview.html").text


# ---------------- exports ----------------

def test_exports_over_http(client):
    d = full_deck(client)
    did = d["id"]
    for fmt, ctype in (("pptx", "presentationml"), ("html", "text/html"), ("md", "text/markdown")):
        r = client.post(f"/api/decks/{did}/export", json={"format": fmt})
        assert r.status_code == 201, r.text
        exp = r.json()
        f = client.get(exp["url"])
        assert f.status_code == 200 and ctype in f.headers["content-type"] and len(f.content) == exp["bytes"]
        assert "attachment" in f.headers["content-disposition"]
        if fmt == "html":
            assert f.headers["content-security-policy"] == "sandbox"
    assert len(client.get(f"/api/decks/{did}/exports").json()["items"]) == 3
    assert client.post(f"/api/decks/{did}/export", json={"format": "odp"}).status_code == 400
    assert client.post(f"/api/decks/{did}/export", json={}).status_code == 400
    assert client.get("/api/exports/ghost/file").status_code == 404
    empty = mk(client)["id"]
    r = client.post(f"/api/decks/{empty}/export", json={"format": "pptx"})
    assert r.status_code == 400 and r.json()["code"] == "no_slides"


def test_pdf_over_http_reports_unavailable(tmp_path, monkeypatch):
    from cicero_hoard import export_pdf
    from cicero_hoard.errors import PdfUnavailable

    def boom(p, profile_dir=None):
        raise PdfUnavailable("No Chromium is available.")

    monkeypatch.setattr(export_pdf, "_launch", boom)
    svc = make_services(tmp_path)
    with TestClient(create_app(svc.config, svc), base_url="http://127.0.0.1") as c:
        d = full_deck(c)
        r = c.post(f"/api/decks/{d['id']}/export", json={"format": "pdf"})
        assert r.status_code == 400 and r.json()["code"] == "pdf_unavailable" and "Chromium" in r.json()["error"]


def test_pdf_over_http_with_injected_renderer(tmp_path):
    svc = make_services(tmp_path, pdf_fn=lambda deck, assets: b"%PDF-1.4\n%fake")
    with TestClient(create_app(svc.config, svc), base_url="http://127.0.0.1") as c:
        d = full_deck(c)
        r = c.post(f"/api/decks/{d['id']}/export", json={"format": "pdf"})
        assert r.status_code == 201 and c.get(r.json()["url"]).headers["content-type"] == "application/pdf"


def test_deleting_a_deck_removes_its_files(client):
    d = full_deck(client)
    exp = client.post(f"/api/decks/{d['id']}/export", json={"format": "md"}).json()
    folder = client.svc.config.exports_dir / exp["id"]
    assert folder.exists()
    client.delete(f"/api/decks/{d['id']}?confirm=true")
    assert not folder.exists() and client.get(exp["url"]).status_code == 404


# ---------------- themes, settings ----------------

def test_themes_and_settings(client):
    themes = client.get("/api/themes").json()["items"]
    assert len(themes) >= 6 and {"id", "name", "colors", "fonts"} <= set(themes[0])
    s = client.get("/api/settings").json()
    assert s["default_language"] == "es" and "pdf_available" in s and s["image_studio"]["timeout_s"] == 600.0
    assert client.patch("/api/settings", json={"default_language": "en"}).json()["default_language"] == "en"
    assert client.put("/api/settings", json={"model": "qwen3"}).json()["model"] == "qwen3"
    assert client.get("/api/settings").json()["model"] == "qwen3"
    assert client.patch("/api/settings", json={"default_language": "fr"}).status_code == 400
    assert client.patch("/api/settings", json={"surprise": 1}).status_code == 400
    assert mk(client, language=None)["language"] == "en"


# ---------------- agent bridge ----------------

def test_link_health_works_without_a_database_or_models(client, monkeypatch):
    from cicero_hoard import __version__

    class TokenOnly:
        token = client.svc.token
        config = client.svc.config        # the folder of the shared agent journal
        proposals = client.svc.proposals  # its tools are in the catalogue; listing them reads nothing

        def __getattr__(self, name):
            pytest.fail(f"Health accessed service attribute {name}")

    from cicero_hoard.hoard_link import family, skills

    def forbidden(*args, **kwargs):
        pytest.fail("Health must not report events or refresh skills")

    monkeypatch.setattr(family, "record_call", forbidden)
    monkeypatch.setattr(skills.Shelf, "refresh_soon", forbidden)
    monkeypatch.setattr(client.app.state, "services", TokenOnly())
    headers = {"Authorization": f"Bearer {TokenOnly.token}"}
    rows = client.get("/api/agent/tools", headers=headers).json()["tools"]
    probe = next(row for row in rows if row["name"] == "cicero_link_health")
    assert probe["annotations"]["readOnlyHint"] is True
    assert not probe["inputSchema"].get("required")
    request = {"name": probe["name"], "arguments": {}}
    assert client.post("/api/agent/call", json=request).status_code == 401
    assert client.post("/api/agent/call", json={**request, "arguments": {"unexpected": True}},
                       headers=headers).status_code == 400
    response = client.post("/api/agent/call", json=request, headers=headers)
    assert response.status_code == 200
    assert response.json() == {"ok": True, "app": "cicero", "version": __version__}


def test_agent_endpoints_require_the_token(client):
    from cicero_hoard.hoard_link.fam_proposals import COMMON_TOOLS

    tools = client.get("/api/agent/tools").json()
    assert sorted(tool["name"] for tool in tools["tools"]) == sorted([*(tool.name for tool in agent_tools.TOOLS), *COMMON_TOOLS, "embed_check", "embed_make"])
    assert tools["instructions"]
    assert client.post("/api/agent/call", json={"name": "deck_list"}).status_code == 401
    assert client.post("/api/agent/call", json={"name": "deck_list"}, headers={"Authorization": "Bearer wrong"}).status_code == 401
    good = {"Authorization": f"Bearer {client.svc.token}"}
    r = client.post("/api/agent/call", json={"name": "deck_list"}, headers=good)
    assert r.status_code == 200 and r.json() == {"items": []}
    assert client.post("/api/agent/call", json={"name": "nope"}, headers=good).status_code == 404
    assert client.post("/api/agent/call", json={"name": "deck_get", "arguments": {}}, headers=good).status_code == 400
    assert client.post("/api/agent/call", json={"name": "deck_get", "arguments": {"deck_id": "ghost"}}, headers=good).status_code == 404
    missing = client.post("/api/agent/call", json={"name": "deck_create", "arguments": {"title": "Vía agente"}, "caller": "test"}, headers=good)
    assert missing.status_code == 400 and missing.json()["code"] == "reason_required"
    d = client.post("/api/agent/call", json={"name": "deck_create", "arguments": {"title": "Vía agente"}, "caller": "test",
                                             "reason": "Test of the agent bridge"}, headers=good).json()
    assert d["title"] == "Vía agente"
    assert client.post("/api/agent/call", json={"name": "source_add", "arguments": {"deck_id": d["id"], "path": "/etc/hostname"},
                                                         "reason": "Read a local file"}, headers=good).status_code in (400, 403)


def test_token_is_persistent(tmp_path):
    a = make_services(tmp_path)
    b = make_services(tmp_path)
    assert a.token == b.token and len(a.token) >= 32
    assert (tmp_path / "data" / "mcp-token").read_text() == a.token
    # a token written by an older version (64 hex characters) is kept, never replaced
    (tmp_path / "data" / "mcp-token").write_text("ab" * 32, encoding="utf-8")
    assert make_services(tmp_path).token == "ab" * 32


# ---------------- PWA and SPA ----------------

def test_pwa_routes(client):
    m = client.get("/manifest.webmanifest")
    assert m.status_code == 200 and m.json()["short_name"] == "Cicero" and m.json()["name"] == "Cicero's Hoard"
    sw = client.get("/sw.js")
    assert sw.status_code == 200 and "cicero-hoard-assets" in sw.text and sw.headers["service-worker-allowed"] == "/"


def _client_with_static(tmp_path, monkeypatch, static):
    monkeypatch.setattr(main_mod, "STATIC_DIR", static)
    svc = make_services(tmp_path)
    return TestClient(create_app(svc.config, svc), base_url="http://127.0.0.1")


def test_spa_fallback_and_unknown_api(tmp_path, monkeypatch):
    static = tmp_path / "static"
    (static / "assets").mkdir(parents=True)
    (static / "index.html").write_text("<!doctype html><title>app</title>", encoding="utf-8")
    (static / "assets" / "a.js").write_text("console.log(1)", encoding="utf-8")
    client = _client_with_static(tmp_path, monkeypatch, static)
    assert "<title>app</title>" in client.get("/").text
    assert "<title>app</title>" in client.get("/decks/abc").text
    assert client.get("/assets/a.js").text == "console.log(1)"
    assert client.get("/api/nothing").status_code == 404 and "error" in client.get("/api/nothing").json()
    # path traversal never leaves the static folder
    (tmp_path / "secret.txt").write_text("secret", encoding="utf-8")
    assert "secret" not in client.get("/..%2fsecret.txt").text and "secret" not in client.get("/%2e%2e/secret.txt").text


def test_spa_without_a_built_client(tmp_path, monkeypatch):
    client = _client_with_static(tmp_path, monkeypatch, tmp_path / "nothing")
    r = client.get("/")
    assert r.status_code == 503 and "error" in r.json()


def test_filter_library_by_words_and_status(client):
    target = client.post("/api/decks", json={"title": "Resumen técnico trimestral"}).json()
    other = client.post("/api/decks", json={"title": "Resumen técnico anual"}).json()
    client.post(f"/api/decks/{other['id']}/slides", json={"title": "Example"})
    result = client.get("/api/decks", params={"query": "TECNICO resumen", "status": "draft"})
    assert result.status_code == 200 and [deck["id"] for deck in result.json()["items"]] == [target["id"]]


def test_update_slide_review_states_as_a_batch(client):
    deck_id = client.post("/api/decks", json={"title": "Sample presentation"}).json()["id"]
    slides = [client.post(f"/api/decks/{deck_id}/slides", json={"title": title}).json()
              for title in ("Opening", "Results", "Summary")]
    route = f"/api/decks/{deck_id}/slides/approval"
    selection = [slides[0]["id"], slides[2]["id"]]

    approved = client.patch(route, json={"approved": True, "slide_ids": selection}).json()
    assert approved["changed"] == 2 and approved["deck"]["status"] == "review"
    assert [slide["status"] for slide in approved["deck"]["slides"]] == ["approved", "draft", "approved"]

    returned = client.patch(route, json={"approved": False, "slide_ids": selection}).json()
    assert returned["changed"] == 2
    assert all(slide["status"] == "draft" for slide in returned["deck"]["slides"])
    ready = client.patch(route, json={}).json()
    assert ready["changed"] == 3 and ready["deck"]["status"] == "ready"


def test_presentation_pins_persist_and_sort_the_library(client, monkeypatch):
    earlier = client.post("/api/decks", json={"title": "Earlier sample"}).json()
    later = client.post("/api/decks", json={"title": "Later sample"}).json()
    original_clock = client.svc.clock
    monkeypatch.setattr(client.svc, "clock", lambda: original_clock() + 60)
    route = f"/api/decks/{earlier['id']}"

    pinned = client.patch(route, json={"pinned": True}).json()
    assert pinned["pinned"] is True and pinned["updated_at"] == earlier["updated_at"]
    library = client.get("/api/decks").json()["items"]
    assert [item["id"] for item in library] == [earlier["id"], later["id"]]
    pinned_only = client.get("/api/decks", params={"pinned": True}).json()["items"]
    assert [item["id"] for item in pinned_only] == [earlier["id"]]
    assert client.patch(route, json={"pinned": False}).json()["pinned"] is False
    assert client.get("/api/decks", params={"pinned": True}).json()["items"] == []


def test_revision_comparison_renders_the_saved_slide_without_changing_current_state(client):
    deck_id = client.post("/api/decks", json={"title": "Sample revision deck"}).json()["id"]
    route = f"/api/decks/{deck_id}/slides"
    slide = client.post(route, json={"title": "Earlier sample heading", "notes": "Earlier notes"}).json()
    slide_route = f"{route}/{slide['id']}"
    updated = client.patch(slide_route, json={"title": "Current sample heading", "notes": "Current notes"}).json()

    response = client.get(f"{slide_route}/revisions/1/compare")
    assert response.status_code == 200
    comparison = response.json()
    assert comparison["changed_fields"] == ["title", "notes"]
    assert comparison["before"]["notes"] == "Earlier notes"
    assert comparison["current"]["notes"] == "Current notes"
    earlier_html = client.get(comparison["before"]["preview_url"]).text
    current_html = client.get(comparison["current"]["preview_url"]).text
    assert "Earlier sample heading" in earlier_html and "Current sample heading" not in earlier_html
    assert "Current sample heading" in current_html
    assert client.get(slide_route).json()["revision"] == updated["revision"]



def test_library_quick_preview_uses_the_requested_slide_or_falls_back_to_the_cover(client):
    deck_id = client.post("/api/decks", json={"title": "Sample preview deck"}).json()["id"]
    slides = f"/api/decks/{deck_id}/slides"
    route = f"/api/decks/{deck_id}/quick-preview"
    assert client.get(route).json() == {"deck_id": deck_id, "slide": None}
    cover = client.post(slides, json={"title": "Sample cover"}).json()
    detail = client.post(slides, json={"title": "Sample details"}).json()

    selected = client.get(route, params={"slide_id": detail["id"]}).json()
    assert selected["slide"] == {key: detail[key] for key in ("id", "position", "title", "revision")}
    assert selected["editor_url"] == f"#/deck/{deck_id}/slides?slide={detail['id']}"
    assert "Sample details" in client.get(selected["preview_url"]).text
    assert client.get(route, params={"slide_id": "missing"}).json()["slide"]["id"] == cover["id"]


def test_library_search_opens_a_saved_slide_by_its_notes_or_content(client):
    deck_id = client.post("/api/decks", json={"title": "Sample library"}).json()["id"]
    route = f"/api/decks/{deck_id}/slides"
    client.post(route, json={"title": "Unrelated slide", "notes": "Sample opening."})
    slide = client.post(route, json={
        "title": "Experiment", "notes": "Comprobar el cubo de cobalto.",
        "blocks": [{"type": "text", "text": "Se observó la caída sobre grava."}],
    }).json()

    search = "/api/slides/search"
    notes = client.get(search, params={"query": "COBALTO"}).json()
    assert notes["next_offset"] is None
    assert notes["items"] == [{
        "deck_id": deck_id, "deck_title": "Sample library", "slide_id": slide["id"], "position": 2,
        "title": "Experiment", "field": "notes", "excerpt": "Comprobar el cubo de cobalto.",
        "editor_url": f"#/deck/{deck_id}/slides?slide={slide['id']}",
        "preview_url": f"/api/decks/{deck_id}/slides/{slide['id']}/preview.html",
    }]
    body = client.get(search, params={"query": "caida grava"}).json()["items"]
    assert [item["slide_id"] for item in body] == [slide["id"]] and body[0]["field"] == "body"
    assert client.get(search, params={"query": "missing"}).json()["items"] == []


def test_export_selected_slides_keeps_order_and_editable_notes(client):
    from io import BytesIO

    from pptx import Presentation

    deck_id = client.post("/api/decks", json={"title": "Sample selection"}).json()["id"]
    route = f"/api/decks/{deck_id}"
    slides = [client.post(f"{route}/slides", json={"title": title, "notes": notes}).json() for title, notes in (
        ("Sample opening", "Opening note."), ("Sample evidence", "Keep this note."), ("Sample appendix", "Omit this note."),
    )]
    identifiers = [slides[1]["id"], slides[0]["id"]]
    result = client.post(f"{route}/export", json={"format": "pptx", "slide_ids": identifiers})
    assert result.status_code == 201, result.json()
    assert result.json()["filename"].endswith("-selection.pptx")
    presentation = Presentation(BytesIO(client.get(result.json()["url"]).content))
    assert [slide.shapes.title.text for slide in presentation.slides] == ["Sample evidence", "Sample opening"]
    assert [slide.notes_slide.notes_text_frame.text for slide in presentation.slides] == ["Keep this note.", "Opening note."]
    assert [slide["id"] for slide in client.get(route).json()["slides"]] == [slide["id"] for slide in slides]


def test_search_result_preview_renders_only_its_matching_slide(client):
    deck_id = client.post("/api/decks", json={"title": "Sample preview search"}).json()["id"]
    route = f"/api/decks/{deck_id}/slides"
    client.post(route, json={"title": "Alternate heading", "notes": "Mock item"})
    client.post(route, json={"title": "Selected heading", "notes": "Mock item"})
    result = client.get("/api/slides/search", params={"query": "mock item"}).json()["items"][1]
    response = client.get(result["preview_url"])
    assert response.status_code == 200
    assert "Selected heading" in response.text and "Alternate heading" not in response.text



def test_markdown_import_creates_editable_slides_with_notes(client):
    markdown = (
        "# Sample opening\n## The first part\n\n- One point\n- Another point\n"
        "<!-- Notes: Keep this note. -->\n\n---\n\n# Sample results\n\nA mock finding."
    )
    response = client.post("/api/decks/markdown", json={"markdown": markdown, "language": "en"})
    assert response.status_code == 201, response.json()
    imported = response.json()
    deck = client.get(f"/api/decks/{imported['deck_id']}").json()
    assert deck["title"] == "Sample opening"
    first, second = deck["slides"]
    assert imported["slide_ids"] == [first["id"], second["id"]]
    assert first["subtitle"] == "The first part" and first["notes"] == "Keep this note."
    assert first["blocks"] == [{"type": "bullets", "items": ["One point", "Another point"]}]
    assert second["blocks"] == [{"type": "text", "text": "A mock finding."}]
    changed = client.patch(f"/api/decks/{deck['id']}/slides/{first['id']}", json={"title": "Editable sample"})
    assert changed.status_code == 200 and changed.json()["title"] == "Editable sample"



def test_library_quick_preview_returns_neighbours_in_presentation_order(client):
    deck_id = client.post("/api/decks", json={"title": "Sample preview"}).json()["id"]
    route = f"/api/decks/{deck_id}"
    one, two, three = [client.post(f"{route}/slides", json={"title": title}).json()["id"]
                       for title in ("Opening", "Body", "Close")]
    first = client.get(f"{route}/quick-preview").json()
    assert first["navigation"] == {"previous_id": None, "next_id": two, "total": 3}
    middle = client.get(f"{route}/quick-preview", params={"slide_id": two}).json()
    assert middle["navigation"] == {"previous_id": one, "next_id": three, "total": 3}
    last = client.get(f"{route}/quick-preview", params={"slide_id": three}).json()
    assert last["navigation"] == {"previous_id": two, "next_id": None, "total": 3}
    assert last["editor_url"] == f"#/deck/{deck_id}/slides?slide={three}"



def test_move_selected_slides_preserves_identity_and_the_order_of_other_slides(client):
    deck_id = client.post("/api/decks", json={"title": "Sample reordered deck"}).json()["id"]
    route = f"/api/decks/{deck_id}"
    first, second, third, fourth = [
        client.post(f"{route}/slides", json={"title": title}).json()
        for title in ("Opening", "Supporting detail", "Summary", "Final slide")
    ]
    edited = client.patch(f"{route}/slides/{fourth['id']}", json={
        "notes": "Saved note.",
        "blocks": [{"type": "text", "text": "Back to the opening.", "action": {"kind": "slide", "slide_id": first["id"]}}],
    }).json()

    response = client.patch(f"{route}/slides/move", json={
        "slide_ids": [fourth["id"], second["id"]], "before_id": third["id"],
    })
    assert response.status_code == 200, response.json()
    ordered = response.json()["slides"]
    assert [slide["id"] for slide in ordered] == [first["id"], fourth["id"], second["id"], third["id"]]
    moved = ordered[1]
    assert moved["revision"] == edited["revision"] and moved["notes"] == "Saved note."
    assert moved["blocks"][0]["action"]["slide_id"] == first["id"]



def test_slide_search_can_be_restricted_to_a_presentation(client):
    first = client.post("/api/decks", json={"title": "Sample first presentation"}).json()["id"]
    second = client.post("/api/decks", json={"title": "Sample other presentation"}).json()["id"]
    slides = [client.post(f"/api/decks/{deck_id}/slides", json={"title": "Sample opening", "notes": "Synthetic cobalt"}).json()["id"]
              for deck_id in (first, second)]

    search = "/api/slides/search"
    shared = client.get(search, params={"query": "cobalt"}).json()
    assert {item["slide_id"] for item in shared["items"]} == set(slides)
    scoped = client.get(search, params={"query": "cobalt", "deck_id": second}).json()
    assert [item["slide_id"] for item in scoped["items"]] == [slides[1]]
    assert scoped["next_offset"] is None
