"""`text-graph-ppr` v1: the paper-2 model as a recommendation algorithm (spec: thesis/paper2/INTEGRATION_SPEC.md).

Inputs: the project's papers (seeds, n of them) and the project text (the "manuscript"). Candidates and citation
edges come from OpenAlex: each seed's references and its most-cited citing works, plus a text search for the
manuscript; every list asks for `referenced_works`, so edges among all fetched works are known without extra calls.
Private imported papers are never sent to OpenAlex. Scoring is in textgraph_core (pure, tested separately).
"""

import re
import time

import numpy as np
from django.conf import settings

from apps.library.models import LibraryItem
from apps.papers.identifiers import normalize_openalex
from apps.papers.models import Paper
from apps.papers.providers.openalex import OpenAlexClient, _abstract, to_dto
from apps.papers.services import upsert_paper

from . import embeddings
from . import textgraph_core as core
from .contracts import RecommendationRequest, RecommendedPaper
from .registry import register

PER_SEED = 100  # references of a seed, and its most-cited citing works
TEXT_CANDIDATES = 100
MAX_SEEDS = 20
EXTRA = "referenced_works"


def _client() -> OpenAlexClient:
    """Seam for tests."""
    return OpenAlexClient()


def _search_terms(text: str, limit: int = 12) -> str:
    """OpenAlex filter values cannot contain , | or : - keep the first content words of the manuscript."""
    words = list(dict.fromkeys(core.tokenize(text)))
    return " ".join(w for w in words if not re.search(r"[,|:]", w))[:200].strip() if words else ""


