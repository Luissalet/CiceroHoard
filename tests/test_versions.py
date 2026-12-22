"""A version follows its original: what changes there is proposed here, and what was adapted here stays."""

import pytest

from cicero_hoard import decks, versions
from cicero_hoard.agent_tools import call_tool
from cicero_hoard.errors import CiceroError
from conftest import new_deck, png_bytes
from test_family_related import served  # noqa: F401
from test_slide_canvas import page  # noqa: F401


def talk(svc):
    deck = new_deck(svc, title="Invented talk")["id"]
    slides = [
        dict(layout="title", title="Opening", notes="Hello everybody."),
        dict(title="Water fell by half", blocks=[{"type": "bullets", "items": ["From 400 to 200 in summer", "It cost 1800"]}], notes="Point at the figure. " * 6),
        dict(title="A detour", blocks=[{"type": "text", "text": "A long story that can wait"}], notes="Tell the story slowly. " * 60),
        dict(layout="closing", title="What we decide", blocks=[{"type": "bullets", "items": ["Water", "The figure"]}], notes="Vote."),
    ]
    return deck, [decks.add_slide(svc, deck, **s)["id"] for s in slides]


def tool(svc, name, **args):
    return call_tool(svc, name, args, cap=False)


def pending(svc, proposal):
    return [c for c in svc.proposals.get(proposal["id"])["changes"] if c["status"] == "pending"]


def of(svc, deck):
    return decks.deck_view(svc, deck)["slides"]


def test_a_version_has_what_fits_and_knows_where_it_comes_from(services):
    deck, ids = talk(services)
    plan = tool(services, "deck_versions", deck_id=deck, minutes=1.5)["plan"]
    kept = [r["slide_id"] for r in plan["slides"] if r["kept"]]
    assert ids[2] not in kept and {ids[0], ids[1], ids[3]} == set(kept) and plan["seconds"] <= 90
    made = tool(services, "deck_version_create", deck_id=deck, minutes=1.5, audience="Neighbours")
    copy = decks.deck_view(services, made["deck_id"])
    assert copy["title"] == "Invented talk (1,5 min)" and copy["audience"] == "Neighbours" and len(copy["slides"]) == 3
    assert made["version_of"]["deck_id"] == deck and made["version_of"]["behind"] == 0
    assert [v["deck_id"] for v in tool(services, "deck_versions", deck_id=deck)["versions"]] == [made["deck_id"]]
    listed = {d["id"]: d for d in decks.list_decks(services)["items"]}
    assert listed[made["deck_id"]]["version_of"] == deck and "version_of" not in listed[deck]
    with pytest.raises(CiceroError):
        tool(services, "deck_version_update", deck_id=deck)


def test_changes_of_the_original_are_offered_and_the_adapted_text_stays(services):
    deck, ids = talk(services)
    version = tool(services, "deck_version_create", deck_id=deck, slide_ids=ids[:2])["deck_id"]
    first, second = (s["id"] for s in of(services, version))
    # adapted here: the first bullet; changed there: the second bullet, the notes and the title
    decks.patch_slide(services, version, second, {"blocks": [{"type": "bullets", "items": ["Half the water", "It cost 1800"]}]})
    decks.patch_slide(services, deck, ids[1], {"title": "Water fell by 52 %", "blocks": [{"type": "bullets", "items": ["From 400 to 200 in summer", "It cost 1840"]}]})
    state = tool(services, "deck_versions", deck_id=version)["version_of"]
    assert state["behind"] == 1 and state["changed"][0]["fields"] == ["title", "blocks"] and state["own"] == 1
    offered = tool(services, "deck_version_update", deck_id=version)
    assert of(services, version)[1]["title"] == "Water fell by half"                       # nothing is written by itself
    changes = pending(services, offered["proposal"])
    assert {c["path"].split("/")[2] for c in changes} == {"title", "blocks"}
    assert tool(services, "deck_versions", deck_id=version)["version_of"]["waiting"] == len(changes)
    title = next(c for c in changes if c["path"].endswith("/title"))
    services.proposals.decide(offered["proposal"]["id"], keep=[c["id"] for c in changes if c is not title], discard=[title["id"]])
    slide = of(services, version)[1]
    assert slide["title"] == "Water fell by half" and slide["blocks"][0]["items"] == ["Half the water", "It cost 1840"]
    # decided is decided: the title that was discarded is not offered again until it changes again
    state = tool(services, "deck_versions", deck_id=version)["version_of"]
    assert state["behind"] == 0 and state["waiting"] == 0
    assert tool(services, "deck_version_update", deck_id=version)["proposal"] is None
    decks.patch_slide(services, deck, ids[1], {"title": "Water fell by 55 %"})
    again = pending(services, tool(services, "deck_version_update", deck_id=version)["proposal"])
    assert [c["path"].split("/")[2] for c in again] == ["title"]


def test_what_still_waits_is_offered_again_with_what_came_later(services):
    deck, ids = talk(services)
    version = tool(services, "deck_version_create", deck_id=deck, slide_ids=ids[:2])["deck_id"]
    decks.patch_slide(services, deck, ids[0], {"title": "Welcome"})
    decks.patch_slide(services, deck, ids[1], {"notes": "New notes."})
    first = tool(services, "deck_version_update", deck_id=version)["proposal"]
    notes = next(c for c in pending(services, first) if c["path"].endswith("/notes"))
    services.proposals.decide(first["id"], keep=[notes["id"]])
    decks.patch_slide(services, deck, ids[1], {"title": "Another title"})
    second = tool(services, "deck_version_update", deck_id=version)["proposal"]
    assert second["id"] != first["id"]
    assert sorted(c["after"] for c in pending(services, second)) == ["Another title", "Welcome"]
    assert services.proposals.get(first["id"])["status"] == "withdrawn"


