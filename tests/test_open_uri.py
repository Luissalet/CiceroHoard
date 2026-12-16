"""x-family.open: the Hub's own resolver turns each URI Cicero publishes to the central memory into a page that shows it."""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
HUB = Path(os.environ.get("HOARD_HUB_DIR") or ROOT.parent / "Hoard Hub")

# (uri, locator, path expected under the app's address)
CASES = [
    ("hoard://cicero/deck/d0c1", None, "/#/deck/d0c1?family=1"),
    ("hoard://cicero/slide/s1", None, "/#/slide/s1"),
    ("hoard://cicero/theme/t1", None, "/#/theme/t1"),
    ("hoard://cicero/source/12", "chars:1200-2400", "/#/source/12?from=1200&to=2400"),
    ("hoard://cicero/source/12", "rows:4", "/#/source/12?rows=4"),
    ("hoard://cicero/source/12", None, "/#/source/12"),
    ("hoard://cicero/source/12", "page:2", "/#/source/12"),
]
NOT_LINKED = ["hoard://cicero/unknown/id", "hoard://another/deck/d0c1"]

RESOLVER = r'''
import json, sys
sys.path.insert(0, sys.argv[1])
from hoard_link.hub.open_uri import declared_patterns, resolve
data = json.loads(sys.stdin.read())
family = data["manifest"].get("x-family") or {}
patterns, errors = declared_patterns(family)
apps = [{"id": data["manifest"]["id"], "name": data["manifest"]["name"], "url": "http://app.test", "state": "running",
         "launchable": True, "family": family}]
print(json.dumps({"patterns": len(patterns), "errors": errors,
                  "results": [resolve(c[0], c[1], apps) for c in data["cases"]]}))
'''


def _manifest() -> dict:
    return json.loads((ROOT / "faustus-plugin.json").read_text(encoding="utf-8"))


def _hub_resolve(tmp_path: Path, cases: list) -> dict:
    if not (HUB / "hoard_link" / "hub" / "open_uri.py").is_file():
        pytest.skip("the Hub source is unavailable; set HOARD_HUB_DIR")
    script = tmp_path / "resolve_with_hub.py"
    script.write_text(RESOLVER, encoding="utf-8")
    out = subprocess.run([sys.executable, str(script), str(HUB)], input=json.dumps({"manifest": _manifest(), "cases": cases}),
                         capture_output=True, text=True, timeout=120, cwd=str(tmp_path))
    assert out.returncode == 0, out.stderr
    return json.loads(out.stdout)


def test_open_patterns_are_valid_for_the_hub(tmp_path):
    answer = _hub_resolve(tmp_path, [])
    assert answer["errors"] == [] and answer["patterns"] == len(_manifest()["x-family"]["open"]) == 6


def test_each_uri_opens_the_page_that_shows_it(tmp_path):
    answer = _hub_resolve(tmp_path, [[u, loc] for u, loc, _ in CASES] + [[u, None] for u in NOT_LINKED])
    results = answer["results"]
    for (uri, locator, path), res in zip(CASES, results):
        assert res["ok"] and res["exact"], (uri, res)
        assert res["url"] == "http://app.test" + path, (uri, locator, res["url"])
    fallback, foreign = results[len(CASES):]
    assert fallback["exact"] is False and fallback["url"] == "http://app.test/"
    assert foreign["ok"] is False


def test_a_source_finds_its_deck(client):
    deck = client.post("/api/decks", json={"title": "Invented deck", "brief": "Made up for the test."}).json()
    added = client.post(f"/api/decks/{deck['id']}/sources", json={"title": "Invented note", "text": "Invented source text. " * 40})
    assert added.status_code == 201, added.text
    source_id = added.json()["id"]
    got = client.get(f"/api/sources/{source_id}/deck")
    assert got.status_code == 200 and got.json() == {"source_id": source_id, "deck_id": deck["id"]}
    assert client.get("/api/sources/999999/deck").status_code == 404


def test_a_slide_finds_its_deck(client):
    deck = client.post("/api/decks", json={"title": "Invented deck", "brief": "Made up for the test."}).json()
    added = client.post(f"/api/decks/{deck['id']}/slides", json={"title": "Invented slide"}).json()
    slide_id = added["id"]
    assert client.get(f"/api/slides/{slide_id}/deck").json() == {"slide_id": slide_id, "deck_id": deck["id"]}
    assert client.get("/api/slides/no-such-slide/deck").status_code == 404
