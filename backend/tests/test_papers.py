import json
import logging
from pathlib import Path

import httpx
import pytest

from apps.papers import search as search_service
from apps.papers.corpus import import_corpus
from apps.papers.identifiers import arxiv_from_doi, normalize_arxiv, normalize_doi, normalize_openalex
from apps.papers.models import Paper, PaperIdentifier, ProviderUsage, SearchRun
from apps.papers.providers.openalex import OpenAlexClient, build_params

FIXTURE = json.loads((Path(__file__).parent / "fixtures" / "openalex_search_rag.json").read_text())


class FakeOpenAlex:
    """Recorded-fixture transport (labelled: real OpenAlex response from 2026-12-13, trimmed)."""

    def __init__(self, responses=None):
        self.calls: list[httpx.Request] = []
        self.responses = list(responses or [httpx.Response(200, json=FIXTURE)])

    def __call__(self, request: httpx.Request) -> httpx.Response:
        self.calls.append(request)
        return self.responses.pop(0) if len(self.responses) > 1 else self.responses[0]

    def client(self):
        return OpenAlexClient(transport=httpx.MockTransport(self), sleep=lambda s: None)


@pytest.fixture
def fake():
    return FakeOpenAlex()


@pytest.fixture
def use_fake(monkeypatch):
    def _install(f: FakeOpenAlex):
        monkeypatch.setattr(search_service, "OpenAlexClient", f.client)
        return f

    return _install


# ---- identifiers -------------------------------------------------------------------------------


@pytest.mark.parametrize(
    "raw,expected",
    [("https://doi.org/10.1000/ABC", "10.1000/abc"), ("doi:10.1/x", "10.1/x"), ("not-a-doi", None), ("", None)],
)
def test_normalize_doi(raw, expected):
    assert normalize_doi(raw) == expected


@pytest.mark.parametrize(
    "raw,expected",
    [
        ("https://arxiv.org/abs/2404.08189v2", "2404.08189"),
        ("2605.30353v1", "2605.30353"),
        ("arXiv:hep-th/9901001", "hep-th/9901001"),
        ("junk", None),
    ],
)
def test_normalize_arxiv(raw, expected):
    assert normalize_arxiv(raw) == expected


def test_arxiv_doi_and_openalex_ids():
    assert arxiv_from_doi("10.48550/arxiv.2410.11414") == "2410.11414"
    assert normalize_openalex("https://openalex.org/W4401042735") == "W4401042735"


# ---- OpenAlex adapter ------------------------------------------------------------------------------


def test_params_map_filters_and_sort():
    p = build_params(
        "rag", year_from=2020, year_to=2024, type_="article", oa=True, sort="citations", page=2, per_page=10
    )
    assert p["filter"] == "publication_year:2020-2024,type:article,is_oa:true"
    assert p["sort"] == "cited_by_count:desc" and p["page"] == 2 and p["per_page"] == 10


@pytest.mark.django_db
def test_search_maps_records_dedups_and_records_run(alice, client_for, fake, use_fake):
    use_fake(fake)
    r = client_for(alice).get("/api/v1/papers/search", {"q": "rag hallucination"})
    assert r.status_code == 200, r.content
    body = r.json()
    assert body["source"] == "openalex" and body["algorithm"] == "openalex-relevance"
    assert body["total"] == FIXTURE["meta"]["count"] and len(body["results"]) == 5
    first = body["results"][0]
    assert first["title"] == FIXTURE["results"][0]["title"]
    assert first["doi"] == "10.18653/v1/2024.naacl-industry.19" and first["arxiv_id"] == "2404.08189"
    assert first["sources"] == ["openalex"] and first["cited_by_count"] == FIXTURE["results"][0]["cited_by_count"]
    assert body["cost_usd"] == 0.001 and body["budget"]["spent_today_usd"] == pytest.approx(0.001)
    run = SearchRun.objects.get(pk=body["search_run_id"])
    assert run.workspace == alice.workspace and run.status == "ok" and run.result_count == 5
    # Second identical search is served from cache: no provider call, no cost.
    r2 = client_for(alice).get("/api/v1/papers/search", {"q": "rag hallucination"}).json()
    assert r2["cached"] is True and r2["cost_usd"] == 0 and len(fake.calls) == 1
    assert [x["id"] for x in r2["results"]] == [x["id"] for x in body["results"]]
    assert Paper.objects.count() == 5


@pytest.mark.django_db
def test_budget_exhausted_blocks_call(alice, client_for, fake, use_fake, settings):
    use_fake(fake)
    settings.OPENALEX_DAILY_BUDGET_USD = "0.001"
    c = client_for(alice)
    assert c.get("/api/v1/papers/search", {"q": "one"}).status_code == 200
    r = c.get("/api/v1/papers/search", {"q": "two"})
    assert r.status_code == 429 and r.json()["error"]["code"] == "budget_exhausted"
    assert len(fake.calls) == 1
    assert SearchRun.objects.filter(status="error", error_code="budget_exhausted").count() == 1


