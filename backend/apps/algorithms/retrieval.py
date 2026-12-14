"""Lexical passage retrieval over the caller's own library: PDF chunks and abstracts. Not BM25."""

from django.contrib.postgres.search import SearchQuery, SearchRank
from django.db.models import F, Q

from apps.files.models import Chunk
from apps.library.models import LibraryItem

from .contracts import Passage, PassageQuery
from .registry import register


@register(
    "retrieval", "pg-fts-passages", 1, "PostgreSQL full-text search (ts_rank_cd) over your PDF passages and abstracts"
)
class PgFtsPassages:
    def retrieve(self, query: PassageQuery) -> tuple[list[Passage], int]:
        tsq = SearchQuery(query.q, search_type="websearch", config="english")
        items = LibraryItem.objects.filter(workspace_id=query.workspace_id)
        if query.project_id:
            items = items.filter(projects=query.project_id)
        if query.library_item_id:
            items = items.filter(pk=query.library_item_id)
        item_ids = list(items.values_list("id", flat=True))
        chunks = (
            Chunk.objects.filter(file__workspace_id=query.workspace_id, file__library_item_id__in=item_ids)
            .filter(search_vector=tsq)
            .annotate(rank=SearchRank(F("search_vector"), tsq, cover_density=True))
            .select_related("file__library_item__paper")
            .order_by("-rank", "id")
        )
        abstracts = (
            items.exclude(paper__abstract="")
            .filter(Q(paper__search_vector=tsq))
            .annotate(rank=SearchRank(F("paper__search_vector"), tsq, cover_density=True))
            .select_related("paper")
            .order_by("-rank", "id")
        )
        total = chunks.count() + abstracts.count()
        out = [
            Passage(
                library_item_id=c.file.library_item_id,
                paper_id=c.file.library_item.paper_id,
                paper_title=c.file.library_item.paper.title,
                source="pdf",
                text=c.text,
                score=round(float(c.rank), 6),
                chunk_id=c.id,
                file_id=c.file_id,
                page=c.page,
                char_start=c.char_start,
                char_end=c.char_end,
            )
            for c in chunks[: query.k]
        ] + [
            Passage(
                library_item_id=i.id,
                paper_id=i.paper_id,
                paper_title=i.paper.title,
                source="abstract",
                text=i.paper.abstract,
                score=round(float(i.rank), 6),
            )
            for i in abstracts[: query.k]
        ]
        # Deterministic: score desc, then PDF passages by chunk id, then abstracts by paper id.
        out.sort(key=lambda p: (-p.score, p.source != "pdf", p.chunk_id or 0, str(p.paper_id)))
        return out[: query.k], total
