import copy
import pytest
from cicero_hoard.rehearsal import rehearsal_plan, spoken_notes
from cicero_hoard.errors import CiceroError
from cicero_hoard import agent_tools, decks


def _deck(notes):
    return {'id':'fixture','slides':[{'id':f's{i}','position':i+1,'title':f'Slide {i+1}','notes':n} for i,n in enumerate(notes)]}


def test_support_excluded_exact_clock_and_repeat_is_read_only():
    d=_deck(['hello '*60,'hola '*60,'backup '*2000]);before=copy.deepcopy(d)
    p=rehearsal_plan(d,duration_minutes=2,words_per_minute=120,pause_seconds=5,main_slides=2,reserve_ratio=0)
    assert p['estimated_seconds']==70 and p['remaining_seconds_estimate']==50
    assert p['timeline'][0]['start']=='00:00' and p['timeline'][-1]['end']=='02:00'
    assert p['support_slides']==1 and sum(s['slot_seconds'] for s in p['timeline'])==120
    assert p['actual_elapsed_seconds'] is None
    assert rehearsal_plan(d,duration_minutes=2,words_per_minute=120,pause_seconds=5,main_slides=2,reserve_ratio=0)==p
    assert d==before


def test_schedule_does_not_hide_overlong_speech():
    p=rehearsal_plan(_deck(['word '*300]),duration_minutes=1,words_per_minute=100,pause_seconds=0,reserve_ratio=0)
    assert p['estimated_seconds']==180 and p['planned_seconds']==60
    assert p['fits_estimate'] is False and p['remaining_seconds_estimate']==-120


def test_missing_notes_are_not_zero_length_measured_speech():
    p=rehearsal_plan(_deck(['Known note','']),main_slides=2)
    assert p['estimated_seconds'] is None and p['fits_estimate'] is None
    assert p['missing_notes']==['s1'] and p['actual_elapsed_seconds'] is None
    citation_only=rehearsal_plan(_deck(['(PDF p.7)']))
    assert citation_only['missing_notes']==['s0'] and citation_only['estimated_seconds'] is None


def test_citations_are_excluded_but_spoken_parentheses_remain():
    assert spoken_notes('Say this (an estimate). (75 s; PDF pp.70–71)')=='Say this (an estimate).'
    assert spoken_notes('Hola. (p. 7)')=='Hola.'
    assert spoken_notes('Hello\nSource: report p.7')=='Hello'


@pytest.mark.parametrize('notes,count',[([],None),(['x'],2),(['x'],0)])
def test_invalid_selection_is_not_silently_clamped(notes,count):
    with pytest.raises(CiceroError):rehearsal_plan(_deck(notes),main_slides=count)


def test_real_tool_never_changes_notes_revisions_or_approvals(services,deck):
    before=decks.deck_view(services,deck['id'])
    result=agent_tools.call_tool(services,'deck_rehearsal',{'deck_id':deck['id'],'main_slides':1,'duration_minutes':1})
    assert result['timeline'][0]['slide_id']==before['slides'][0]['id']
    assert decks.deck_view(services,deck['id'])==before


def test_browser_plan_matches_tool_and_keeps_deck_unchanged(client):
    from conftest import new_deck
    deck = new_deck(client.svc)
    slide = client.post(f"/api/decks/{deck['id']}/slides", json={'title': 'First', 'notes': 'hello ' * 60}).json()
    client.post(f"/api/decks/{deck['id']}/slides", json={'title': 'Support', 'notes': 'backup ' * 80})
    before = decks.deck_view(client.svc, deck['id'])
    options = dict(duration_minutes=2, words_per_minute=120, pause_seconds=5, main_slides=1, reserve_ratio=0.1)
    response = client.post(f"/api/decks/{deck['id']}/rehearsal", json=options)
    assert response.status_code == 200
    assert response.json() == agent_tools.call_tool(client.svc, 'deck_rehearsal', {'deck_id': deck['id'], **options})
    assert response.json()['timeline'][0]['slide_id'] == slide['id']
    assert response.json()['support_slides'] == 1
    download = client.get(f"/api/decks/{deck['id']}/rehearsal.txt", params=options)
    assert download.status_code == 200 and download.text == response.json()['text']
    assert 'attachment' in download.headers['content-disposition']
    assert all(item['notes'] in download.text for item in before['slides'])
    english = client.post(f"/api/decks/{deck['id']}/rehearsal", json={**options, 'language': 'en'}).json()
    assert 'Time limit: 02:00' in english['text'] and 'Support slides' in english['text']
    assert client.post(f"/api/decks/{deck['id']}/rehearsal", json={**options, 'words_per_minute': 0}).status_code == 400
    assert decks.deck_view(client.svc, deck['id']) == before