@pytest.mark.django_db
@pytest.mark.parametrize(
    "responses,status,code,calls",
    [
        ([httpx.Response(429)] * 3, 503, "provider_rate_limited", 3),
        ([httpx.Response(500)] * 3, 502, "provider_unavailable", 3),
        ([httpx.Response(200, text="<html>")], 502, "provider_unavailable", 1),
        ([httpx.Response(200, json={"oops": 1})], 502, "provider_unavailable", 1),
        ([httpx.Response(403)], 502, "provider_unavailable", 1),
    ],
)
def test_provider_failures_are_visible(alice, client_for, use_fake, responses, status, code, calls):
    f = use_fake(FakeOpenAlex(responses))
    r = client_for(alice).get("/api/v1/papers/search", {"q": "x"})
    assert r.status_code == status and r.json()["error"]["code"] == code
    assert len(f.calls) == calls  # retries are bounded
    assert not ProviderUsage.objects.exists()  # failed calls are not billed in our meter


@pytest.mark.django_db
def test_retry_then_success(alice, client_for, use_fake):
    f = use_fake(FakeOpenAlex([httpx.Response(429), httpx.Response(200, json=FIXTURE)]))
    assert client_for(alice).get("/api/v1/papers/search", {"q": "x"}).status_code == 200
    assert len(f.calls) == 2


@pytest.mark.django_db
def test_network_error(alice, client_for, use_fake):
    class Boom(FakeOpenAlex):
        def __call__(self, request):
            self.calls.append(request)
            raise httpx.ConnectTimeout("t")

    b = use_fake(Boom())
    r = client_for(alice).get("/api/v1/papers/search", {"q": "x"})
    assert r.status_code == 502 and len(b.calls) == 3


@pytest.mark.django_db
def test_api_key_sent_but_never_logged(alice, client_for, fake, use_fake, settings, caplog):
    settings.OPENALEX_API_KEY = "secret-key-123"
    use_fake(fake)
    with caplog.at_level(logging.DEBUG):
        client_for(alice).get("/api/v1/papers/search", {"q": "keyed"})
    assert fake.calls[0].url.params["api_key"] == "secret-key-123"
    assert "secret-key-123" not in caplog.text


@pytest.mark.django_db
def test_search_validation(alice, client_for):
    c = client_for(alice)
    assert c.get("/api/v1/papers/search").json()["error"]["fields"]["q"]
    r = c.get("/api/v1/papers/search", {"q": "x", "year_from": 2024, "year_to": 2020})
    assert r.status_code == 400 and "year_to" in r.json()["error"]["fields"]
    assert c.get("/api/v1/papers/search", {"q": "x", "source": "google"}).status_code == 400


@pytest.mark.django_db
def test_search_requires_login():
    from rest_framework.test import APIClient

    assert APIClient().get("/api/v1/papers/search", {"q": "x"}).status_code == 403


# ---- local corpus + dedup ------------------------------------------------------------------------


def _write_jsonl(tmp_path, rows):
    p = tmp_path / "c.jsonl"
    p.write_text("\n".join(json.dumps(r) for r in rows) + "\nnot json\n")
    return p


ROW = {
    "arxiv_id": "2404.08189v1",
    "title": "Reducing hallucination in structured outputs via Retrieval-Augmented Generation",
    "abstract": "A general-purpose retrieval augmented generation system for workflows.",
    "authors": ["Patrice Béchard", "Orlando Marquez Ayala"],
    "categories": ["cs.CL"],
    "primary_category": "cs.CL",
    "publication_date": "2024-04-12",
    "updated_date": "2024-04-12",
    "pdf_url": "https://arxiv.org/pdf/2404.08189v1",
    "collected_at": "2026-05-31T00:00:00+00:00",
}


@pytest.mark.django_db
def test_corpus_import_validates_and_is_idempotent(tmp_path):
    bad = {**ROW, "arxiv_id": "garbage"}
    dup = {**ROW}
    no_title = {**ROW, "arxiv_id": "2401.00001", "title": "  "}
    path = _write_jsonl(tmp_path, [ROW, bad, dup, no_title, {"title": "x"}])
    rep = import_corpus(path, "t")
    assert rep.created == 1
    assert rep.skipped == {
        "invalid_arxiv_id": 1,
        "duplicate_in_file": 1,
        "empty_title": 1,
        "missing_fields": 1,
        "invalid_json": 1,
    }
    assert import_corpus(path, "t").already_imported
    p = Paper.objects.get()
    assert {(i.scheme, i.value) for i in p.identifiers.all()} == {
        ("arxiv", "2404.08189"),
        ("doi", "10.48550/arxiv.2404.08189"),
    }
    assert [a.name for a in p.authorships.all()] == ["Patrice Béchard", "Orlando Marquez Ayala"]


