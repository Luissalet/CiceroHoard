import pytest

from cicero_hoard import data_links, decks
from cicero_hoard.agent_tools import call_tool
from cicero_hoard.errors import RevisionConflict
from cicero_hoard.slide_evidence import evidence
from conftest import new_deck


def linked(svc, tmp_path, *, title="Las ventas suben", language="es", periods=("T1", "T2"),
           last="130", chart="line"):
    deck_id = new_deck(svc, language=language)["id"]
    path = tmp_path / "table.csv"
    path.write_text(f"Periodo,Ventas,Costes\nT0,999,999\n{periods[0]},100,2\n{periods[1]},{last},1\nT3,1,1\n")
    link = data_links.create(svc, data_links.LinkArgs(deck_id=deck_id, path=str(path), enabled=False))
    slide = decks.add_slide(svc, deck_id, title=title, notes="Keep", blocks=[{"type": "text", "text": "Other"}])
    args = data_links.BindArgs(deck_id=deck_id, link_id=link["link_id"], slide_id=slide["id"], block_index=1,
                               mapping={"offset": 1, "limit": 2, "category_column": "Periodo", "chart": chart,
                                        "series_columns": ["Ventas", "Costes"]})
    data_links.bind(svc, args)
    return deck_id, slide["id"], path, link


def test_refresh_opens_both_snapshots_and_only_edits_the_title_on_request(client, tmp_path):
    svc = client.svc
    deck_id, slide_id, path, link = linked(svc, tmp_path)
    ref = {"deck_id": deck_id, "slide_id": slide_id}
    before = call_tool(svc, "slide_evidence", ref)
    assert before["title_trend"]["current"]["direction"] == "up"
    assert not before["title_trend"]["conflict"]
    path.write_text(path.read_text().replace("130", "80"))
    refreshed = data_links.refresh(svc, deck_id, link["link_id"])
    data_links.refresh(svc, deck_id, link["link_id"])
    base = f"/api/decks/{deck_id}"
    report = client.get(f"{base}/slides/{slide_id}/evidence").json()
    trend = report["title_trend"]
    assert trend == client.get(base + "/evidence").json()["items"][0]["title_conflict"]
    assert trend["conflict"] and trend["reversed"] and trend["position"] == 2
    assert trend["previous_revision"] == before["revision"]
    assert trend["previous"]["source_id"] == link["source_id"]
    assert trend["current"]["source_id"] == refreshed["source_id"]
    assert trend["previous"]["last"] == {"row": 3, "category": "T2", "value": 130}
    assert trend["current"]["first"] == {"row": 2, "category": "T1", "value": 100}
    assert trend["current"]["last"] == {"row": 3, "category": "T2", "value": 80}
    for snapshot in (trend["previous"], trend["current"]):
        row = client.get(f"{base}/datasets/{snapshot['source_id']}?offset=2&limit=1").json()
        assert float(row["rows"][0][1]) == snapshot["last"]["value"]
    assert decks.get_slide(svc, deck_id, slide_id)["title"] == "Las ventas suben"
    update = dict(ref, title=trend["suggested_title"], expected_revision=report["revision"])
    saved = call_tool(svc, "slide_update", update)
    assert saved["title"] == "Ventas en descenso (T1 – T2)" and saved["notes"] == "Keep"
    assert not call_tool(svc, "slide_evidence", ref)["title_trend"]["conflict"]
    assert client.get(base + "/evidence").json()["items"][0]["title_conflict"] is None
    with pytest.raises(RevisionConflict):
        call_tool(svc, "slide_update", update)
    decks.revert_slide(svc, deck_id, slide_id, report["revision"])
    assert evidence(svc, deck_id, slide_id)["title_trend"]["conflict"]


@pytest.mark.parametrize("changes", [
    {"title": "Las ventas no suben"}, {"title": "Las ventas suben y los costes caen"},
    {"title": "¿Las ventas suben?"}, {"title": "La demanda sube"}, {"last": ""},
    {"periods": ("Norte", "Sur")}, {"periods": ("T2", "T1")}, {"periods": ("T1", "T1")},
    {"periods": ("2025", "2026-03")}, {"chart": "pie"},
])
def test_no_comparison_for_ambiguous_claim_or_axis(services, tmp_path, changes):
    deck_id, slide_id, *_ = linked(services, tmp_path, **changes)
    assert evidence(services, deck_id, slide_id)["title_trend"] is None


def test_equal_endpoints_are_not_a_reversal(services, tmp_path):
    deck_id, slide_id, path, link = linked(services, tmp_path, title="Ventas rose", language="en",
                                         periods=("2025-11", "2025-12"))
    path.write_text(path.read_text().replace("130", "100"))
    data_links.refresh(services, deck_id, link["link_id"])
    trend = evidence(services, deck_id, slide_id)["title_trend"]
    assert not trend["reversed"] and trend["conflict"] and trend["current"]["direction"] == "flat"
    assert trend["suggested_title"] == "Ventas unchanged (2025-11 – 2025-12)"


def test_edited_chart_cannot_claim_bound_rows(services, tmp_path):
    deck_id, slide_id, *_ = linked(services, tmp_path, title="Los costes crecen")
    assert evidence(services, deck_id, slide_id)["title_trend"]["series"] == "Costes"
    slide = decks.get_slide(services, deck_id, slide_id)
    slide["blocks"][1]["series"][1]["values"][1] = 50
    decks.patch_slide(services, deck_id, slide_id, {"blocks": slide["blocks"]})
    assert evidence(services, deck_id, slide_id)["title_trend"] is None


def test_missing_previous_snapshot_preserves_the_current_review(services, tmp_path):
    deck_id, slide_id, path, link = linked(services, tmp_path, title="Las ventas han subido un 30%",
                                         periods=("Enero", "Marzo"))
    path.write_text(path.read_text().replace("130", "80"))
    data_links.refresh(services, deck_id, link["link_id"])
    decks.remove_source(services, deck_id, link["source_id"])
    trend = evidence(services, deck_id, slide_id)["title_trend"]
    assert trend["previous"] is None and not trend["reversed"]
    assert trend["conflict"] and trend["current"]["last"]["category"] == "Marzo"


def test_two_series_with_the_same_name_are_ambiguous(services, tmp_path):
    deck_id, slide_id, *_ = linked(services, tmp_path)
    slide = decks.get_slide(services, deck_id, slide_id)
    blocks = slide["blocks"] + [{**slide["blocks"][1], "id": "second"}]
    decks.patch_slide(services, deck_id, slide_id, {"blocks": blocks})
    assert evidence(services, deck_id, slide_id)["title_trend"] is None
