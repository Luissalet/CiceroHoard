"""Source excerpts against Mopple in shadow mode: the local excerpts never change, the comparison is ids/counts/timings only.
Mopple is never contacted: every recall is a fake."""
from __future__ import annotations

import json
import threading
from urllib.parse import quote

import pytest

from cicero_hoard import decks, generate
from cicero_hoard.errors import CiceroError
from cicero_hoard.hoard_link import fam_know
from cicero_hoard.mopple_shadow import LOG_NAME, Shadow, _default_recall, query_digest, source_id_of
from conftest import SOURCE_TEXT, FakeLink, make_services, new_deck

OTHER_TEXT = "# Plan\nLa empresa ficticia abrirá dos tiendas nuevas y revisará la logística del almacén central durante el próximo año."


def expected_uri(source_id) -> str:     # the importer's rule, written out independently of the module under test
    return "hoard://cicero/source/" + quote(str(source_id), safe="")


class FakeMopple:
    def __init__(self, hits=None, envelope=None, raises=None):
        self.hits, self.envelope, self.raises = hits, envelope, raises
        self.calls: list[dict] = []
        self.gate = threading.Event()
        self.started = threading.Event()
        self.gate.set()

    def __call__(self, query, limit, timeout_s, project):
        self.calls.append({"query": query, "limit": limit, "timeout_s": timeout_s, "project": project})
        self.started.set()
        if not self.gate.wait(30):
            raise TimeoutError("The test did not release its memory stand-in.")
        if self.raises:
            raise self.raises
        return self.envelope if self.envelope is not None else {"ok": True, "via": "mopple", "result": {"ok": True, "hits": self.hits or []}}


@pytest.fixture
def svc(tmp_path):
    services = make_services(tmp_path, link=FakeLink(available=False))   # the rule-based outline: no model needed
    services.start()
    yield services
    services.stop()


def seed(svc):
    d = new_deck(svc)
    first = decks.add_source_text(svc, d["id"], "Informe interno", SOURCE_TEXT)
    second = decks.add_source_text(svc, d["id"], "Plan anual", OTHER_TEXT)
    return d, [first["id"], second["id"]]


def outline(svc, deck_id):
    out = generate.generate_outline(svc, deck_id)
    return [{k: v for k, v in item.items() if k != "id"} for item in out["outline"]]


def log_rows(svc):
    path = svc.config.data_dir / LOG_NAME
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()] if path.exists() else []


def use(svc, fake, backend="shadow"):
    svc.shadow._recall = fake
    svc.update_settings({"knowledge_backend": backend})


def test_default_is_local_and_touches_nothing(svc):
    d, _ids = seed(svc)
    fake = FakeMopple()
    svc.shadow._recall = fake
    assert svc.get_settings()["knowledge_backend"] == "local"
    outline(svc, d["id"])
    assert fake.calls == [] and svc.shadow._thread is None and not (svc.config.data_dir / LOG_NAME).exists()
    knowledge = svc.status()["knowledge"]
    assert knowledge["effective"] == "local" and knowledge["comparisons"] == 0


def test_excerpts_are_unchanged_and_a_comparison_is_recorded(svc):
    d, ids = seed(svc)
    sources = decks.source_texts(svc, d["id"])
    query = "ventas del trimestre"
    before = generate.excerpts(sources, query, generate.SLIDE_BUDGET)
    fake = FakeMopple(hits=[{"uri": expected_uri(i), "kind": "document"} for i in before[1]])
    use(svc, fake)
    assert generate.observed_excerpts(svc, d["id"], sources, query, generate.SLIDE_BUDGET) == before
    assert svc.shadow.drain()
    (row,) = log_rows(svc)
    local = [str(i) for i in before[1]]
    assert row["deck_id"] == d["id"] and row["local_ids"] == local and row["mopple_ids"] == local
    assert row["overlap_at_k"] == 1.0 and row["error"] == "" and row["query_sha"] == query_digest(query)
    assert len(fake.calls) == 1 and fake.calls[0]["project"] == "cicero:" + d["id"] and fake.calls[0]["timeout_s"] > 0
    knowledge = svc.status()["knowledge"]
    assert knowledge["effective"] == "shadow" and knowledge["comparisons"] == 1 and knowledge["mean_overlap"] == 1.0
    assert knowledge["errors"] == 0 and knowledge["mopple_reachable"] is True and knowledge["dropped"] == 0


def test_generation_answers_exactly_as_before(tmp_path):
    results = []
    for backend in ("local", "shadow"):
        services = make_services(tmp_path / backend, link=FakeLink(available=False))
        services.start()
        try:
            d, _ids = seed(services)
            use(services, FakeMopple(), backend)
            results.append(outline(services, d["id"]))
            assert services.shadow.drain()
            assert len(log_rows(services)) == (0 if backend == "local" else 1)
        finally:
            services.stop()
    assert results[0] == results[1] and results[0]


