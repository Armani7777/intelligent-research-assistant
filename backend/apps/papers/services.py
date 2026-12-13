"""Canonical paper store: exact-identifier deduplication and provenance-preserving upserts."""

import logging

from django.db import transaction

from .dto import PaperDTO
from .models import Authorship, Paper, PaperIdentifier, PaperSourceRecord

log = logging.getLogger(__name__)
# Order in which identifiers are trusted for matching.
MATCH_ORDER = ("openalex", "doi", "arxiv", "pmid")


def find_existing(identifiers: dict[str, str]) -> tuple[Paper | None, list[str]]:
    """Return the matching paper and any conflicting identifiers that point at a *different* paper."""
    rows = list(
        PaperIdentifier.objects.filter(scheme__in=identifiers.keys(), value__in=identifiers.values()).select_related(
            "paper"
        )
    )
    hits = {(r.scheme, r.value): r.paper for r in rows if identifiers.get(r.scheme) == r.value}
    papers = {p.id: p for p in hits.values()}
    if not papers:
        return None, []
    for scheme in MATCH_ORDER:
        if (scheme, identifiers.get(scheme)) in hits:
            chosen = hits[(scheme, identifiers[scheme])]
            break
    conflicts = [f"{s}:{v}" for (s, v), p in hits.items() if p.id != chosen.id]
    return chosen, conflicts


@transaction.atomic
def upsert_paper(dto: PaperDTO) -> tuple[Paper, bool]:
    """Insert or enrich a paper. Returns (paper, created). Existing non-empty fields are never overwritten,
    except citation counts, which are refreshed from the provider that reports them."""
    paper, conflicts = find_existing(dto.identifiers)
    created = paper is None
    if conflicts:
        # Identifiers that belong to another paper stay with it; we do not silently merge two papers.
        log.warning("identifier conflict for %s %s: %s", dto.provider, dto.external_id, conflicts)
    if created:
        paper = Paper.objects.create(
            title=dto.title,
            abstract=dto.abstract,
            publication_year=dto.publication_year,
            publication_date=dto.publication_date,
            type=dto.type,
            venue=dto.venue,
            language=dto.language,
            is_oa=dto.is_oa,
            oa_url=dto.oa_url,
            cited_by_count=dto.cited_by_count,
            authors_total=dto.authors_total if dto.authors_total is not None else len(dto.authors),
        )
        Authorship.objects.bulk_create(
            [
                Authorship(paper=paper, position=i, name=a.name[:300], openalex_author_id=a.openalex_id, orcid=a.orcid)
                for i, a in enumerate(dto.authors)
            ]
        )
    else:
        changed = []
        for f in ("abstract", "publication_year", "publication_date", "type", "venue", "language", "oa_url"):
            if not getattr(paper, f) and getattr(dto, f):
                setattr(paper, f, getattr(dto, f))
                changed.append(f)
        if paper.is_oa is None and dto.is_oa is not None:
            paper.is_oa, changed = dto.is_oa, [*changed, "is_oa"]
        if dto.cited_by_count is not None and dto.cited_by_count != paper.cited_by_count:
            paper.cited_by_count, changed = dto.cited_by_count, [*changed, "cited_by_count"]
        if changed:
            paper.save(update_fields=[*changed, "updated_at"])
        if not paper.authorships.exists() and dto.authors:
            Authorship.objects.bulk_create(
                [Authorship(paper=paper, position=i, name=a.name[:300]) for i, a in enumerate(dto.authors)]
            )
    conflicting = {c.split(":", 1)[0] for c in conflicts}
    for scheme, value in dto.identifiers.items():
        if scheme not in conflicting:
            PaperIdentifier.objects.get_or_create(scheme=scheme, value=value, defaults={"paper": paper})
    PaperSourceRecord.objects.update_or_create(
        provider=dto.provider,
        external_id=dto.external_id,
        defaults={"paper": paper, "raw": dto.raw, "licence": dto.licence, "retrieved_at": dto.retrieved_at},
    )
    return paper, created
