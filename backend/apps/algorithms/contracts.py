"""Versioned, typed contracts between the product and any retrieval/recommendation algorithm.

Implementations receive plain ids and strings, never request objects, so they can be run offline (Algorithm Lab,
thesis comparisons) exactly as the product runs them.
"""

from dataclasses import dataclass, field
from typing import Protocol
from uuid import UUID

CONTRACT_VERSION = 1


@dataclass(frozen=True)
class PassageQuery:
    workspace_id: UUID
    q: str
    k: int = 10
    project_id: UUID | None = None
    library_item_id: UUID | None = None


@dataclass(frozen=True)
class Passage:
    library_item_id: UUID
    paper_id: UUID
    paper_title: str
    source: str  # "pdf" | "abstract"
    text: str
    score: float
    chunk_id: int | None = None
    file_id: UUID | None = None
    page: int | None = None
    char_start: int | None = None
    char_end: int | None = None


@dataclass(frozen=True)
class RecommendationRequest:
    workspace_id: UUID
    seed_paper_ids: tuple[UUID, ...]
    k: int = 20
    # Optional project text (title, question, description). Algorithms that do not use it ignore it.
    manuscript: str = ""


@dataclass(frozen=True)
class RecommendedPaper:
    paper_id: UUID
    score: float
    reasons: tuple[str, ...] = field(default_factory=tuple)


class PassageRetriever(Protocol):
    def retrieve(self, query: PassageQuery) -> tuple[list[Passage], int]: ...


class Recommender(Protocol):
    def recommend(self, request: RecommendationRequest) -> list[RecommendedPaper]: ...
