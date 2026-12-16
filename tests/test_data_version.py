"""A deck that follows its tables: hand edits survive a refresh, and a new version leaves the shown one as it was."""
import pytest

from cicero_hoard import connectors, data_links as dl, data_merge, data_version, datasets, decks, slide_evidence
from conftest import FakeHub, make_services, new_deck

ROWS = [["2026-07", 12, 184], ["2026-08", 9, 141], ["2026-09", 15, 236], ["2026-10", 18, 302]]


class Workshops(FakeHub):
    """Nightingale's data_handoff for one table of invented workshops whose rows the test can change."""

    def __init__(self):
        super().__init__()
        self.rows, self.version = [list(row) for row in ROWS], 1

    def call(self, app, tool, arguments=None, *, timeout=120.0):
        if (app, tool) != ("nightingale", "data_handoff"):
            return super().call(app, tool, arguments, timeout=timeout)
        text = "mes,talleres,asistentes\n" + "".join(",".join(map(str, row)) + "\n" for row in self.rows)
        return {"ok": True, "app": app, "tool": tool, "status": 200, "result": {
            "kind": "data-table", "title": "Talleres", "csv": text, "chart": None, "provenance": {
                "app": "nightingale", "ref": "hoard://nightingale/dataset/talleres", "uri": "hoard://nightingale/dataset/7",
                "dataset": "talleres", "version": self.version, "revision": str(40 + self.version),
                "fingerprint": f"print-{self.version}"}}}


@pytest.fixture
def talleres(tmp_path):
    hub = Workshops()
    svc = make_services(tmp_path, hub=hub)
    svc.start()
    deck = new_deck(svc)
    link = connectors.create(svc, connectors.ConnectorArgs(deck_id=deck["id"], kind="nightingale", dataset="talleres", interval_s=10000))
    first = decks.add_slide(svc, deck["id"], title="Octubre reúne a 302 asistentes", blocks=[], notes="Subrayar los 302.")
    second = decks.add_slide(svc, deck["id"], title="Detalle", blocks=[])
    other = decks.add_slide(svc, deck["id"], title="Equipo", blocks=[{"type": "text", "text": "Seis personas"}])
    for slide, mapping in ((first, {"category_column": "mes", "series_columns": ["asistentes"]}),
                           (second, {"kind": "table", "series_columns": ["mes", "talleres"]})):
        dl.bind(svc, dl.BindArgs(deck_id=deck["id"], link_id=link["link_id"], slide_id=slide["id"], mapping=mapping))
    yield svc, hub, deck["id"], link["link_id"], first["id"], second["id"], other["id"]
    svc.stop()


def test_hand_edits_stay_and_the_rest_follows_the_table(talleres):
    svc, hub, deck, link, chart, _, _ = talleres
    blocks = decks.get_slide(svc, deck, chart)["blocks"]
    blocks[0]["series"][0]["values"][1] = 150
    blocks[0]["series"][0].update(name="Personas", color="#0b6e4f")
    blocks[0]["categories"][0] = "Julio"
    blocks[0].update(title="Asistencia", highlight=[3])
    decks.patch_slide(svc, deck, chart, {"blocks": blocks})
    hub.rows = [["2026-06", 8, 120], ["2026-07", 12, 190], ["2026-08", 9, 143], ["2026-09", 15, 236], ["2026-10", 18, 318]]
    hub.version = 2
    result = dl.refresh(svc, deck, link)["bindings"][0]
    block = decks.get_slide(svc, deck, chart)["blocks"][0]
    assert block["categories"] == ["2026-06", "Julio", "2026-08", "2026-09", "2026-10"]
    assert block["series"][0]["values"] == [120, 190, 150, 236, 318]
    assert block["series"][0]["name"] == "Personas" and block["series"][0]["color"] == "#0b6e4f"
    assert block["title"] == "Asistencia" and block["highlight"] == [4]
    assert [(edit["row"], edit["value"], edit["table"], edit["clash"]) for edit in result["kept"]] == [("2026-08", 150, 143, True)]

    binding = dl.inspect(svc, dl.RefArgs(deck_id=deck))["items"][0]["bindings"][0]
    dl.control(svc, dl.ControlArgs(deck_id=deck, action="use_table", binding_id=binding["id"]))
    block = decks.get_slide(svc, deck, chart)["blocks"][0]
    assert block["series"][0]["values"] == [120, 190, 143, 236, 318] and block["title"] == "Asistencia"


