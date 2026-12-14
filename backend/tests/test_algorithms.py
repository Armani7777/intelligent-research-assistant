from pathlib import Path

import pytest

from apps.algorithms import recommendation, registry
from apps.algorithms.models import AlgorithmRun
from apps.papers.corpus import import_corpus
from apps.papers.models import Paper
from tests.test_files import pdf, upload
from tests.test_library import make_paper, save

API = "/api/v1"
SAMPLE = Path(__file__).parent / "fixtures" / "corpus_sample.jsonl"


@pytest.fixture(autouse=True)
def private_root(settings, tmp_path):
    settings.PRIVATE_MEDIA_ROOT = tmp_path / "files"


@pytest.fixture
def ac(alice, client_for):
    return client_for(alice)


@pytest.fixture
def bc(bob, client_for):
    return client_for(bob)


@pytest.fixture
def corpus(db):
    import_corpus(SAMPLE, name="sample")
    return list(Paper.objects.filter(corpora__isnull=False).order_by("id"))


def test_registry_lists_algorithms_with_defaults(ac, db):
    algos = ac.get(f"{API}/algorithms").json()
    assert {(a["capability"], a["id"], a["default"]) for a in algos} == {
        ("recommendation", "lexical-seed", True),
        ("recommendation", "recency", False),
        ("retrieval", "pg-fts-passages", True),
    }


def test_assistant_is_honestly_not_configured(ac, db):
    assert ac.get(f"{API}/assistant/status").json()["configured"] is False


# ---- passage retrieval -------------------------------------------------------------------------


@pytest.fixture
def pdf_item(ac, db, django_capture_on_commit_callbacks):
    item = save(ac, make_paper(title="Graph propagation", doi="10.9/gp")).json()
    upload(ac, item["id"], pdf(), django_capture_on_commit_callbacks)
    return item


def test_passages_from_pdf_with_provenance(ac, pdf_item):
    r = ac.get(f"{API}/retrieval/passages", {"q": "citation-graph propagation recall", "k": 5}).json()
    assert r["algorithm"] == {"id": "pg-fts-passages", "version": 1}
    pdfs = [p for p in r["results"] if p["source"] == "pdf"]
    assert pdfs and all(p["page"] in (1, 2, 3) and p["file_id"] for p in pdfs)
    from apps.files.models import Chunk

    c = Chunk.objects.get(pk=pdfs[0]["chunk_id"])
    assert (pdfs[0]["char_start"], pdfs[0]["char_end"], pdfs[0]["text"]) == (c.char_start, c.char_end, c.text)
    assert [p["score"] for p in r["results"]] == sorted((p["score"] for p in r["results"]), reverse=True)
    again = ac.get(f"{API}/retrieval/passages", {"q": "citation-graph propagation recall", "k": 5}).json()
    assert [p["chunk_id"] for p in again["results"]] == [p["chunk_id"] for p in r["results"]]  # deterministic
    run = AlgorithmRun.objects.get(pk=r["run_id"])
    assert run.algorithm_id == "pg-fts-passages" and run.result_count == len(r["results"]) and run.params["k"] == 5


def test_passages_include_abstracts_and_respect_scope(ac, pdf_item, db):
    from apps.papers.models import Paper as P

    P.objects.filter(pk=pdf_item["paper"]["id"]).update(abstract="Dense passage retrieval for open-domain QA.")
    other = save(ac, make_paper(title="Unrelated", doi="10.9/un")).json()
    r = ac.get(f"{API}/retrieval/passages", {"q": "dense passage retrieval"}).json()
    assert any(p["source"] == "abstract" and p["paper_id"] == pdf_item["paper"]["id"] for p in r["results"])
    scoped = ac.get(f"{API}/retrieval/passages", {"q": "propagation", "item": other["id"]}).json()
    assert scoped["results"] == []
    pid = ac.post(f"{API}/projects", {"title": "P"}, format="json").json()["id"]
    assert ac.get(f"{API}/retrieval/passages", {"q": "propagation", "project": pid}).json()["results"] == []


def test_passages_never_cross_workspaces(ac, bc, pdf_item):
    assert bc.get(f"{API}/retrieval/passages", {"q": "citation-graph propagation"}).json()["results"] == []
    assert bc.get(f"{API}/retrieval/passages", {"q": "x", "item": pdf_item["id"]}).status_code == 404
    pid = ac.post(f"{API}/projects", {"title": "P"}, format="json").json()["id"]
    assert bc.get(f"{API}/retrieval/passages", {"q": "x", "project": pid}).status_code == 404


