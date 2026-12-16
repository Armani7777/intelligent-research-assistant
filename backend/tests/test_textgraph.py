"""text-graph-ppr (paper 2 model). Core maths on tiny graphs; the algorithm on a recorded real OpenAlex neighbourhood
(DPR, CC0) through a fake client, so no network call and no budget is used."""

import json
import math
import zlib
from pathlib import Path

import numpy as np
import pytest

from apps.algorithms import textgraph
from apps.algorithms import textgraph_core as core
from apps.algorithms.models import AlgorithmRun
from apps.papers.providers.base import BudgetExhausted
from tests.test_library import make_paper, save

API = "/api/v1"
GRAPH = json.loads((Path(__file__).parent / "fixtures" / "openalex_graph_dpr.json").read_text())
DPR_DOI = "10.18653/v1/2020.emnlp-main.550"
SEED = GRAPH[f"doi:{DPR_DOI}"]["results"][0]
MANUSCRIPT = "Dense passage retrieval for open-domain question answering with dual encoders"


# ---- core ---------------------------------------------------------------------------------------


def test_ppr_is_a_distribution_and_matches_hand_calculation():
    # Path 0-1-2 plus an isolated node 3 (dangling): restart at 0.
    g = core.Graph(4, {(0, 1), (1, 2)})
    u = np.array([1.0, 0, 0, 0])
    r = g.ppr(u)
    assert math.isclose(r.sum(), 1.0, abs_tol=1e-9) and r[3] == 0
    # Hand iteration of r <- 0.85 (P r + dangling * u) + 0.15 u, P column-normalized by degree.
    P = np.array([[0, 0.5, 0, 0], [1, 0, 1, 0], [0, 0.5, 0, 0], [0, 0, 0, 0]])
    h = u.copy()
    for _ in range(20):
        h = 0.85 * (P @ h + h[3] * u) + 0.15 * u
    assert np.allclose(r, h)


def test_rrf_excludes_masked_before_ranking_and_breaks_ties_by_index():
    s = np.array([5.0, 9.0, 5.0, 1.0])
    mask = np.array([True, False, True, True])  # node 1 is a seed: removed before ranks are given
    v = core.rrf(s, mask)
    assert v[1] == 0 and v[0] == 1 / 61 and v[2] == 1 / 62 and v[3] == 1 / 63


def test_lambda_and_restart_mixing():
    assert core.lam(0) == 1 and core.lam(3) == 0.5 and math.isclose(core.lam(10), 3 / 13)
    g = core.Graph(5, {(0, 1), (1, 2), (2, 3), (3, 4)})
    cand = np.array([False, True, True, True, True])
    final, t, r = core.score(core.text_channel(np.array([0, 0, 3.0, 2.0, 0]), None, cand), g, cand, seeds=[0])
    assert math.isclose(r.sum(), 1.0, abs_tol=1e-9)
    assert final[0] == 0  # seeds never scored
    # n = 0: restart only from the top-10 text results (uniform), so node 11 of a 12-node path is outside it
    g12 = core.Graph(12, {(i, i + 1) for i in range(11)})
    all12 = np.ones(12, bool)
    _, _, r0 = core.score(core.text_channel(-np.arange(12.0), None, all12), g12, all12, seeds=[])
    assert r0[11] < r0[9] and math.isclose(r0.sum(), 1.0, abs_tol=1e-9)
    # no project text: restart from the seeds only
    _, t_none, r1 = core.score(None, g, cand, seeds=[0])
    assert not t_none.any() and r1[0] > r1[4]


def test_text_channel_is_the_mean_of_the_two_rrf_lists_over_all_candidates():
    mask = np.array([True, True, False, True])
    bm = np.array([2.0, 0.0, 9.0, 1.0])
    dense = np.array([0.1, 0.9, 0.0, 0.5])
    t = core.text_channel(bm, dense, mask)
    assert t[2] == 0  # masked
    assert math.isclose(t[0], (1 / 61 + 1 / 63) / 2) and math.isclose(t[1], (1 / 63 + 1 / 61) / 2)
    assert math.isclose(core.text_channel(bm, None, mask)[1], 1 / 63)  # zero-score candidates still ranked


