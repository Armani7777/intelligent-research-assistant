"""Seed-based recommendation baselines over the local corpus. Deterministic; no learned model."""

import re
from collections import Counter

from django.contrib.postgres.search import SearchQuery, SearchRank
from django.db.models import F

from apps.library.models import LibraryItem
from apps.papers.models import Paper

from .contracts import RecommendationRequest, RecommendedPaper
from .registry import register

MAX_TERMS = 25
STOP = set(
    """about above after again against also among an and another any are as at be because been before being between
    both but by can could did do does doing during each either et few for from further had has have having here how
    however if in into is it its itself more most much must no nor not of off on once only or other our out over own
    paper papers per propose proposed present results same several should show shows so some such than that the their
    them then there these they this those through thus to too under until up upon use used using very via was we were
    what when where which while who whom why will with within without would yet approach method methods model models
    based new task tasks work study existing framework frameworks novel recent across large first various
    achieve achieves enable enables provide provides""".split()
)


def seed_terms(papers: list[Paper]) -> list[str]:
    c: Counter[str] = Counter()
    for p in papers:
        for w in re.findall(r"[a-z][a-z0-9\-]{3,}", p.title.lower()):
            c[w.strip("-")] += 2
        for w in re.findall(r"[a-z][a-z0-9\-]{3,}", p.abstract.lower()):
            c[w.strip("-")] += 1
    terms = [(w, n) for w, n in c.items() if w and w not in STOP and not w.isdigit()]
    # Most frequent first; alphabetical tie-break keeps the query deterministic.
    return [w for w, _ in sorted(terms, key=lambda t: (-t[1], t[0]))[:MAX_TERMS]]


def _query(terms: list[str]) -> SearchQuery:
    q = SearchQuery(terms[0], config="english")
    for t in terms[1:]:
        q |= SearchQuery(t, config="english")
    return q


def _candidates(req: RecommendationRequest, terms: list[str]):
    saved = LibraryItem.objects.filter(workspace_id=req.workspace_id).values("paper_id")
    return (
        Paper.objects.filter(corpora__isnull=False, owner_workspace__isnull=True)
        .exclude(id__in=saved)
        .exclude(id__in=req.seed_paper_ids)
        .filter(search_vector=_query(terms))
        .distinct()
    )


def _reasons(p: Paper, terms: list[str]) -> tuple[str, ...]:
    text = f"{p.title} {p.abstract}".lower()
    return tuple(t for t in terms if t in text)[:4]


def _seeds(req: RecommendationRequest) -> list[Paper]:
    return list(Paper.objects.filter(id__in=req.seed_paper_ids).order_by("id"))


@register(
    "recommendation",
    "lexical-seed",
    1,
    "Weighted seed terms (title x2, abstract) ranked by ts_rank over the local corpus",
)
class LexicalSeed:
    def recommend(self, req: RecommendationRequest) -> list[RecommendedPaper]:
        terms = seed_terms(_seeds(req))
        if not terms:
            return []
        q = _query(terms)
        rows = _candidates(req, terms).annotate(rank=SearchRank(F("search_vector"), q)).order_by("-rank", "id")[: req.k]
        return [RecommendedPaper(p.id, round(float(p.rank), 6), _reasons(p, terms)) for p in rows]


@register("recommendation", "recency", 1, "Swap-test alternative: candidates sharing a seed term, newest first")
class Recency:
    def recommend(self, req: RecommendationRequest) -> list[RecommendedPaper]:
        terms = seed_terms(_seeds(req))
        if not terms:
            return []
        rows = list(_candidates(req, terms).order_by(F("publication_date").desc(nulls_last=True), "id")[: req.k])
        n = len(rows)
        return [RecommendedPaper(p.id, round(1 - i / max(n, 1), 6), _reasons(p, terms)) for i, p in enumerate(rows)]