# ---- recommendations ---------------------------------------------------------------------------


def test_seed_terms_are_deterministic_and_skip_stopwords():
    p = Paper(
        title="Graph retrieval for graph reranking", abstract="We propose graph-based retrieval using the method."
    )
    terms = recommendation.seed_terms([p])
    assert terms[:3] == ["graph", "retrieval", "reranking"]
    assert "propose" not in terms and "using" not in terms


def test_recommendations_exclude_library_and_are_logged(ac, corpus):
    seeds = [save(ac, p).json()["id"] for p in corpus[:2]]
    saved_other = save(ac, corpus[2]).json()
    r = ac.post(f"{API}/recommendations", {"seed_item_ids": seeds, "k": 10}, format="json")
    assert r.status_code == 200, r.content
    body = r.json()
    ids = [x["paper"]["id"] for x in body["results"]]
    assert body["algorithm"] == {"id": "lexical-seed", "version": 1} and body["seeds"] == 2
    assert 0 < len(ids) <= 10
    library_papers = {str(corpus[0].id), str(corpus[1].id), saved_other["paper"]["id"]}
    assert not set(ids) & library_papers
    scores = [x["score"] for x in body["results"]]
    assert scores == sorted(scores, reverse=True)
    assert all(x["reasons"] for x in body["results"])
    again = ac.post(f"{API}/recommendations", {"seed_item_ids": seeds, "k": 10}, format="json").json()
    assert [x["paper"]["id"] for x in again["results"]] == ids
    run = AlgorithmRun.objects.get(pk=body["run_id"])
    assert run.version == 1 and run.corpus_snapshot["corpus_records"] == 60 and len(run.params["seed_paper_ids"]) == 2


def test_swap_algorithm_without_api_change(ac, corpus):
    seeds = [save(ac, p).json()["id"] for p in corpus[:2]]
    a = ac.post(f"{API}/recommendations", {"seed_item_ids": seeds, "k": 10}, format="json").json()
    b = ac.post(f"{API}/recommendations", {"seed_item_ids": seeds, "k": 10, "algorithm": "recency"}, format="json")
    assert b.status_code == 200
    b = b.json()
    assert b["algorithm"] == {"id": "recency", "version": 1}
    assert set(a) == set(b) and set(a["results"][0]) == set(b["results"][0])  # same response shape
    dates = [x["paper"]["publication_date"] for x in b["results"]]
    assert dates == sorted(dates, reverse=True)
    bad = ac.post(f"{API}/recommendations", {"seed_item_ids": seeds, "algorithm": "nope"}, format="json")
    assert bad.status_code == 400


def test_default_algorithm_comes_from_settings(ac, corpus, settings):
    settings.IRA_ALGORITHM_DEFAULTS = {**settings.IRA_ALGORITHM_DEFAULTS, "recommendation": "recency"}
    seeds = [save(ac, corpus[0]).json()["id"]]
    assert ac.post(f"{API}/recommendations", {"seed_item_ids": seeds}, format="json").json()["algorithm"]["id"] == (
        "recency"
    )
    assert registry.default_id("recommendation") == "recency"


def test_project_seeds_and_validation(ac, bc, corpus):
    pid = ac.post(f"{API}/projects", {"title": "P"}, format="json").json()["id"]
    empty = ac.post(f"{API}/recommendations", {"project_id": pid}, format="json")
    assert empty.status_code == 400
    save(ac, corpus[0], project_id=pid)
    r = ac.post(f"{API}/recommendations", {"project_id": pid, "k": 5}, format="json")
    assert r.status_code == 200 and r.json()["seeds"] == 1
    both = ac.post(f"{API}/recommendations", {"project_id": pid, "seed_item_ids": [pid]}, format="json")
    assert both.status_code == 400
    assert bc.post(f"{API}/recommendations", {"project_id": pid}, format="json").status_code == 404
    item = ac.get(f"{API}/library/items").json()["results"][0]["id"]
    assert bc.post(f"{API}/recommendations", {"seed_item_ids": [item]}, format="json").status_code == 404


def test_failed_run_is_logged(ac, corpus, monkeypatch):
    def boom(self, req):
        raise RuntimeError("index unavailable")

    monkeypatch.setattr(recommendation.LexicalSeed, "recommend", boom)
    seeds = [save(ac, corpus[0]).json()["id"]]
    with pytest.raises(RuntimeError):
        ac.post(f"{API}/recommendations", {"seed_item_ids": seeds}, format="json")
    assert AlgorithmRun.objects.get().error == "RuntimeError: index unavailable"
