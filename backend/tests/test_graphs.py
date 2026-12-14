import json
from pathlib import Path

import httpx
import pytest

from apps.graphs import views as graph_views
from apps.graphs.models import CitationEdge
from apps.papers.providers.openalex import OpenAlexClient
from tests.test_library import make_paper, save

API = "/api/v1"
# Real OpenAlex responses recorded 2026-12-14 (CC0), trimmed; see the fixture's _note.
GRAPH = json.loads((Path(__file__).parent / "fixtures" / "openalex_graph_dpr.json").read_text())
DPR_DOI = "10.18653/v1/2020.emnlp-main.550"


class GraphTransport:
    def __init__(self):
        self.filters: list[str] = []

    def __call__(self, request: httpx.Request) -> httpx.Response:
        f = request.url.params["filter"]
        self.filters.append(f)
        # The seed lookup (by the paper's OpenAlex id or DOI) is answered with the recorded seed response.
        data = GRAPH[f] if f in GRAPH else GRAPH[f"doi:{DPR_DOI}"]
        n = int(request.url.params.get("per_page", 25))
        return httpx.Response(200, json={**data, "results": data["results"][:n]})


@pytest.fixture
def transport(monkeypatch):
    t = GraphTransport()
    monkeypatch.setattr(
        graph_views, "_client", lambda: OpenAlexClient(transport=httpx.MockTransport(t), sleep=lambda s: None)
    )
    return t


@pytest.fixture
def ac(alice, client_for):
    return client_for(alice)


@pytest.fixture
def bc(bob, client_for):
    return client_for(bob)


@pytest.fixture
def seed(ac, db):
    return save(ac, make_paper(title="Dense Passage Retrieval for Open-Domain Question Answering", doi=DPR_DOI)).json()


def build(c, item, **kw):
    return c.post(f"{API}/graphs/build", {"seed_item_id": item["id"], "limit": 10, **kw}, format="json")


def test_build_real_edges_with_provenance(ac, seed, transport):
    r = build(ac, seed)
    assert r.status_code == 200, r.content
    g = r.json()
    assert transport.filters == [f"doi:{DPR_DOI}", "cited_by:W3015883388", "cites:W3015883388"]
    rel = [n["relation"] for n in g["nodes"]]
    # One recorded work is both cited by and citing DPR; it is listed once, as a reference.
    assert rel.count("seed") == 1 and rel.count("reference") == 10 and rel.count("citation") == 9
    seed_node = next(n for n in g["nodes"] if n["relation"] == "seed")
    assert seed_node["library_item_id"] == seed["id"] and seed_node["paper_id"] == g["seed"]
    by_id = {n["paper_id"]: n for n in g["nodes"]}
    edges = {(e["source"], e["target"]) for e in g["edges"]}
    # Every reference is cited by the seed; every citation cites the seed.
    for n in g["nodes"]:
        if n["relation"] == "reference":
            assert (g["seed"], n["paper_id"]) in edges
        if n["relation"] == "citation":
            assert (n["paper_id"], g["seed"]) in edges
    assert len(edges) > 20  # plus citations among neighbours reported by OpenAlex
    assert all(a in by_id and b in by_id for a, b in edges)
    p = g["provenance"]
    assert p["provider"] == "openalex" and p["licence"].endswith("CC0 1.0") and p["cached"] is False
    assert p["references_total"] == 44 and g["truncated"] == {"references": True, "citations": True}
    assert CitationEdge.objects.count() == len(edges)


def test_second_build_is_cached_and_edges_not_duplicated(ac, seed, transport):
    first = build(ac, seed).json()
    second = build(ac, seed).json()
    assert (
        len(transport.filters) == 3 and second["provenance"]["cached"] is True and second["provenance"]["cost_usd"] == 0
    )
    assert len(second["edges"]) == len(first["edges"]) == CitationEdge.objects.count()


def test_direction_references_only(ac, seed, transport):
    g = build(ac, seed, direction="references").json()
    assert {n["relation"] for n in g["nodes"]} == {"seed", "reference"}
    assert transport.filters[1:] == ["cited_by:W3015883388"]
    assert g["provenance"]["citations_total"] is None


def test_private_and_unresolvable_seeds_never_call_provider(ac, transport):
    imp = ac.post(
        f"{API}/library/imports",
        {"format": "bibtex", "filename": "x.bib", "content": "@article{a, title={My private draft}, year={2020}}"},
        format="json",
    ).json()
    ac.post(f"{API}/library/imports/{imp['id']}/commit", {}, format="json")
    private = ac.get(f"{API}/library/items", {"q": "private draft"}).json()["results"][0]
    r = build(ac, private)
    err = r.json()["error"]
    assert r.status_code == 400 and err["code"] == "seed_not_resolvable"
    # The specific code still carries a readable message for the UI (regression: it used to be empty).
    assert err["message"].startswith("Imported private records are never sent to OpenAlex")
    assert err["fields"]["seed_item_id"] == [err["message"]]
    assert transport.filters == []


def test_budget_exhausted_maps_to_429(ac, seed, transport, settings):
    settings.OPENALEX_DAILY_BUDGET_USD = "0.0001"
    r = build(ac, seed)
    assert r.status_code == 429 and r.json()["error"]["code"] == "budget_exhausted"


def test_save_and_reload_snapshot_isolated(ac, bc, seed, transport):
    project = ac.post(f"{API}/projects", {"title": "Thesis"}, format="json").json()
    g = build(ac, seed).json()
    keep = [n for n in g["nodes"] if n["relation"] != "citation"]
    body = {
        "title": "DPR references",
        "seed_item_id": seed["id"],
        "direction": "both",
        "limit": 10,
        "nodes": [{"paper_id": n["paper_id"], "relation": n["relation"]} for n in keep],
    }
    r = ac.post(f"{API}/projects/{project['id']}/graphs", body, format="json")
    assert r.status_code == 201, r.content
    saved = r.json()
    assert saved["node_count"] == 11 and len(saved["nodes"]) == 11
    assert all(e["source"] in {n["paper_id"] for n in saved["nodes"]} for e in saved["edges"])
    assert ac.get(f"{API}/graphs", {"project": project["id"]}).json()[0]["title"] == "DPR references"
    again = ac.get(f"{API}/graphs/{saved['id']}").json()
    assert len(again["edges"]) == len(saved["edges"]) and len(transport.filters) == 3  # no provider call
    assert bc.get(f"{API}/graphs/{saved['id']}").status_code == 404
    assert bc.delete(f"{API}/graphs/{saved['id']}").status_code == 404
    assert bc.get(f"{API}/graphs").json() == []
    assert build(bc, seed).status_code == 404  # Alice's item id
    assert ac.delete(f"{API}/graphs/{saved['id']}").status_code == 204


def test_seed_is_always_the_picked_paper_even_if_its_openalex_id_belongs_to_another_record(ac, transport):
    # Another local record already carries the OpenAlex id that the DOI lookup returns.
    make_paper(title="Some other record", doi=None)
    from apps.papers.models import PaperIdentifier

    other = PaperIdentifier.objects.get(paper__title="Some other record", scheme="openalex")
    other.value = "W3015883388"
    other.save()
    picked = save(ac, make_paper(title="My copy of DPR", doi=DPR_DOI)).json()
    g = build(ac, picked).json()
    seed_node = next(n for n in g["nodes"] if n["relation"] == "seed")
    assert seed_node["title"] == "My copy of DPR" and seed_node["library_item_id"] == picked["id"]
    assert all(n["title"] != "Some other record" for n in g["nodes"])