def test_bm25_prefers_matching_documents():
    s = core.bm25("dense passage retrieval", ["dense passage retrieval for QA", "graph neural networks", ""])
    assert s[0] > 0 and s[1] == 0 and s[2] == 0


def test_reliability_is_the_stage9_lr_loo_model():
    assert math.isclose(
        core.reliability(-math.log(1), 3), 1 / (1 + math.exp(-(5.73924780182871 - 0.31741635493510495 * math.log(3))))
    )
    assert core.reliability(-math.log(50000), 10) < 0.5 < core.reliability(-math.log(2), 10)


def test_reliability_is_the_stage9_lr_all_model_with_all_four_features():
    c = core.LR_ALL
    f = {"f_text": -math.log(7), "f_loo": -math.log(3), "f_ss": 0.8}
    z = c["b0"] + c["f_text"] * f["f_text"] + c["f_loo"] * f["f_loo"] + c["f_ss"] * f["f_ss"] + c["logn"] * math.log(5)
    assert math.isclose(core.reliability(f["f_loo"], 5, f_text=f["f_text"], f_ss=f["f_ss"]), 1 / (1 + math.exp(-z)))
    assert c["b0"] == 9.319256575144534 and c["f_ss"] == -4.729653782731531  # thesis/stage9/lr.json


def test_text_rank_and_seed_similarity_features():
    t = np.array([0.0, 0.5, 0.2, 0.9])
    mask = np.ones(4, bool)
    assert core.text_rank_feature(t, mask, 1) == -math.log(2)
    assert core.text_rank_feature(t, np.array([True, False, True, True]), 1) == -math.log(2000)
    v = np.array([[1.0, 0.0], [0.0, 1.0], [1.0, 0.0]])
    assert core.seed_similarity_feature(v, 0) == 0.5


# ---- algorithm ----------------------------------------------------------------------------------


class FakeClient:
    def __init__(self, budget_left=True):
        self.filters, self.budget_left = [], budget_left

    def list_works(self, filter_, per_page=50, sort="", extra_select=""):
        self.filters.append(filter_)
        if not self.budget_left:
            raise BudgetExhausted("Today's OpenAlex budget is used up. It resets at 00:00 UTC.")
        if filter_.startswith("doi:"):
            wanted = set(filter_[4:].split("|"))
            pool = [SEED] + [w for k, v in GRAPH.items() if k != "_note" for w in v["results"]]
            res = list(
                {w["id"]: w for w in pool if (w.get("doi") or "").removeprefix("https://doi.org/") in wanted}.values()
            )
        elif filter_ == "openalex:W3015883388":
            res = [SEED]
        elif filter_ in GRAPH:
            res = GRAPH[filter_]["results"][:per_page]
        elif filter_.startswith("title_and_abstract.search:"):
            res = GRAPH["cites:W3015883388"]["results"][:3]  # a few real works as "text" candidates
        else:
            res = []
        return {"meta": {"count": len(res)}, "results": res}, None, 0.0001, False


@pytest.fixture
def ac(alice, client_for):
    return client_for(alice)


@pytest.fixture
def bc(bob, client_for):
    return client_for(bob)


@pytest.fixture(autouse=True)
def _no_model(settings):
    settings.IRA_EMBEDDINGS = False  # tests that need vectors install FakeEncoder or use the real model explicitly


class FakeEncoder:
    """Deterministic bag-of-words vectors: enough to exercise the dense channel and f_ss without the model."""

    name = "fake-encoder"

    def encode_private(self, text):
        return self.encode([text])[0]

    def encode(self, texts):
        out = np.zeros((len(texts), 64), np.float32)
        for i, t in enumerate(texts):
            for w in core.tokenize(t.replace("[SEP]", " ")):
                out[i, zlib.crc32(w.encode()) % 64] += 1
        n = np.linalg.norm(out, axis=1, keepdims=True)
        return out / np.maximum(n, 1e-12)


@pytest.fixture
def fake(monkeypatch):
    box = {"c": FakeClient()}
    monkeypatch.setattr(textgraph, "_client", lambda: box["c"])
    return box


