"""The talk itself: the same rules in the server and in the browser, the short version, the phone and the package."""
from __future__ import annotations

import json
import re
import shutil
import subprocess
import threading
import time
import urllib.error
import urllib.request
import zipfile
from io import BytesIO
from pathlib import Path

import pytest

from cicero_hoard import decks, export_show, preflight, presentation as live, short_version
from cicero_hoard.agent_tools import call_tool
from cicero_hoard.errors import CiceroError
from conftest import T0, new_deck, png_bytes

HERE = Path(__file__).parent
VECTORS = json.loads((HERE / "fixtures/show_vectors.json").read_text(encoding="utf-8"))


def node(name: str) -> None:
    exe = shutil.which("node")
    if not exe:
        pytest.skip("Node.js is required to run the browser's half.")
    done = subprocess.run([exe, str(HERE / name)], capture_output=True, text=True, timeout=30)
    assert done.returncode == 0, done.stdout + done.stderr


def test_browser_follows_the_vectors():
    node("show_vectors.mjs")


def test_server_follows_the_vectors(services):
    now = [0.0]
    sessions = live.Sessions(lambda: now[0])
    room = {"slide_index": 0, "fragment_index": -1, "blackout": False, "running": False, "elapsed": 0, "resumed": 0.0, "target_seconds": 300,
            "main_slide_count": 4, "slides": VECTORS["slides"], "navigation_stack": [], "dwell": {}, "mark": 0.0, "route": "full",
            "short": VECTORS["short"], "ink": {}, "scene": {}, "marks": [], "media_command": None}
    for i, step in enumerate(VECTORS["steps"]):
        now[0] = step["at"]
        sessions.tick(room)
        live.apply(room, live.ControlArgs(deck_id="x", **step["command"]), sessions)
        if room["running"]:
            sessions.note(room)
        seen = {"slide": room["slides"][room["slide_index"]]["id"], "step": room["fragment_index"], "elapsed": sessions.elapsed(room), "dwell": sessions.dwell(room),
                "route": room["route"], "short": room["short"], "blackout": room["blackout"], "ink": {k: [s["id"] for s in v] for k, v in room["ink"].items()},
                "depth": len(room["navigation_stack"]), "marks": [[m["at"], m["slide_id"], m["step"]] for m in room["marks"]]}
        for key, value in step["want"].items():
            assert seen[key] == value, (i, step["command"], key)
    times = {k: {"seconds": v} for k, v in VECTORS["plan"]["seconds"].items()}
    ids = [s["id"] for s in VECTORS["slides"]]
    for fit in VECTORS["fits"]:
        after = ids[fit["from"] + 1:]
        chosen = short_version.fit([i for i in VECTORS["plan"]["order"] if i in after], times, fit["seconds"], held=fit.get("held", []), dropped=fit.get("dropped", []))
        assert [i for i in after if i in chosen] == fit["want"]


def council(svc) -> dict:
    deck = new_deck(svc, title="Cambiar las farolas", brief="Que el pleno apruebe el cambio de las farolas a LED", language="es")
    add = lambda **kw: decks.add_slide(svc, deck["id"], **kw)["id"]  # noqa: E731
    note = "Esto son veinte palabras para que la diapositiva dure un rato y el reparto del tiempo tenga algo con lo que trabajar hoy. "
    ids = {
        "cover": add(layout="title", title="Cambiar las farolas", notes=note),
        "divider": add(layout="section", title="Antecedentes", notes=note),
        "history": add(title="Historia del alumbrado", blocks=[{"type": "text", "text": "Las primeras luces de gas llegaron en tren"}], notes=note * 3),
        "saving": add(title="La inversión se recupera en cuatro años", blocks=[{"type": "metrics", "items": [{"value": "4", "label": "años para recuperar la inversión"}]}], notes=note * 3),
        "closing": add(layout="closing", title="Pedimos aprobar la inversión", blocks=[{"type": "bullets", "items": ["Aprobar la inversión", "Licitar en febrero"]}], notes=note),
        "extra": add(title="Apoyo: consumo por barrio", notes=""),
    }
    svc.db.set_setting("chrome:" + deck["id"], {"main_slides": 5})
    return {"id": deck["id"], **ids}