def test_schedule_keeps_a_reserve_and_flags_a_tight_estimate():
    # 1,766 words at 130 wpm with 10 s per slide over 14 slides: about 16 min for a 15 min defence
    notes=['palabra '*126]*13+['palabra '*128]
    p=rehearsal_plan(_deck(notes),duration_minutes=15,main_slides=14)
    assert p['reserve_seconds']==90 and p['budget_seconds']==810
    assert sum(s['slot_seconds'] for s in p['timeline'])==810 and p['timeline'][-1]['end']=='13:30'
    assert p['risk']=='over' and p['fits_with_reserve'] is False
    assert any('over the limit' in w for w in p['warnings'])


def test_optimistic_assumptions_cannot_make_a_long_speech_look_safe():
    notes=['palabra '*126]*13+['palabra '*128]
    fast=rehearsal_plan(_deck(notes),duration_minutes=15,main_slides=14,words_per_minute=135,pause_seconds=3)
    assert fast['fits_estimate'] is True and fast['risk']=='tight' and fast['fits_with_reserve'] is False
    assert len(fast['warnings'])==2 and 'optimistic' in fast['warnings'][0]
    racing=rehearsal_plan(_deck(notes),duration_minutes=15,main_slides=14,words_per_minute=160,pause_seconds=10)
    assert 'faster than a typical' in racing['warnings'][0]
    calm=rehearsal_plan(_deck(['palabra '*90]*14),duration_minutes=15,main_slides=14)
    assert calm['risk']=='ok' and calm['warnings']==[]


@pytest.mark.parametrize('ratio',[-0.1,1,1.5])
def test_invalid_reserve_is_rejected(ratio):
    with pytest.raises(CiceroError):rehearsal_plan(_deck(['x']),reserve_ratio=ratio)


def test_save_speaker_script_updates_notes_as_one_operation(client):
    from cicero_hoard import decks

    svc = client.svc
    deck_id = client.post("/api/decks", json={"title": "Sample rehearsal"}).json()["id"]
    first = decks.add_slide(svc, deck_id, title="First slide", notes="Original opening")
    second = decks.add_slide(svc, deck_id, title="Second slide", notes="Original closing")
    body = {"changes": [
        {"slide_id": first["id"], "expected_revision": first["revision"], "notes": "A longer opening for the rehearsal"},
        {"slide_id": second["id"], "expected_revision": second["revision"] + 1, "notes": "A new conclusion"},
    ]}
    route = f"/api/decks/{deck_id}/rehearsal/notes"
    assert client.patch(route, json=body).status_code == 409
    assert decks.get_slide(svc, deck_id, first["id"])["notes"] == "Original opening"

    body["changes"][1]["expected_revision"] = second["revision"]
    saved = client.patch(route, json=body)
    assert saved.status_code == 200, saved.json()
    assert [slide["notes"] for slide in saved.json()["slides"]] == [
        change["notes"] for change in body["changes"]
    ]
    plan = client.post(f"/api/decks/{deck_id}/rehearsal", json={}).json()
    assert [item["word_count"] for item in plan["timeline"]] == [6, 3]