def test_id_mapping_follows_the_importer_rule(svc):
    d, ids = seed(svc)
    assert source_id_of(expected_uri(ids[0])) == str(ids[0]) and source_id_of(expected_uri("a/b c%1")) == "a/b c%1"
    hits = [{"uri": expected_uri(999)}, {"uri": "hoard://cicero/deck/" + d["id"]}, {"uri": "hoard://coase/source/x1"}, {"uri": expected_uri(ids[0])}]
    use(svc, FakeMopple(hits=hits))
    outline(svc, d["id"])
    assert svc.shadow.drain()
    (row,) = log_rows(svc)
    assert row["mopple_ids"] == ["999", str(ids[0])]                    # another app's document is ignored
    assert row["unmapped_mopple_uris"] == ["hoard://cicero/deck/" + d["id"]]
    assert row["missing_in_local"] == ["999"] and 0 < row["overlap_at_k"] < 1


def test_mopple_down_or_raising_never_changes_the_answer(svc):
    d, _ids = seed(svc)
    before = outline(svc, d["id"])
    use(svc, FakeMopple(envelope={"ok": False, "kind": "hub_down", "error": "no hub", "via": "mopple"}))
    assert outline(svc, d["id"]) == before
    svc.shadow._recall = FakeMopple(raises=RuntimeError("boom"))
    assert outline(svc, d["id"]) == before
    assert svc.shadow.drain()
    first, second = log_rows(svc)
    assert first["error"] == "hub_down" and first["overlap_at_k"] is None and first["mopple_ids"] == []
    assert second["error"] == "RuntimeError"
    knowledge = svc.status()["knowledge"]
    assert knowledge["errors"] == 2 and knowledge["last_error"].startswith("RuntimeError") and knowledge["mopple_reachable"] is False


def test_a_slow_mopple_does_not_delay_the_answer(svc):
    d, _ids = seed(svc)
    fake = FakeMopple()
    fake.gate.clear()                                                   # Mopple hangs until released
    use(svc, fake)
    done = threading.Event()
    results = []

    def generate_while_blocked():
        results.extend(outline(svc, d["id"]) for _ in range(3))
        done.set()

    worker = threading.Thread(target=generate_while_blocked)
    worker.start()
    try:
        assert fake.started.wait(10)
        assert done.wait(15) and len(results) == 3 and not fake.gate.is_set()
    finally:
        fake.gate.set()
        worker.join(timeout=10)
    assert svc.shadow.drain()
    assert len(log_rows(svc)) == 3


def test_the_queue_is_bounded_and_drops_when_full(tmp_path):
    fake = FakeMopple()
    fake.gate.clear()
    shadow = Shadow(tmp_path, fake, queue_size=2)
    try:
        assert shadow.submit("first", "deck", ["1"], 1.0)
        assert fake.started.wait(10)
        accepted = [shadow.submit(f"q{i}", "deck", ["1"], 1.0) for i in range(12)]
        assert sum(accepted) == 2 and shadow.summary("shadow")["dropped"] == 10
    finally:
        fake.gate.set()
    assert shadow.drain()
    shadow.close()


def test_full_shadow_queue_closes_and_discards_only_pending_comparisons(tmp_path):
    fake = FakeMopple()
    fake.gate.clear()
    shadow = Shadow(tmp_path, fake, queue_size=1)
    try:
        assert shadow.submit("running", "deck", ["1"], 1.0)
        assert fake.started.wait(10)
        assert shadow.submit("pending", "deck", ["1"], 1.0)
        shadow.close(timeout=0)
        assert not shadow.submit("after close", "deck", ["1"], 1.0)
        assert shadow.summary("shadow")["dropped"] == 1
    finally:
        fake.gate.set()
    assert shadow.drain() and len(fake.calls) == 1


def test_public_recall_filters_the_source_app_and_deck(monkeypatch):
    calls = []
    monkeypatch.setattr(fam_know, "recall", lambda query, **kwargs: calls.append((query, kwargs)) or {"ok": True})
    assert _default_recall("invented query", 4, 5.0, "cicero:deck") == {"ok": True}
    assert calls == [("invented query", {"scope": {"sphere": "personal", "project": "cicero:deck"},
                                        "source_app": "cicero", "kinds": ["document"], "limit": 4, "timeout_s": 5.0})]


def test_a_malformed_memory_answer_is_distinct_from_an_empty_result(svc):
    d, _ = seed(svc)
    use(svc, FakeMopple(envelope={"ok": True, "result": {"unexpected": True}}))
    outline(svc, d["id"])
    assert svc.shadow.drain()
    assert log_rows(svc)[0]["error"] == "bad_response"
    use(svc, FakeMopple())
    outline(svc, d["id"])
    assert svc.shadow.drain()
    assert log_rows(svc)[1]["error"] == ""
    knowledge = svc.status()["knowledge"]
    assert knowledge["errors"] == 1 and knowledge["last_error"] == "" and knowledge["mopple_reachable"] is True