def test_short_version_drops_whole_slides_and_obeys_the_person(services):
    d = council(services)
    view = call_tool(services, "deck_short_version", {"deck_id": d["id"], "seconds": 75, "action": "set"})
    kept = [s["slide_id"] for s in view["slides"] if s["kept"]]
    assert kept == [d["cover"], d["closing"]] or set(kept) >= {d["cover"], d["closing"]}
    assert d["extra"] not in {s["slide_id"] for s in view["slides"]} and view["support"][0]["slide_id"] == d["extra"]
    assert view["short_seconds"] <= 75
    roomy = call_tool(services, "deck_short_version", {"deck_id": d["id"], "action": "set", "seconds": 110})
    kept = [s["slide_id"] for s in roomy["slides"] if s["kept"]]
    assert d["saving"] in kept and d["history"] not in kept and d["divider"] not in kept
    row = next(s for s in roomy["slides"] if s["slide_id"] == d["saving"])
    assert row["after_skipping"] == [d["divider"], d["history"]] and "in_closing" in row["reasons"]
    changed = call_tool(services, "deck_short_version", {"deck_id": d["id"], "action": "set", "hold": [d["history"]], "drop": [d["saving"]]})
    kept = [s["slide_id"] for s in changed["slides"] if s["kept"]]
    assert d["history"] in kept and d["saving"] not in kept
    left = call_tool(services, "deck_short_version", {"deck_id": d["id"], "action": "fit", "seconds": 40, "slide_id": d["saving"]})
    assert left["slides"] == [d["closing"]] and left["skips"] == []
    with pytest.raises(CiceroError):
        call_tool(services, "deck_short_version", {"deck_id": d["id"], "action": "set", "hold": ["nope"]})


def test_the_short_route_in_the_middle_of_the_talk(services):
    d = council(services)
    services.db.set_setting("short:" + d["id"], {"seconds": 110})
    room = live.start(services, live.StartArgs(deck_id=d["id"]))
    assert room["main_slide_count"] == 5 and room["short"] == [d["cover"], d["saving"], d["closing"]]
    go = lambda action, **kw: live.control(services, live.ControlArgs(deck_id=d["id"], action=action, **kw))  # noqa: E731
    go("next")
    assert go("route", route="short")["slide_index"] == 1
    assert go("next")["slides"][3]["id"] == d["saving"] and go("next")["slide_index"] == 4
    assert go("next")["slide_index"] == 4 and go("previous")["slide_index"] == 3
    assert go("route", route="full")["route"] == "full" and go("next")["slide_index"] == 4 and go("next")["slide_index"] == 5


def test_an_edit_keeps_the_place_the_clock_and_the_marks(services):
    now = [T0]
    services.presentations.clock = lambda: now[0]
    d = council(services)
    first = live.start(services, live.StartArgs(deck_id=d["id"], target_seconds=600))
    go = lambda action, **kw: live.control(services, live.ControlArgs(deck_id=d["id"], action=action, **kw))  # noqa: E731
    go("resume")
    go("goto", slide_id=d["saving"])
    go("ink", stroke={"id": "x", "points": [0.1, 0.2, 0.3, 0.4]})
    now[0] += 90
    decks.delete_slide(services, d["id"], d["divider"])
    heard = []
    services.presentations.listen(d["id"], first["session_id"], heard.append)
    again = live.start(services, live.StartArgs(deck_id=d["id"], restart=True, keep=True))
    assert again["slides"][again["slide_index"]]["id"] == d["saving"] and again["running"] and again["elapsed_seconds"] == 90
    assert again["ink"][d["saving"]][0]["id"] == "x" and again["target_seconds"] == 600 and heard[-1]["type"] == "replaced"
    decks.delete_slide(services, d["id"], d["saving"])
    gone = live.start(services, live.StartArgs(deck_id=d["id"], restart=True, keep=True))
    assert gone["slides"][gone["slide_index"]]["id"] == d["closing"]