@pytest.fixture
def project(ac, db):
    p = ac.post(f"{API}/projects", {"title": "Retrieval for QA", "description": MANUSCRIPT}, format="json").json()
    save(
        ac,
        make_paper(title="Dense Passage Retrieval for Open-Domain Question Answering", doi=DPR_DOI),
        project_id=p["id"],
    )
    return p


def rec(c, project, **kw):
    return c.post(
        f"{API}/recommendations",
        {"project_id": project["id"], "algorithm": "text-graph-ppr", "k": 10, **kw},
        format="json",
    )


def test_recommends_from_the_real_neighbourhood_with_reasons_and_run_log(ac, project, fake):
    r = rec(ac, project)
    assert r.status_code == 200, r.content
    body = r.json()
    assert body["algorithm"] == {"id": "text-graph-ppr", "version": 1} and body["scope"] == "openalex"
    assert body["seeds"] == 1 and len(body["results"]) == 10 and body["seed_warnings"] == []
    titles = [x["paper"]["title"] for x in body["results"]]
    assert "Dense Passage Retrieval for Open-Domain Question Answering" not in titles  # seed excluded
    assert any(x["reasons"][0].startswith("Linked to your papers: Dense Passage Retrieval") for x in body["results"])
    assert [x["score"] for x in body["results"]] == sorted((x["score"] for x in body["results"]), reverse=True)
    run = AlgorithmRun.objects.get(pk=body["run_id"])
    st = run.stats
    assert st["n"] == 1 and st["lambda_n"] == 0.75 and st["nodes"] > 15 and st["edges"] > 20
    assert st["openalex_calls"] == 5 and st["params"]["b"] == 1.7764 and st["params"]["c"] == 3
    assert st["text_channel"].startswith("bm25 only") and st["reliability"].startswith(
        "off (uniform seed weights; needs"
    )
    assert run.params["manuscript"]["chars"] > 0 and "Dense" not in json.dumps(run.params)  # text not logged
    assert fake["c"].filters[1:4] == [f"doi:{DPR_DOI}", "cited_by:W3015883388", "cites:W3015883388"]


def test_deterministic_and_library_excluded(ac, project, fake):
    first = rec(ac, project).json()["results"]
    assert [x["paper"]["id"] for x in rec(ac, project).json()["results"]] == [x["paper"]["id"] for x in first]
    # Save the top recommendation: it must disappear from the next run.
    ac.post(f"{API}/library/items", {"paper_id": first[0]["paper"]["id"]}, format="json")
    again = [x["paper"]["id"] for x in rec(ac, project).json()["results"]]
    assert first[0]["paper"]["id"] not in again


def test_swap_with_lexical_seed_keeps_the_response_shape(ac, project, fake):
    a = rec(ac, project).json()
    b = ac.post(
        f"{API}/recommendations", {"project_id": project["id"], "algorithm": "lexical-seed"}, format="json"
    ).json()
    assert set(a) == set(b) and b["algorithm"]["id"] == "lexical-seed" and b["scope"] == "local-corpus"


def test_no_seeds_uses_project_text_only(ac, db, fake):
    p = ac.post(f"{API}/projects", {"title": "QA", "description": MANUSCRIPT}, format="json").json()
    r = rec(ac, p)
    assert r.status_code == 200 and r.json()["seeds"] == 0
    assert fake["c"].filters == [f"title_and_abstract.search:{textgraph._search_terms('QA' + chr(10) + MANUSCRIPT)}"]
    assert AlgorithmRun.objects.get(pk=r.json()["run_id"]).stats["lambda_n"] == 1.0
    # Lexical seed still refuses a project without papers.
    assert ac.post(f"{API}/recommendations", {"project_id": p["id"]}, format="json").status_code == 400