def test_a_row_hidden_by_hand_stays_hidden_and_a_table_cell_keeps_its_edit():
    base = {"type": "table", "headers": ["Mes", "A", "B"], "rows": [["jul", "1", "2"], ["ago", "3", "4"], ["sep", "5", "6"]]}
    mine = {**base, "rows": [["jul", "1", "2*"], ["sep", "5", "6"]], "highlight_rows": [1]}
    theirs = {**base, "rows": [["jul", "1", "2"], ["ago", "3", "4"], ["sep", "5", "7"], ["oct", "8", "9"]]}
    block, kept = data_merge.merge(base, mine, theirs)
    assert block["rows"] == [["jul", "1", "2*"], ["sep", "5", "7"], ["oct", "8", "9"]] and block["highlight_rows"] == [1]
    assert {(edit["row"], edit["field"]) for edit in kept} == {("ago", "row"), ("jul", "text")}


def test_figures_lead_to_their_cell_and_to_the_saved_version(talleres):
    svc, _, deck, _, chart, _, _ = talleres
    found = slide_evidence.evidence(svc, deck, chart)
    source = found["sources"][0]
    assert source["address"] == "hoard://nightingale/dataset/7#revision:41"
    figure = next(number for number in found["numbers"] if number["value"] == "302")
    assert figure["cells"][source["source_id"]] == [{"row": "2026-10", "row_number": 4, "column": "asistentes"}]
    assert found["visuals"][0]["table"]["version"] == 1 and found["visuals"][0]["table"]["follows"]
    assert not slide_evidence.deck_evidence(svc, deck)["items"][0]["missing_visuals"]


def test_renew_makes_a_version_and_leaves_the_shown_one_alone(talleres):
    svc, hub, deck, _, chart, table, other = talleres
    assert data_version.renew(svc, data_version.RenewArgs(deck_id=deck)) == {"changed": False, "deck_id": deck, "errors": []}
    shown = {slide: decks.get_slide(svc, deck, slide) for slide in (chart, table, other)}
    hub.rows[1][2], hub.rows[3][2], hub.version = 149, 318, 2
    report = data_version.renew(svc, data_version.RenewArgs(deck_id=deck))
    assert report["changed"] and report["slides_changed"] == 1 and report["slides_untouched"] == 2
    assert report["title"].endswith("(versión 2)") and report["versions"]["previous"]["deck_id"] == deck
    assert {slide: decks.get_slide(svc, deck, slide) for slide in shown} == shown
    assert data_version.status(svc, data_version.StatusArgs(deck_id=deck))["frozen"]
    new = decks.deck_view(svc, report["deck_id"])
    assert new["slides"][0]["blocks"][0]["series"][0]["values"] == [184, 149, 236, 318]
    assert [(text["field"], text["printed"], text["replacement"]) for text in report["stale_texts"]] == [("title", "302", "318"), ("notes", "302", "318")]
    fixed = data_version.update_texts(svc, data_version.TextsArgs(deck_id=report["deck_id"]))
    assert fixed["updated"] == 2 and not fixed["stale_texts"]
    assert decks.deck_view(svc, report["deck_id"])["slides"][0]["title"] == "Octubre reúne a 318 asistentes"
    places = [slide_evidence.evidence(svc, ident, slides[0]["id"])["visuals"][0]["table"]["address"]
              for ident, slides in ((deck, decks.deck_view(svc, deck)["slides"]), (new["id"], new["slides"]))]
    assert places == ["hoard://nightingale/dataset/7#revision:41", "hoard://nightingale/dataset/7#revision:42"]


def test_key_figures_follow_the_table(talleres):
    svc, hub, deck, link, _, _, other = talleres
    recipe = {"aggregations": [{"column": "asistentes", "operation": "sum", "name": "Asistentes"}, {"column": "talleres", "operation": "sum", "name": "Talleres"}]}
    slide = dl.bind(svc, dl.BindArgs(deck_id=deck, link_id=link, slide_id=other, block_index=0, transform=recipe,
                                     mapping={"kind": "metrics", "series_columns": ["Asistentes", "Talleres"]}))["slide"]
    assert [item["value"] for item in slide["blocks"][0]["items"]] == ["863", "54"]
    blocks = slide["blocks"]
    blocks[0]["items"][0].update(label="Personas formadas", emphasis=True)
    decks.patch_slide(svc, deck, other, {"blocks": blocks})
    hub.rows[3][2], hub.version = 318, 2
    dl.refresh(svc, deck, link)
    assert decks.get_slide(svc, deck, other)["blocks"][0]["items"] == [
        {"label": "Personas formadas", "value": "879", "emphasis": True}, {"label": "Talleres", "value": "54"}]