@pytest.mark.django_db
def test_csv_import_plan_schema(tmp_path):
    p = tmp_path / "c.csv"
    p.write_text(
        "id,title,category,category_code,published_date,updated_date,authors,first_author,summary,summary_word_count\n"
        '2301.00001v2,Some Title,Computation and Language,cs.CL,2023-01-01,2023-01-02,"A One, B Two",A One,Abstract text,2\n'  # noqa: E501
    )
    rep = import_corpus(p, "csv1")
    assert rep.created == 1
    assert [a.name for a in Paper.objects.get().authorships.all()] == ["A One", "B Two"]
    bad = tmp_path / "bad.csv"
    bad.write_text("id,title\n1,x\n")
    with pytest.raises(ValueError, match="missing columns"):
        import_corpus(bad, "csv2")


@pytest.mark.django_db
def test_openalex_result_merges_into_corpus_paper_by_arxiv_id(tmp_path, alice, client_for, fake, use_fake):
    import_corpus(_write_jsonl(tmp_path, [ROW]), "t")
    corpus_paper = Paper.objects.get()
    use_fake(fake)
    res = client_for(alice).get("/api/v1/papers/search", {"q": "rag"}).json()["results"]
    assert res[0]["id"] == str(corpus_paper.id)
    assert set(res[0]["sources"]) == {"openalex", "arxiv-corpus"}
    corpus_paper.refresh_from_db()
    assert corpus_paper.venue  # enriched from OpenAlex
    assert corpus_paper.title == ROW["title"]  # existing fields are not overwritten
    assert corpus_paper.source_records.count() == 2


@pytest.mark.django_db
def test_conflicting_identifiers_are_not_merged(tmp_path, alice, client_for, fake, use_fake):
    # Paper X owns the arXiv id, paper Y owns the DOI that OpenAlex reports for the same work.
    import_corpus(_write_jsonl(tmp_path, [ROW]), "t")
    y = Paper.objects.create(title="Other")
    PaperIdentifier.objects.create(paper=y, scheme="doi", value="10.18653/v1/2024.naacl-industry.19")
    use_fake(fake)
    client_for(alice).get("/api/v1/papers/search", {"q": "rag"})
    assert PaperIdentifier.objects.get(scheme="doi", value="10.18653/v1/2024.naacl-industry.19").paper == y


@pytest.mark.django_db
def test_local_search_fts_filters_and_order(tmp_path, alice, client_for):
    rows = [
        {**ROW, "arxiv_id": "2401.00001", "title": "Graph retrieval for citations", "publication_date": "2021-01-01"},
        {**ROW, "arxiv_id": "2401.00002", "title": "Retrieval retrieval retrieval", "publication_date": "2025-01-01"},
        {**ROW, "arxiv_id": "2401.00003", "title": "Unrelated vision", "abstract": "images only"},
    ]
    import_corpus(_write_jsonl(tmp_path, rows), "t")
    c = client_for(alice)
    body = c.get("/api/v1/papers/search", {"q": "retrieval", "source": "local"}).json()
    assert body["algorithm"] == "postgres-fts-ts_rank-v1" and body["budget"] is None and body["total"] == 2
    assert body["results"][0]["title"] == "Retrieval retrieval retrieval"
    assert c.get("/api/v1/papers/search", {"q": "retrieval", "source": "local", "year_to": 2022}).json()["total"] == 1
    by_date = c.get("/api/v1/papers/search", {"q": "retrieval", "source": "local", "sort": "date"}).json()["results"]
    assert [r["year"] for r in by_date] == [2025, 2021]
    assert c.get("/api/v1/papers/search", {"q": "zebra", "source": "local"}).json()["results"] == []


@pytest.mark.django_db
def test_local_search_excludes_papers_outside_corpora(alice, client_for, fake, use_fake):
    use_fake(fake)
    client_for(alice).get("/api/v1/papers/search", {"q": "rag"})  # caches 5 OpenAlex papers
    body = client_for(alice).get("/api/v1/papers/search", {"q": "hallucination", "source": "local"}).json()
    assert body["total"] == 0


@pytest.mark.django_db
def test_paper_detail(tmp_path, alice, client_for):
    import_corpus(_write_jsonl(tmp_path, [ROW]), "t")
    p = Paper.objects.get()
    d = client_for(alice).get(f"/api/v1/papers/{p.id}").json()
    assert d["abstract"] == ROW["abstract"] and d["references"] is None
    assert {i["scheme"] for i in d["identifiers"]} == {"arxiv", "doi"}
    assert d["provenance"][0]["provider"] == "arxiv-corpus:t" and d["provenance"][0]["licence"]
    assert set(d["missing"]) >= {"venue", "citation_count"}
    import uuid

    assert client_for(alice).get(f"/api/v1/papers/{uuid.uuid4()}").status_code == 404