def test_private_papers_never_sent_and_budget_is_a_clear_429(ac, db, fake):
    p = ac.post(f"{API}/projects", {"title": "QA"}, format="json").json()
    imp = ac.post(
        f"{API}/library/imports",
        {
            "format": "bibtex",
            "filename": "x.bib",
            "content": "@article{a, title={My private draft}, year={2020}, doi={10.1/private}}",
        },
        format="json",
    ).json()
    ac.post(f"{API}/library/imports/{imp['id']}/commit", {"project_id": p["id"]}, format="json")
    r = rec(ac, p)
    assert r.status_code == 200 and not any("10.1/private" in f for f in fake["c"].filters)
    assert AlgorithmRun.objects.get(pk=r.json()["run_id"]).stats["seeds_private_skipped"] == 1
    fake["c"] = FakeClient(budget_left=False)
    p2 = ac.post(f"{API}/projects", {"title": "QA2", "description": MANUSCRIPT}, format="json").json()
    r = rec(ac, p2)
    assert (
        r.status_code == 429
        and r.json()["error"]["code"] == "budget_exhausted"
        and "budget" in r.json()["error"]["message"]
    )


def _three_more_seeds(ac, project):
    # Two more seeds from the real neighbourhood plus one unrelated paper with no OpenAlex links.
    refs = GRAPH["cited_by:W3015883388"]["results"][:2]
    for w in refs:
        doi = (w.get("doi") or "").removeprefix("https://doi.org/")
        save(ac, make_paper(title=w["title"], doi=doi), project_id=project["id"])
    save(ac, make_paper(title="Protein folding with deep learning", doi="10.9/protein"), project_id=project["id"])


def test_reliability_without_embeddings_falls_back_to_lr_loo(ac, project, fake):
    _three_more_seeds(ac, project)
    body = rec(ac, project).json()
    run = AlgorithmRun.objects.get(pk=body["run_id"])
    assert run.stats["reliability"].startswith("lr-loo") and run.stats["n"] >= 3
    assert all(0 <= w["reliability"] < 0.5 for w in body["seed_warnings"])


def test_isolation(ac, bc, project, fake):
    assert (
        bc.post(
            f"{API}/recommendations", {"project_id": project["id"], "algorithm": "text-graph-ppr"}, format="json"
        ).status_code
        == 404
    )


def test_exact_paper_model_uses_dense_channel_and_lr_all(ac, project, fake, monkeypatch):
    monkeypatch.setattr(textgraph.embeddings, "get", lambda: FakeEncoder())
    _three_more_seeds(ac, project)
    body = rec(ac, project).json()
    st = AlgorithmRun.objects.get(pk=body["run_id"]).stats
    assert st["text_channel"] == "bm25 + fake-encoder, mean of RRFs"
    assert st["reliability"].startswith("lr-all") and st["n"] >= 3
    assert all(0 <= w["reliability"] < 0.5 for w in body["seed_warnings"])
    assert body == rec(ac, project).json() | {"run_id": body["run_id"]}  # deterministic


def test_reliability_can_be_switched_off(ac, project, fake, settings):
    settings.IRA_TGPPR_RELIABILITY = False
    _three_more_seeds(ac, project)
    st = AlgorithmRun.objects.get(pk=rec(ac, project).json()["run_id"]).stats
    assert st["reliability"] == "off" and not rec(ac, project).json()["seed_warnings"]


@pytest.mark.skipif(
    not (Path(__file__).resolve().parents[1] / ".models" / "bge-small-en-v1.5" / "onnx" / "model.onnx").is_file(),
    reason="embedding model not downloaded (manage.py fetch_embedding_model)",
)
def test_real_bge_model_gives_unit_vectors_that_rank_related_text_higher(settings, db):
    from apps.algorithms import embeddings

    settings.IRA_EMBEDDINGS = True
    enc = embeddings.get()
    assert enc is not None
    v = enc.encode(
        [
            embeddings.paper_text("Dense passage retrieval", "Retrieval for open-domain question answering."),
            embeddings.paper_text("Sparse retrieval with BM25", "Lexical retrieval for question answering."),
            embeddings.paper_text("Sourdough baking", "Fermentation of bread dough."),
        ]
    )
    assert v.shape == (3, 384) and np.allclose(np.linalg.norm(v, axis=1), 1, atol=1e-5)
    assert v[0] @ v[1] > v[0] @ v[2] + 0.1
    assert np.array_equal(
        enc.encode([embeddings.paper_text("Sourdough baking", "Fermentation of bread dough.")])[0], v[2]
    )