@register(
    "recommendation",
    "text-graph-ppr",
    1,
    "Paper 2 model: project text (BM25 + bge-small embeddings) and personalized PageRank on the OpenAlex citation "
    "neighbourhood of your papers, restart mixed by λn = 3/(n+3), seeds weighted by reliability, "
    "score = T + 1.7764·RRF(PPR)",
)
class TextGraphPPR:
    scope = "openalex"
    accepts_no_seeds = True

    def __init__(self):
        self.stats: dict = {}
        self.seed_warnings: list[dict] = []

    def recommend(self, req: RecommendationRequest) -> list[RecommendedPaper]:
        t0 = time.perf_counter()
        client = _client()
        st = {
            "params": {
                "alpha": core.ALPHA, "iterations": core.ITERATIONS, "rrf_k": core.RRF_K, "depth": core.DEPTH,
                "c": core.C_LAMBDA, "b": core.B_GRAPH, "per_seed": PER_SEED, "text_candidates": TEXT_CANDIDATES,
            },
            "openalex_calls": 0, "openalex_cached": 0, "openalex_cost_usd": 0.0,
        }  # fmt: skip
        works: dict[str, dict] = {}  # openalex id -> work

        def fetch(filter_: str, per_page: int, sort: str = "cited_by_count:desc") -> list[dict]:
            payload, _, cost, cached = client.list_works(filter_, per_page=per_page, sort=sort, extra_select=EXTRA)
            st["openalex_calls"] += 1
            st["openalex_cached"] += int(cached)
            st["openalex_cost_usd"] += cost
            out = []
            for w in payload.get("results", []):
                oid = normalize_openalex(w.get("id"))
                if oid:
                    works.setdefault(oid, w)
                    out.append(w)
            return out

        # Seeds: public project papers only, resolved to OpenAlex ids (batched by id and by DOI).
        seeds_db = list(Paper.objects.filter(pk__in=req.seed_paper_ids).prefetch_related("identifiers")[:MAX_SEEDS])
        private = [p for p in seeds_db if p.owner_workspace_id]
        by_oid, dois = {}, {}
        for p in seeds_db:
            if p.owner_workspace_id:
                continue
            ids = {i.scheme: i.value for i in p.identifiers.all()}
            if ids.get("openalex"):
                by_oid[ids["openalex"].upper()] = p
            if ids.get("doi"):
                dois[p.pk] = ids["doi"].lower()
        seed_oids: dict[str, Paper] = {}
        for chunk in _chunks(sorted(by_oid), 50):
            for w in fetch("openalex:" + "|".join(chunk), 50, sort=""):
                oid = normalize_openalex(w["id"])
                if oid in by_oid:
                    seed_oids[oid] = by_oid[oid]
        # DOI for seeds without an OpenAlex id, or whose id did not resolve.
        resolved = {p.pk for p in seed_oids.values()}
        by_doi = {d: p for p in seeds_db if (d := dois.get(p.pk)) and p.pk not in resolved}
        for chunk in _chunks(sorted(by_doi), 50):
            by_title = {_norm_title(by_doi[d].title): by_doi[d] for d in chunk}
            for w in fetch("doi:" + "|".join(chunk), 50, sort=""):
                d = (w.get("doi") or "").lower().removeprefix("https://doi.org/")
                # OpenAlex may answer an arXiv DOI with the merged published work, whose DOI differs: match by title.
                p = by_doi.get(d) or by_title.get(_norm_title(w.get("title") or ""))
                if p is not None:
                    seed_oids[normalize_openalex(w["id"])] = p
        st["seeds_given"] = len(req.seed_paper_ids)
        st["seeds_private_skipped"] = len(private)
        st["seeds_unresolved"] = len(seeds_db) - len(private) - len(seed_oids)
        st["n"] = len(seed_oids)

        # Neighbourhood: references (cited_by:W lists what W cites) and most-cited citing works (cites:W).
        # These lists are citation facts by themselves, so their edges to the seed are added even when a returned
        # work's own reference list is truncated.
        implied: set[tuple[str, str]] = set()
        for oid in sorted(seed_oids):
            implied |= {(oid, normalize_openalex(w["id"])) for w in fetch(f"cited_by:{oid}", PER_SEED)}
            implied |= {(normalize_openalex(w["id"]), oid) for w in fetch(f"cites:{oid}", PER_SEED)}
        terms = _search_terms(req.manuscript)
        if terms:
            fetch(f"title_and_abstract.search:{terms}", TEXT_CANDIDATES, sort="relevance_score:desc")
        st["search_terms"] = terms

        # Exclusions: seeds and everything already in the user's library (matched by OpenAlex id or DOI).
        lib = set(LibraryItem.objects.filter(workspace_id=req.workspace_id).values_list("paper_id", flat=True))
        lib_oids, lib_dois = set(), set()
        for p in Paper.objects.filter(pk__in=lib).prefetch_related("identifiers"):
            for i in p.identifiers.all():
                if i.scheme == "openalex":
                    lib_oids.add(i.value.upper())
                elif i.scheme == "doi":
                    lib_dois.add(i.value.lower())

        nodes = sorted(works)
        index = {oid: i for i, oid in enumerate(nodes)}
        edges = {(min(index[a], index[b]), max(index[a], index[b])) for a, b in implied if a != b}
        for oid, w in works.items():
            for ref in w.get("referenced_works") or []:
                r = normalize_openalex(ref)
                if r in index and r != oid:
                    a, b = index[oid], index[r]
                    edges.add((min(a, b), max(a, b)))
        g = core.Graph(len(nodes), edges)
        seeds = [index[o] for o in sorted(seed_oids) if o in index]
        cand = np.ones(len(nodes), dtype=bool)
        for i, oid in enumerate(nodes):
            d = (works[oid].get("doi") or "").lower().removeprefix("https://doi.org/")
            if oid in seed_oids or oid in lib_oids or (d and d in lib_dois):
                cand[i] = False
        titles = [works[o].get("title") or "" for o in nodes]
        abstracts = [_abstract(works[o].get("abstract_inverted_index")) for o in nodes]
        has_text = bool(req.manuscript.strip())
        enc = embeddings.get()
        vecs = None
        if enc is not None and (has_text or len(seeds) >= 3):
            vecs = enc.encode([embeddings.paper_text(t, a) for t, a in zip(titles, abstracts, strict=True)])
        st["text_channel"] = (
            f"bm25 + {enc.name}, mean of RRFs" if vecs is not None
            else "bm25 only (embedding model not installed: run manage.py fetch_embedding_model)"
        )  # fmt: skip
        t_all = None  # text channel over candidates and seeds, for f_text
        with_seeds = cand.copy()
        with_seeds[seeds] = True
        if has_text:
            bm = core.bm25(req.manuscript, [f"{t} {a}" for t, a in zip(titles, abstracts, strict=True)])
            dense = None
            if vecs is not None:
                head, _, rest = req.manuscript.partition("\n")
                dense = vecs @ enc.encode_private(embeddings.paper_text(head, rest.replace("\n", " ")))
            text = core.text_channel(bm, dense, cand)
            t_all = core.text_channel(bm, dense, with_seeds)
        else:
            text = None

        weights = None
        if settings.IRA_TGPPR_RELIABILITY and len(seeds) >= 3:
            single = {}
            for s in seeds:
                e = np.zeros(g.n)
                e[s] = 1.0
                single[s] = g.ppr(e)
            n_s = len(seeds)
            full = vecs is not None and t_all is not None
            weights = [
                core.reliability(
                    core.loo_feature(g, seeds, i, single, cand),
                    n_s,
                    f_text=core.text_rank_feature(t_all, with_seeds, seeds[i]) if full else None,
                    f_ss=core.seed_similarity_feature(vecs[seeds], i) if full else None,
                )
                for i in range(n_s)
            ]
            oid_of = {index[o]: o for o in seed_oids if o in index}
            self.seed_warnings = [
                {
                    "paper_id": str(seed_oids[oid_of[s]].id),
                    "title": seed_oids[oid_of[s]].title,
                    "reliability": round(p, 3),
                }
                for s, p in zip(seeds, weights, strict=True)
                if p < 0.5
            ]
            st["reliability"] = (
                "lr-all (f_text, f_loo, f_ss, log n; stage-9 coefficients, gamma 1)" if full
                else "lr-loo (f_loo, log n; fallback without embeddings or project text)"
            )  # fmt: skip
        else:
            st["reliability"] = "off (uniform seed weights; needs n >= 3)" if settings.IRA_TGPPR_RELIABILITY else "off"

        final, trrf, ppr = core.score(text, g, cand, seeds, weights)
        order = core.rank_order(final, cand & (final > 0), depth=req.k * 2)
        st.update(nodes=g.n, edges=g.edges, candidates=int(cand.sum()), lambda_n=round(core.lam(len(seeds)), 4))

        # Explanations: directly linked seeds, and project-text terms in the title.
        seed_title = {index[o]: p.title for o, p in seed_oids.items() if o in index}
        nbrs: dict[int, set[int]] = {}
        for a, b in edges:
            nbrs.setdefault(a, set()).add(b)
            nbrs.setdefault(b, set()).add(a)
        qterms = set(core.tokenize(req.manuscript))
        out = []
        for i in order:
            dto = to_dto(works[nodes[i]], _now())
            if not dto:
                continue
            paper, _ = upsert_paper(dto)
            if paper.id in lib:  # matched a library paper through another identifier
                continue
            if len(out) == req.k:
                break
            reasons = []
            linked = [seed_title[s] for s in sorted(nbrs.get(int(i), set()) & set(seeds))]
            if linked:
                reasons.append("Linked to your papers: " + "; ".join(t[:60] for t in linked[:2]))
            shared = [t for t in dict.fromkeys(core.tokenize(works[nodes[i]].get("title") or "")) if t in qterms][:4]
            if shared:
                reasons.append("Matches project text: " + ", ".join(shared))
            out.append(RecommendedPaper(paper.id, round(float(final[i]), 6), tuple(reasons)))
        st["latency_ms_algorithm"] = int((time.perf_counter() - t0) * 1000)
        st["openalex_cost_usd"] = round(st["openalex_cost_usd"], 6)
        self.stats = st
        return out


def _norm_title(t: str) -> str:
    return " ".join(re.findall(r"[a-z0-9]+", t.lower()))


def _chunks(xs, n):
    return [xs[i : i + n] for i in range(0, len(xs), n)]


def _now():
    from datetime import UTC, datetime

    return datetime.now(UTC)