def test_adopt_goes_on_after_the_app_was_restarted(client):
    d = council(client.svc)
    body = {"slide_id": d["saving"], "fragment_index": -1, "elapsed_seconds": 125.5, "running": True, "route": "short", "short": [d["cover"], d["saving"], d["closing"]],
            "slide_seconds": {d["cover"]: 40, "gone": 3}, "target_seconds": 480, "ink": {d["saving"]: [{"id": "k", "points": [0.5, 0.5]}]}}
    room = client.post(f"/api/decks/{d['id']}/live-adopt", json=body).json()
    assert room["slides"][room["slide_index"]]["id"] == d["saving"] and room["running"] and room["elapsed_seconds"] == 125.5
    assert room["route"] == "short" and room["target_seconds"] == 480 and room["slide_seconds"][d["cover"]] == 40 and "gone" not in room["slide_seconds"]
    assert client.get("/api/health").json()["busy"] is True


def test_talk_answers_with_notes_times_and_short_version(client):
    d = council(client.svc)
    talk = client.get(f"/api/decks/{d['id']}/talk").json()
    assert talk["main_slide_count"] == 5 and talk["slides"][0]["notes"] and talk["slides"][3]["seconds"] > talk["slides"][0]["seconds"]
    assert set(talk["short"]) <= {s["id"] for s in talk["slides"]} and talk["order"][0] == d["cover"]


def test_the_phone_leads_the_talk_and_closes_with_it(services, monkeypatch):
    d = council(services)
    with pytest.raises(CiceroError):
        services.remote.open(d["id"])
    live.start(services, live.StartArgs(deck_id=d["id"]))
    services.remote.host = "127.0.0.1"
    services.config.port = 0
    monkeypatch.setattr("cicero_hoard.remote.addresses", lambda: ["127.0.0.1"])
    view = services.remote.open(d["id"])
    try:
        assert view["url"].startswith("http://127.0.0.1:") and "<svg" in view["qr"]
        get = lambda path: urllib.request.urlopen(f"{view['url']}/{path}", timeout=5)  # noqa: E731
        page = get("").read().decode()
        assert "Siguiente" in page and 'id="remote"' in page
        talk = json.loads(get("talk.json").read())
        assert talk["state"]["slide_index"] == 0 and talk["slides"][0]["notes"]
        assert "/api/assets/" not in get("slides.html").read().decode()
        events = get("events")
        assert json.loads(events.readline().decode().removeprefix("data: "))["type"] == "state"
        assert services.remote.view()["seen"] == 1

        def send(path, body):
            request = urllib.request.Request(f"{view['url']}/{path}", data=json.dumps(body).encode(), headers={"Content-Type": "application/json"}, method="POST")
            return json.loads(urllib.request.urlopen(request, timeout=5).read())
        heard = []
        services.presentations.listen(d["id"], talk["state"]["session_id"], heard.append)
        assert send("control", {"action": "next"})["slide_index"] == 1
        assert send("pointer", {"x": 0.25, "y": 0.5})["ok"] and heard[-1] == {"type": "pointer", "x": 0.25, "y": 0.5, "from": ""}
        with pytest.raises(urllib.error.HTTPError) as bad:
            send("control", {"action": "goto", "slide_index": 30})
        assert bad.value.code == 400
        with pytest.raises(urllib.error.HTTPError) as other:
            urllib.request.urlopen(re.sub(r"/\w+$", "/000000/talk.json", view["url"]), timeout=5)
        assert other.value.code == 404
        events.close()
    finally:
        assert services.remote.close() == {"on": False}
    with pytest.raises((urllib.error.URLError, ConnectionError)):
        urllib.request.urlopen(view["url"], timeout=2)


