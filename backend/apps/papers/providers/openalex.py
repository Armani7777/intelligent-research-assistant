"""OpenAlex works search adapter.

Verified terms (2026-12-13, docs/COMPETITORS.md): data CC0; free key = $1/day, no key = $0.10/day;
search costs $0.001 per call, singleton lookups are free. We meter spend from `meta.cost_usd` and stop
*before* a call that would exceed the configured daily cap.
"""

import hashlib
import json
import logging
import time
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal

import httpx
from django.conf import settings
from django.db import transaction
from django.db.models import F

from ..dto import AuthorDTO, PaperDTO, SearchPage
from ..identifiers import arxiv_from_doi, normalize_arxiv, normalize_doi, normalize_openalex
from ..models import ProviderCacheEntry, ProviderUsage
from .base import BudgetExhausted, ProviderError, ProviderRateLimited

log = logging.getLogger(__name__)
PROVIDER = "openalex"
LICENCE = "OpenAlex CC0 1.0"
BASE_URL = "https://api.openalex.org"
SEARCH_COST_ESTIMATE = Decimal("0.001")
SELECT = (
    "id,doi,title,display_name,publication_year,publication_date,type,cited_by_count,open_access,"
    "primary_location,best_oa_location,ids,language,authorships,abstract_inverted_index,relevance_score"
)
SORTS = {"relevance": "relevance_score:desc", "date": "publication_date:desc", "citations": "cited_by_count:desc"}


def daily_limit() -> Decimal:
    configured = getattr(settings, "OPENALEX_DAILY_BUDGET_USD", None)
    if configured:
        return Decimal(str(configured))
    return Decimal("1.00") if settings.OPENALEX_API_KEY else Decimal("0.10")


def budget_status() -> dict:
    today = datetime.now(UTC).date()
    usage = ProviderUsage.objects.filter(provider=PROVIDER, day=today).first()
    spent = usage.cost_usd if usage else Decimal(0)
    resets = datetime.combine(today + timedelta(days=1), datetime.min.time(), tzinfo=UTC)
    return {
        "provider": PROVIDER,
        "spent_today_usd": float(spent),
        "limit_usd": float(daily_limit()),
        "resets_at": resets.isoformat().replace("+00:00", "Z"),
        "keyed": bool(settings.OPENALEX_API_KEY),
    }


def _record_spend(cost: Decimal, day: date) -> None:
    with transaction.atomic():
        obj, _ = ProviderUsage.objects.get_or_create(provider=PROVIDER, day=day)
        ProviderUsage.objects.filter(pk=obj.pk).update(cost_usd=F("cost_usd") + cost, requests=F("requests") + 1)


def _abstract(inv: dict | None) -> str:
    if not inv:
        return ""
    pos = sorted((p, w) for w, ps in inv.items() for p in ps)
    return " ".join(w for _, w in pos)


def _date(v: str | None) -> date | None:
    try:
        return date.fromisoformat(v) if v else None
    except ValueError:
        return None


def to_dto(w: dict, retrieved_at: datetime) -> PaperDTO | None:
    """Map one OpenAlex work to a PaperDTO. Returns None for records without id or title."""
    oid = normalize_openalex(w.get("id"))
    title = (w.get("title") or w.get("display_name") or "").strip()
    if not oid or not title:
        return None
    ids = w.get("ids") or {}
    doi = normalize_doi(w.get("doi") or ids.get("doi"))
    arxiv = normalize_arxiv(ids.get("arxiv")) or arxiv_from_doi(doi)
    identifiers = {"openalex": oid}
    if doi:
        identifiers["doi"] = doi
    if arxiv:
        identifiers["arxiv"] = arxiv
    if ids.get("pmid"):
        identifiers["pmid"] = str(ids["pmid"]).rsplit("/", 1)[-1]
    oa = w.get("open_access") or {}
    loc = w.get("primary_location") or {}
    best = w.get("best_oa_location") or {}
    authors = tuple(
        AuthorDTO(
            name=(a.get("author") or {}).get("display_name") or a.get("raw_author_name") or "Unknown",
            openalex_id=((a.get("author") or {}).get("id") or "").rsplit("/", 1)[-1],
            orcid=((a.get("author") or {}).get("orcid") or "") or "",
        )
        for a in (w.get("authorships") or [])
    )
    return PaperDTO(
        provider=PROVIDER,
        external_id=oid,
        title=title,
        retrieved_at=retrieved_at,
        licence=LICENCE,
        raw=w,
        abstract=_abstract(w.get("abstract_inverted_index")),
        authors=authors,
        authors_total=len(authors),
        publication_year=w.get("publication_year"),
        publication_date=_date(w.get("publication_date")),
        type=w.get("type") or "",
        venue=((loc.get("source") or {}).get("display_name") or "")[:500],
        language=w.get("language") or "",
        is_oa=oa.get("is_oa"),
        oa_url=(best.get("pdf_url") or best.get("landing_page_url") or oa.get("oa_url") or "")[:1000],
        cited_by_count=w.get("cited_by_count"),
        identifiers=identifiers,
    )


