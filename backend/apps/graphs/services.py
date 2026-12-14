from django.shortcuts import get_object_or_404
from rest_framework.exceptions import ValidationError

from apps.accounts.models import Workspace
from apps.library.models import LibraryItem
from apps.papers.identifiers import normalize_openalex
from apps.papers.providers.openalex import LICENCE, PROVIDER, OpenAlexClient, to_dto
from apps.papers.services import upsert_paper

from .models import CitationEdge, SavedGraph


def invalid(field, msg, code="validation_error"):
    e = ValidationError({field: [msg]})
    e.envelope_code = code
    return e


def _seed_filter(item: LibraryItem) -> str:
    p = item.paper
    if p.owner_workspace_id:
        raise invalid(
            "seed_item_id",
            "Imported private records are never sent to OpenAlex. Pick a paper found through search.",
            "seed_not_resolvable",
        )
    ids = {i.scheme: i.value for i in p.identifiers.all()}
    # DOI first: it is stable, while OpenAlex ids can be merged into others.
    if ids.get("doi"):
        return f"doi:{ids['doi']}"
    if ids.get("openalex"):
        return f"openalex:{ids['openalex']}"
    raise invalid(
        "seed_item_id",
        "This paper has no OpenAlex id or DOI, so its citations can't be looked up.",
        "seed_not_resolvable",
    )


def build(ws: Workspace, item: LibraryItem, direction: str, limit: int, client: OpenAlexClient | None = None) -> dict:
    client = client or OpenAlexClient()
    cost, cached_all, latest = 0.0, True, None

    def call(f, n):
        nonlocal cost, cached_all, latest
        payload, at, c, cached = client.list_works(f, per_page=n, extra_select="referenced_works")
        cost += c
        cached_all = cached_all and cached
        latest = max(latest, at) if latest else at
        return payload, at

    seed_payload, seed_at = call(_seed_filter(item), 1)
    if not seed_payload["results"]:
        raise invalid("seed_item_id", "OpenAlex does not know this paper.", "seed_not_resolvable")
    seed_w = seed_payload["results"][0]
    wid = normalize_openalex(seed_w["id"])
    groups = [("seed", [seed_w], seed_at)]
    totals = {"references": None, "citations": None}
    if direction in ("both", "references"):
        pl, at = call(f"cited_by:{wid}", limit)
        groups.append(("reference", pl["results"], at))
        totals["references"] = (pl.get("meta") or {}).get("count")
    if direction in ("both", "citations"):
        pl, at = call(f"cites:{wid}", limit)
        groups.append(("citation", pl["results"], at))
        totals["citations"] = (pl.get("meta") or {}).get("count")

    # The seed is always the paper the user picked, even if the provider's id is already
    # attached to another local record (a dedupe conflict): the map must centre on their choice.
    by_w: dict[str, tuple] = {wid: (item.paper, "seed", seed_w)}  # openalex id -> (paper, relation, work)
    for relation, works, at in groups:
        for w in works:
            dto = to_dto(w, at)
            if not dto:
                continue
            oid = dto.identifiers["openalex"]
            if oid in by_w:
                continue
            paper, _ = upsert_paper(dto)
            by_w[oid] = (paper, relation, w)
    seed_paper = item.paper

    pairs = set()
    for oid, (paper, relation, w) in by_w.items():
        for ref in w.get("referenced_works") or []:
            r = normalize_openalex(ref)
            if r in by_w and r != oid:
                pairs.add((paper.pk, by_w[r][0].pk))
        if relation == "reference":
            pairs.add((seed_paper.pk, paper.pk))
        elif relation == "citation":
            pairs.add((paper.pk, seed_paper.pk))
    CitationEdge.objects.bulk_create(
        [CitationEdge(citing_id=a, cited_id=b, provider=PROVIDER, retrieved_at=latest) for a, b in pairs],
        ignore_conflicts=True,
    )
    nodes = [(p, rel) for p, rel, _ in by_w.values()]
    return {
        "seed": seed_paper.pk,
        **_render(ws, nodes),
        "provenance": {
            "provider": PROVIDER,
            "licence": LICENCE,
            "retrieved_at": latest,
            "cached": cached_all,
            "cost_usd": round(cost, 6),
            "references_total": totals["references"],
            "citations_total": totals["citations"],
        },
        "truncated": {
            "references": bool(totals["references"] and totals["references"] > limit),
            "citations": bool(totals["citations"] and totals["citations"] > limit),
        },
    }


def _render(ws: Workspace, nodes: list) -> dict:
    """nodes: [(Paper, relation)]. Edges come from stored CitationEdge rows among these papers."""
    from apps.papers.models import Paper

    ids = [p.pk for p, _ in nodes]
    papers = {p.pk: p for p in Paper.objects.filter(pk__in=ids).prefetch_related("authorships")}
    lib = dict(LibraryItem.objects.filter(workspace=ws, paper_id__in=ids).values_list("paper_id", "id"))
    out_nodes = []
    for pid, rel in ((p.pk, r) for p, r in nodes):
        p = papers.get(pid)
        if not p:
            continue
        out_nodes.append(
            {
                "paper_id": p.pk,
                "title": p.title,
                "authors": [a.name for a in p.authorships.all()][:3],
                "authors_total": p.authors_total,
                "year": p.publication_year,
                "venue": p.venue,
                "cited_by_count": p.cited_by_count,
                "relation": rel,
                "library_item_id": lib.get(p.pk),
            }
        )
    edges = (
        CitationEdge.objects.filter(citing_id__in=ids, cited_id__in=ids).values_list("citing_id", "cited_id").distinct()
    )
    return {"nodes": out_nodes, "edges": [{"source": a, "target": b, "kind": "cites"} for a, b in edges]}


def graphs_for(ws: Workspace):
    return SavedGraph.objects.filter(workspace=ws).select_related("project")


def get_graph(ws: Workspace, gid) -> SavedGraph:
    return get_object_or_404(graphs_for(ws), pk=gid)


def save_graph(ws, project, data: dict, item: LibraryItem) -> SavedGraph:
    from apps.library.services import visible_papers
    from apps.projects.models import Project

    if project.status == Project.Status.ARCHIVED:
        raise invalid("project", "This project is archived.", "project_archived")
    ids = {n["paper_id"] for n in data["nodes"]}
    if visible_papers(ws).filter(pk__in=ids).count() != len(ids):
        raise invalid("nodes", "Unknown paper in this graph.")
    return SavedGraph.objects.create(
        workspace=ws,
        project=project,
        title=data["title"],
        seed_item=item,
        seed_paper=item.paper,
        direction=data["direction"],
        limit=data["limit"],
        node_ids=[{"paper_id": str(n["paper_id"]), "relation": n["relation"]} for n in data["nodes"]],
    )


def render_saved(ws: Workspace, g: SavedGraph) -> dict:
    from apps.papers.models import Paper

    rel = {n["paper_id"]: n["relation"] for n in g.node_ids}
    papers = Paper.objects.filter(pk__in=list(rel))
    return _render(ws, [(p, rel[str(p.pk)]) for p in papers])