def test_the_log_holds_ids_and_numbers_never_text(svc):
    d, _ids = seed(svc)
    use(svc, FakeMopple())
    outline(svc, d["id"])
    assert svc.shadow.drain()
    raw = (svc.config.data_dir / LOG_NAME).read_text(encoding="utf-8")
    (row,) = log_rows(svc)
    assert set(row) == {"ts", "query_sha", "query_terms", "deck_id", "local_ids", "mopple_ids", "overlap_at_k", "k", "missing_in_mopple",
                        "missing_in_local", "unmapped_mopple_uris", "local_ms", "mopple_ms", "error"}
    for text in ("Revisión trimestral", "Resultados del tercer trimestre", "Informe interno", "Plan anual"):
        assert text not in raw
    for line in (SOURCE_TEXT + "\n" + OTHER_TEXT).splitlines():
        if len(line.strip()) > 14:
            assert line.strip() not in raw


def test_the_log_is_capped(tmp_path):
    shadow = Shadow(tmp_path, FakeMopple(), max_lines=5)
    for i in range(260):
        shadow._append({"i": i})
    rows = [json.loads(line) for line in shadow.path.read_text(encoding="utf-8").splitlines()]
    assert 5 <= len(rows) <= 205 and rows[-1] == {"i": 259}


def test_the_backend_setting_is_validated(svc):
    for value in ("shadow", "mopple", "local"):
        assert svc.update_settings({"knowledge_backend": value})["knowledge_backend"] == value
    with pytest.raises(CiceroError):
        svc.update_settings({"knowledge_backend": "both"})
    assert svc.knowledge_backend() == "local"
    svc.update_settings({"knowledge_backend": "mopple"})
    knowledge = svc.status()["knowledge"]
    assert knowledge["backend"] == "mopple" and knowledge["effective"] == "mopple" and knowledge["reads"] == 0


def test_the_setting_over_http(client):
    assert client.get("/api/settings").json()["knowledge_backend"] == "local"
    assert client.patch("/api/settings", json={"knowledge_backend": "shadow"}).json()["knowledge_backend"] == "shadow"
    assert client.patch("/api/settings", json={"knowledge_backend": "both"}).status_code == 400
    assert client.get("/api/status").json()["knowledge"]["effective"] == "shadow"


def test_mopple_ranks_current_deck_with_live_citations(svc):
    d, ids = seed(svc)
    rows = [{"id": sid, "text": text} for sid, text in zip(ids, ("First source", "Other source"))]
    first, second = [f"hoard://cicero/source/{sid}" for sid in ids]
    fake = FakeMopple(hits=[{"uri": first, "scope": {"project": "cicero:other"}}, {"uri": second, "text": "old"}])
    use(svc, fake, backend="mopple")
    text, chosen = generate.observed_excerpts(svc, d["id"], rows, "source", 16)
    assert chosen == ids[1:] and text == f"[S{ids[1]}] Other source"
    assert fake.calls[0]["project"] == "cicero:" + d["id"]
    assert svc.status()["knowledge"]["reads"] == 1
    fake.raises = TimeoutError()
    assert generate.observed_excerpts(svc, d["id"], rows, "source", 16) == generate.excerpts(rows, "source", 16)
    assert svc.status()["knowledge"]["fallbacks"] == 1


def test_mopple_empty_falls_back(svc):
    d, _ids = seed(svc)
    before = outline(svc, d["id"])
    fake = FakeMopple()
    use(svc, fake, backend="mopple")
    assert outline(svc, d["id"]) == before
    assert svc.shadow.drain() and len(fake.calls) == 1


def test_health_carries_the_block_from_memory(client, monkeypatch):
    """The hub's central memory panel reads /api/health first: the block is there, equal to /api/status, and costs no query."""
    health = client.get("/api/health").json()["knowledge"]
    assert health["backend"] == "local" and health["effective"] == "local" and health["comparisons"] == 0
    assert health == client.get("/api/status").json()["knowledge"]
    assert client.patch("/api/settings", json={"knowledge_backend": "shadow"}).status_code == 200

    def no_query(*args, **kwargs):
        raise AssertionError("the knowledge block must not read the settings table")
    with monkeypatch.context() as m:
        m.setattr(client.svc.db, "get_setting", no_query)
        block = client.svc.knowledge_summary()
    assert block["backend"] == "shadow" and block["effective"] == "shadow"
    assert client.get("/api/health").json()["knowledge"] == block


def test_health_answers_before_the_services_exist(tmp_path):
    from fastapi.testclient import TestClient
    from cicero_hoard.main import create_app
    svc = make_services(tmp_path)
    plain = TestClient(create_app(svc.config), base_url="http://127.0.0.1")     # no lifespan: no services yet
    body = plain.get("/api/health").json()
    assert body["service"] and body["counts"] == {} and "knowledge" not in body