def build_params(q: str, *, year_from=None, year_to=None, type_=None, oa=None, sort="relevance", page=1, per_page=25):
    filters = []
    if year_from and year_to:
        filters.append(f"publication_year:{int(year_from)}-{int(year_to)}")
    elif year_from:
        filters.append(f"publication_year:>{int(year_from) - 1}")
    elif year_to:
        filters.append(f"publication_year:<{int(year_to) + 1}")
    if type_:
        filters.append(f"type:{type_}")
    if oa:
        filters.append("is_oa:true")
    params = {"search": q, "page": page, "per_page": per_page, "select": SELECT, "sort": SORTS[sort]}
    if filters:
        params["filter"] = ",".join(filters)
    return params


class OpenAlexClient:
    def __init__(self, transport: httpx.BaseTransport | None = None, sleep=time.sleep):
        self._client = httpx.Client(
            base_url=settings.OPENALEX_BASE_URL or BASE_URL,
            timeout=httpx.Timeout(10.0, connect=5.0),
            transport=transport,
            headers={"User-Agent": "IRA-research-assistant/0.3 (local pilot)"},
            follow_redirects=False,
        )
        self._sleep = sleep

    def search(self, q: str, **opts) -> SearchPage:
        payload, fetched_at, cost, cached = self._cached_list(build_params(q, **opts))
        return self._page(payload, fetched_at, cost=cost, cached=cached)

    def list_works(
        self, filter_: str, *, per_page: int = 50, sort: str = "cited_by_count:desc", extra_select: str = ""
    ):
        """A filtered /works list (e.g. `cites:W1`, `cited_by:W1`, `doi:10.x`), metered and cached like search.
        Returns (payload, fetched_at, cost_usd, cached)."""
        select = SELECT + ("," + extra_select if extra_select else "")
        params = {"filter": filter_, "per_page": per_page, "page": 1, "select": select}
        if sort:
            params["sort"] = sort
        return self._cached_list(params)

    def _cached_list(self, params: dict):
        key = hashlib.sha256(json.dumps(params, sort_keys=True).encode()).hexdigest()
        ttl = timedelta(hours=settings.OPENALEX_CACHE_HOURS)
        now = datetime.now(UTC)
        hit = ProviderCacheEntry.objects.filter(key=key, fetched_at__gte=now - ttl).first()
        if hit:
            return hit.payload, hit.fetched_at, 0.0, True

        status = budget_status()
        if Decimal(str(status["spent_today_usd"])) + SEARCH_COST_ESTIMATE > daily_limit():
            raise BudgetExhausted("Today's OpenAlex budget is used up. It resets at 00:00 UTC.")
        send = {**params, "api_key": settings.OPENALEX_API_KEY} if settings.OPENALEX_API_KEY else params
        payload = self._get_with_retries("/works", send)
        cost = Decimal(str((payload.get("meta") or {}).get("cost_usd", SEARCH_COST_ESTIMATE)))
        _record_spend(cost, now.date())
        ProviderCacheEntry.objects.update_or_create(
            key=key, defaults={"provider": PROVIDER, "payload": payload, "fetched_at": now}
        )
        return payload, now, float(cost), False

    def _get_with_retries(self, path: str, params: dict, attempts: int = 3) -> dict:
        for attempt in range(attempts):
            try:
                r = self._client.get(path, params=params)
            except httpx.HTTPError as e:
                log.warning("openalex network error: %s", type(e).__name__)
                if attempt == attempts - 1:
                    raise ProviderError() from e
                self._sleep(0.5 * 2**attempt)
                continue
            if r.status_code == 429:
                if attempt == attempts - 1:
                    raise ProviderRateLimited("OpenAlex is rate-limiting requests. Try again in a minute.")
                self._sleep(min(float(r.headers.get("Retry-After", 1)), 5.0))
                continue
            if r.status_code >= 500:
                if attempt == attempts - 1:
                    raise ProviderError()
                self._sleep(0.5 * 2**attempt)
                continue
            if r.status_code != 200:
                log.warning("openalex returned %s", r.status_code)
                raise ProviderError(f"OpenAlex rejected the request ({r.status_code}).")
            try:
                data = r.json()
            except ValueError as e:
                raise ProviderError("OpenAlex returned a malformed response.") from e
            if not isinstance(data, dict) or not isinstance(data.get("results"), list):
                raise ProviderError("OpenAlex returned a malformed response.")
            return data
        raise ProviderError()  # pragma: no cover

    @staticmethod
    def _page(payload: dict, fetched_at: datetime, *, cost: float, cached: bool) -> SearchPage:
        records = tuple(d for d in (to_dto(w, fetched_at) for w in payload["results"]) if d)
        return SearchPage(records=records, total=(payload.get("meta") or {}).get("count"), cost_usd=cost, cached=cached)
