"""Search orchestration: provider search (OpenAlex) and local-corpus search (PostgreSQL FTS)."""

import time
from dataclasses import dataclass
from decimal import Decimal

from django.contrib.postgres.search import SearchQuery, SearchRank
from django.db.models import F, Q, QuerySet

from apps.accounts.models import Workspace

from .models import Paper, SearchRun
from .providers.base import ProviderError
from .providers.openalex import OpenAlexClient, budget_status
from .services import upsert_paper

LOCAL_ALGORITHM = "postgres-fts-ts_rank-v1"
OPENALEX_ALGORITHM = "openalex-relevance"


@dataclass
class SearchResult:
    papers: list[Paper]
    total: int | None
    source: str
    algorithm: str
    cached: bool
    cost_usd: float
    budget: dict | None
    run: SearchRun


def _local_queryset(q: str, *, year_from=None, year_to=None, oa=None, sort="relevance") -> QuerySet[Paper]:
    query = SearchQuery(q, search_type="websearch", config="english")
    qs = (
        Paper.objects.filter(corpora__isnull=False, owner_workspace__isnull=True).filter(search_vector=query).distinct()
    )
    if year_from:
        qs = qs.filter(publication_year__gte=year_from)
    if year_to:
        qs = qs.filter(publication_year__lte=year_to)
    if oa:
        qs = qs.filter(Q(is_oa=True))
    qs = qs.annotate(rank=SearchRank(F("search_vector"), query))
    order = {
        "relevance": ("-rank", "id"),
        "date": (F("publication_date").desc(nulls_last=True), "id"),
        "citations": (F("cited_by_count").desc(nulls_last=True), "id"),
    }[sort]
    return qs.order_by(*order)  # id as deterministic tie-break


def search(
    workspace: Workspace, q: str, *, source: str, page: int, per_page: int, client=None, **filters
) -> SearchResult:
    started = time.monotonic()
    run = SearchRun(workspace=workspace, query=q, source=source, filters={k: v for k, v in filters.items() if v})
    try:
        if source == "local":
            run.algorithm = LOCAL_ALGORITHM
            qs = _local_queryset(
                q,
                year_from=filters.get("year_from"),
                year_to=filters.get("year_to"),
                oa=filters.get("oa"),
                sort=filters.get("sort", "relevance"),
            )
            total = qs.count()
            papers = list(
                qs[(page - 1) * per_page : page * per_page].prefetch_related("authorships", "identifiers", "corpora")
            )
            result = SearchResult(papers, total, source, LOCAL_ALGORITHM, False, 0.0, None, run)
        else:
            run.algorithm = OPENALEX_ALGORITHM
            client = client or OpenAlexClient()
            pg = client.search(
                q,
                year_from=filters.get("year_from"),
                year_to=filters.get("year_to"),
                type_=filters.get("type"),
                oa=filters.get("oa"),
                sort=filters.get("sort", "relevance"),
                page=page,
                per_page=per_page,
            )
            ids = [upsert_paper(dto)[0].id for dto in pg.records]
            by_id = {
                p.id: p
                for p in Paper.objects.filter(id__in=ids).prefetch_related("authorships", "identifiers", "corpora")
            }
            papers = [by_id[i] for i in ids]  # keep provider order
            run.cached = pg.cached
            run.cost_usd = Decimal(str(pg.cost_usd))
            result = SearchResult(
                papers, pg.total, source, OPENALEX_ALGORITHM, pg.cached, pg.cost_usd, budget_status(), run
            )
        run.status = "ok"
        run.result_count = len(result.papers)
        run.total = result.total
        return result
    except ProviderError as e:
        run.status, run.error_code = "error", e.code
        raise
    finally:
        run.latency_ms = int((time.monotonic() - started) * 1000)
        if not run.algorithm:
            run.algorithm = OPENALEX_ALGORITHM
        run.save()
