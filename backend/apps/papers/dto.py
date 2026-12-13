"""Provider-independent paper record. Adapters produce these; they never touch ORM models."""

from dataclasses import dataclass, field
from datetime import date, datetime


@dataclass(frozen=True)
class AuthorDTO:
    name: str
    openalex_id: str = ""
    orcid: str = ""


@dataclass(frozen=True)
class PaperDTO:
    provider: str  # e.g. "openalex", "arxiv-corpus:may2026"
    external_id: str
    title: str
    retrieved_at: datetime
    licence: str
    raw: dict
    abstract: str = ""
    authors: tuple[AuthorDTO, ...] = ()
    authors_total: int | None = None
    publication_year: int | None = None
    publication_date: date | None = None
    type: str = ""
    venue: str = ""
    language: str = ""
    is_oa: bool | None = None
    oa_url: str = ""
    cited_by_count: int | None = None
    identifiers: dict[str, str] = field(default_factory=dict)  # scheme -> normalized value


@dataclass(frozen=True)
class SearchPage:
    records: tuple[PaperDTO, ...]
    total: int | None
    cost_usd: float
    cached: bool