def test_package_carries_each_picture_once_and_asks_for_nothing(services):
    d = council(services)
    picture = decks.add_asset(services, d["id"], png_bytes(), "foto.png")["asset_id"]
    for key in ("history", "saving"):
        decks.patch_slide(services, d["id"], d[key], {"layout": "image_text", "blocks": [{"type": "image", "asset_id": picture, "caption": "Foto"}]})
    decks.patch_slide(services, d["id"], d["cover"], {"notes": "Nota con </script> y <!-- dentro"})
    built = export_show.build(services, d["id"])
    html = built["html"]
    assert html.count(f'data-asset-id="{picture}"') == 1 and "/api/assets/" not in html and not built["media"]
    data = json.loads(re.search(r'id="show-data">(.*?)</script>', html, re.S).group(1))
    assert data["talk"]["slides"][0]["notes"] == "Nota con </script> y <!-- dentro" and data["state"]["main_slide_count"] == 5
    assert "<script" not in data["still"] and f'data-asset="{picture}"' in data["stage"]
    assert not re.search(r'(?:src|href)="https?://', html)
    export = export_show.create(services, d["id"], ["pptx"])
    path, view = decks.export_file(services, export["id"])
    names = zipfile.ZipFile(BytesIO(path.read_bytes())).namelist()
    assert view["format"] == "show" and sorted(n.rsplit(".", 1)[1] for n in names) == ["html", "pptx"]


def test_heavy_media_goes_beside_the_page(services):
    d = council(services)
    services.db.execute("INSERT INTO assets(id,deck_id,filename,mime,ext,width,height,bytes,sha256,created_ts) VALUES('VID',?,'v.mp4','video/mp4','mp4',16,9,4000,'x',0)", (d["id"],))
    services.db.execute("INSERT INTO media_metadata(asset_id,definition) VALUES('VID','{\"kind\": \"video\", \"duration\": 8}')")
    (services.config.assets_dir).mkdir(parents=True, exist_ok=True)
    (services.config.assets_dir / "VID.mp4").write_bytes(b"0" * 4000)
    decks.patch_slide(services, d["id"], d["history"], {"blocks": [{"type": "video", "asset_id": "VID", "caption": "Olmos"}]})
    data, ext, info = export_show.package(services, d["id"], inline_limit=1000)
    names = zipfile.ZipFile(BytesIO(data)).namelist()
    assert ext == "zip" and info["media_files"] == 1 and "media/VID.mp4" in names


def test_preflight_words_what_would_be_seen(services):
    d = council(services)
    decks.patch_slide(services, d["id"], d["history"], {"blocks": [{"type": "text", "text": "Más", "action": {"kind": "url", "url": "http://127.0.0.1:9/nada"}}]})

    def play(svc, deck, built):
        assert len(built["slides_state"]) == 6
        return [{"code": "media", "level": "stop", "slide_id": d["saving"], "name": "Olmos", "detail": "codec"}], {"open_seconds": 0.4, "fonts": []}
    result = preflight.check(services, d["id"], play=play)
    codes = {f["code"]: f for f in result["findings"]}
    assert result["ready"] is False and codes["media"]["position"] == 4 and codes["link"]["level"] == "stop" and "links_need_network" in codes
    assert not any(f["code"] == "missing_notes" and f.get("slide_id") == d["extra"] for f in result["findings"])
    kept = preflight.run(services, preflight.PreflightArgs(deck_id=d["id"], run=False))
    assert kept["current"] and kept["findings"] == result["findings"]
    decks.patch_slide(services, d["id"], d["history"], {"title": "Otra"})
    assert preflight.run(services, preflight.PreflightArgs(deck_id=d["id"], run=False))["current"] is False