def test_new_and_deleted_slides_and_the_theme(services):
    deck, ids = talk(services)
    version = tool(services, "deck_version_create", deck_id=deck)["deck_id"]
    asset = decks.add_asset(services, deck, png_bytes(), "leaf.png")["asset_id"]
    fresh = decks.add_slide(services, deck, after_id=ids[1], layout="image_text", title="A picture", blocks=[{"type": "image", "asset_id": asset}])["id"]
    decks.delete_slide(services, deck, ids[2])
    decks.update_deck(services, deck, {"theme": "oscuro"})
    state = tool(services, "deck_versions", deck_id=version)["version_of"]
    assert [n["from"] for n in state["new"]] == [fresh] and len(state["gone"]) == 1 and state["theme_changed"]
    offered = tool(services, "deck_version_update", deck_id=version)["proposal"]
    services.proposals.decide(offered["id"], keep="all")
    view = decks.deck_view(services, version)
    assert [s["title"] for s in view["slides"]] == ["Opening", "Water fell by half", "A picture", "What we decide"] and view["theme"] == "oscuro"
    picture = view["slides"][2]["blocks"][0]["asset_id"]
    assert picture != asset and services.db.one("SELECT deck_id FROM assets WHERE id = ?", (picture,))["deck_id"] == version
    decks.patch_slide(services, deck, fresh, {"title": "Another picture"})             # the slide that came later follows too
    assert tool(services, "deck_versions", deck_id=version)["version_of"]["changed"][0]["title"] == "Another picture"


def test_what_was_improved_here_is_offered_to_the_original(services):
    deck, ids = talk(services)
    version = tool(services, "deck_version_create", deck_id=deck, slide_ids=ids[:2])["deck_id"]
    second = of(services, version)[1]["id"]
    decks.patch_slide(services, version, second, {"title": "Half the water", "notes": "Shorter."})
    decks.add_slide(services, version, after_id=second, title="Only here")
    offered = tool(services, "deck_version_update", deck_id=version, direction="to_original")
    assert offered["original"] == deck and offered["changed"] == 1 and offered["new"] == 1
    changes = pending(services, offered["proposal"])
    title = next(c for c in changes if c["path"].endswith("/title"))
    services.proposals.decide(offered["proposal"]["id"], keep=[title["id"]], discard=[c["id"] for c in changes if c is not title])
    assert of(services, deck)[1]["title"] == "Half the water" and len(of(services, deck)) == 4
    state = tool(services, "deck_versions", deck_id=version)["version_of"]
    assert state["behind"] == 0 and state["own"] == 0                                  # taken, or refused and not written again
    assert tool(services, "deck_version_update", deck_id=version, direction="to_original")["proposal"] is None


def test_the_page_makes_a_version_and_brings_it_what_changes(page):  # noqa: F811
    from playwright.sync_api import expect

    svc, base, tab = page
    deck, ids = talk(svc)
    tab.goto(f"{base}/#/deck/{deck}/versions")
    tab.get_by_label("Minutes").first.fill("1.5")
    expect(tab.get_by_text("3 slides, ")).to_be_visible()
    expect(tab.get_by_role("checkbox", name="A detour")).not_to_be_checked()
    tab.get_by_role("button", name="Create version").click()
    expect(tab.locator("h1.nombre")).to_have_text("Invented talk (1,5 min)")
    version = versions.followers(svc, deck)[0]
    decks.patch_slide(svc, deck, ids[1], {"title": "Water fell by 52 %"})
    tab.reload()
    tab.get_by_role("button", name="See the changes here").click()
    canvas = tab.frame_locator(".lienzo iframe")                                       # on the first slide that changes
    expect(canvas.get_by_text("Water fell by 52 %")).to_be_visible()                  # drawn with the change, before deciding
    assert of(svc, version)[1]["title"] == "Water fell by half"
    tab.locator("hoard-proposal").get_by_role("button", name="Keep").first.click()
    expect(canvas.locator('[data-edit="title"]')).to_have_text("Water fell by 52 %")
    assert of(svc, version)[1]["title"] == "Water fell by 52 %"
    tab.goto(f"{base}/#/deck/{deck}/versions")
    expect(tab.get_by_text("Up to date")).to_be_visible()


def test_stopping_and_deleting(services):
    deck, ids = talk(services)
    version = tool(services, "deck_version_create", deck_id=deck)["deck_id"]
    other = tool(services, "deck_version_create", deck_id=deck, slide_ids=ids[:1])["deck_id"]
    assert tool(services, "deck_version_update", deck_id=version, follow=False) == {"deck_id": version, "follows": False}
    assert tool(services, "deck_versions", deck_id=version)["version_of"] is None
    decks.delete_deck(services, deck, True)
    assert tool(services, "deck_versions", deck_id=other)["version_of"]["lost"]
    decks.delete_deck(services, other, True)
    assert versions.origins(services) == {}
