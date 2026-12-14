"""Library domain services. Every entry point takes the caller's workspace; ids from other workspaces 404."""

from django.db import IntegrityError, transaction
from django.db.models import Count, Q, QuerySet
from django.db.models.functions import Lower
from django.http import Http404
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from apps.accounts.models import Workspace
from apps.papers.models import Authorship, Paper
from apps.papers.services import find_existing
from apps.projects.models import Project

from . import formats
from .models import Collection, ImportBatch, LibraryItem, Note, Tag

ITEM_PREFETCH = (
    "paper__authorships",
    "paper__identifiers",
    "paper__corpora",
    "collections",
    "tags",
    "projects",
    "files",
)


# ---------------------------------------------------------------- lookups


def visible_papers(ws: Workspace) -> QuerySet[Paper]:
    return Paper.objects.filter(Q(owner_workspace__isnull=True) | Q(owner_workspace=ws))


def items_for(ws: Workspace) -> QuerySet[LibraryItem]:
    return LibraryItem.objects.filter(workspace=ws)


def get_item(ws: Workspace, item_id) -> LibraryItem:
    return get_object_or_404(items_for(ws), pk=item_id)


def get_collection(ws: Workspace, cid) -> Collection:
    return get_object_or_404(Collection.objects.filter(workspace=ws), pk=cid)


def get_tag(ws: Workspace, tid) -> Tag:
    return get_object_or_404(Tag.objects.filter(workspace=ws), pk=tid)


def get_project(ws: Workspace, pid) -> Project:
    return get_object_or_404(Project.objects.filter(workspace=ws), pk=pid)


def get_note(ws: Workspace, nid) -> Note:
    return get_object_or_404(Note.objects.filter(workspace=ws), pk=nid)


def _owned(model, ws: Workspace, ids) -> list:
    """Resolve a list of ids to the caller's rows; any foreign or unknown id makes the whole request 404."""
    ids = list(dict.fromkeys(str(i) for i in ids))
    rows = list(model.objects.filter(workspace=ws, pk__in=ids))
    if len(rows) != len(ids):
        raise Http404
    return rows


def library_ids_for_papers(ws: Workspace, paper_ids) -> dict:
    return dict(items_for(ws).filter(paper_id__in=list(paper_ids)).values_list("paper_id", "id"))


# ---------------------------------------------------------------- items


@transaction.atomic
def save_papers(ws: Workspace, paper_ids, *, project=None, collection=None, status=None) -> tuple[list, int]:
    ids = list(dict.fromkeys(str(i) for i in paper_ids))
    papers = list(visible_papers(ws).filter(pk__in=ids))
    if len(papers) != len(ids):
        raise Http404
    existing = {str(i.paper_id): i for i in items_for(ws).filter(paper_id__in=ids)}
    created = 0
    items = []
    for p in papers:
        item = existing.get(str(p.id))
        if item is None:
            item = LibraryItem.objects.create(workspace=ws, paper=p, status=status or LibraryItem.Status.TO_READ)
            created += 1
        items.append(item)
        if project is not None:
            item.projects.add(project)
        if collection is not None:
            item.collections.add(collection)
    return items, created


def filtered_items(ws: Workspace, *, q=None, status=None, collection=None, tag=None, project=None, sort="added"):
    qs = items_for(ws)
    if q:
        qs = qs.filter(
            Q(paper__title__icontains=q) | Q(paper__authorships__name__icontains=q) | Q(paper__venue__icontains=q)
        ).distinct()
    if status:
        qs = qs.filter(status=status)
    if collection == "none":
        qs = qs.filter(collections__isnull=True)
    elif collection:
        qs = qs.filter(collections=collection)
    if tag:
        qs = qs.filter(tags=tag)
    if project:
        qs = qs.filter(projects=project)
    order = {
        "added": ("-added_at", "id"),
        "title": (Lower("paper__title"), "id"),
        "year": ("-paper__publication_year", "-added_at", "id"),
    }[sort]
    return qs.order_by(*order).select_related("paper").prefetch_related(*ITEM_PREFETCH)


def _tags_by_name(ws: Workspace, names) -> list[Tag]:
    out = []
    for raw in names:
        name = " ".join(str(raw).split())[:60]
        if not name:
            continue
        tag = Tag.objects.filter(workspace=ws, name__iexact=name).first()
        if tag is None:
            try:
                with transaction.atomic():
                    tag = Tag.objects.create(workspace=ws, name=name)
            except IntegrityError:
                tag = Tag.objects.get(workspace=ws, name__iexact=name)
        out.append(tag)
    return out


@transaction.atomic
def update_item(ws: Workspace, item: LibraryItem, data: dict) -> LibraryItem:
    if "status" in data:
        item.status = data["status"]
        item.save(update_fields=["status", "updated_at"])
    if "tags" in data:
        item.tags.set(_tags_by_name(ws, data["tags"]))
    if "collection_ids" in data:
        item.collections.set(_owned(Collection, ws, data["collection_ids"]))
    if "project_ids" in data:
        item.projects.set(_owned(Project, ws, data["project_ids"]))
    LibraryItem.objects.filter(pk=item.pk).update(updated_at=timezone.now())
    return item


def delete_item(item: LibraryItem) -> None:
    paper = item.paper
    item.delete()
    # A private paper exists only for this library; remove it with the last reference.
    if paper.owner_workspace_id and not paper.library_items.exists():
        paper.delete()


BULK_ACTIONS = (
    "set_status",
    "add_tag",
    "remove_tag",
    "add_to_collection",
    "remove_from_collection",
    "add_to_project",
    "remove_from_project",
    "delete",
)


@transaction.atomic
def bulk(ws: Workspace, item_ids, action: str, value) -> int:
    items = _owned(LibraryItem, ws, item_ids)
    if action == "delete":
        for i in items:
            delete_item(i)
        return len(items)
    if action == "set_status":
        if value not in LibraryItem.Status.values:
            raise ValidationError({"value": ["Unknown status."]})
        LibraryItem.objects.filter(pk__in=[i.pk for i in items]).update(status=value, updated_at=timezone.now())
        return len(items)
    if action in ("add_tag", "remove_tag"):
        if action == "add_tag":
            (tag,) = _tags_by_name(ws, [value]) or [None]
            if tag is None:
                raise ValidationError({"value": ["Tag name is required."]})
        else:
            tag = get_tag(ws, value)
        for i in items:
            (i.tags.add if action == "add_tag" else i.tags.remove)(tag)
        return len(items)
    if action.endswith("collection"):
        target = get_collection(ws, value)
        rel = "collections"
    else:
        target = get_project(ws, value)
        rel = "projects"
    for i in items:
        getattr(getattr(i, rel), "add" if action.startswith("add") else "remove")(target)
    return len(items)


def summary(ws: Workspace) -> dict:
    qs = items_for(ws)
    by = dict(qs.values_list("status").annotate(n=Count("id")))
    return {
        "total": qs.count(),
        "by_status": {s: by.get(s, 0) for s in LibraryItem.Status.values},
        "notes": Note.objects.filter(workspace=ws).count(),
        "collections": Collection.objects.filter(workspace=ws).count(),
    }


# ---------------------------------------------------------------- collections


def _check_parent(ws: Workspace, collection: Collection | None, parent_id) -> Collection | None:
    if parent_id is None:
        return None
    parent = get_collection(ws, parent_id)
    node = parent
    while node is not None:
        if collection is not None and node.pk == collection.pk:
            raise ValidationError({"parent_id": ["A collection cannot be moved inside itself."]})
        node = node.parent
    return parent


def save_collection(ws: Workspace, collection: Collection | None, data: dict) -> Collection:
    name = " ".join(data.get("name", collection.name if collection else "").split())
    if not name:
        raise ValidationError({"name": ["This field may not be blank."]})
    parent = (
        _check_parent(ws, collection, data["parent_id"])
        if "parent_id" in data
        else (collection.parent if collection else None)
    )
    c = collection or Collection(workspace=ws)
    c.name, c.parent = name[:120], parent
    try:
        with transaction.atomic():
            c.save()
    except IntegrityError:
        raise ValidationError({"name": ["A collection with this name already exists here."]}) from None
    return c


def collections_with_counts(ws: Workspace):
    return Collection.objects.filter(workspace=ws).annotate(item_count=Count("items"))


def tags_with_counts(ws: Workspace):
    return Tag.objects.filter(workspace=ws).annotate(item_count=Count("items"))


# ---------------------------------------------------------------- notes


def notes_for(ws: Workspace, *, project=None, item=None):
    qs = Note.objects.filter(workspace=ws).select_related("library_item__paper", "project")
    if project:
        qs = qs.filter(project=project)
    if item:
        qs = qs.filter(library_item=item)
    return qs.order_by("-updated_at", "id")


def save_note(ws: Workspace, note: Note | None, data: dict) -> Note:
    n = note or Note(workspace=ws)
    if "title" in data:
        n.title = data["title"]
    if "body" in data:
        n.body = data["body"]
    if "project_id" in data:
        n.project = get_project(ws, data["project_id"]) if data["project_id"] else None
    if "library_item_id" in data:
        n.library_item = get_item(ws, data["library_item_id"]) if data["library_item_id"] else None
    n.save()
    return n


# ---------------------------------------------------------------- import


def _known_paper(ws: Workspace, e: dict) -> Paper | None:
    ids = {k: v for k, v in (("doi", e.get("doi")), ("arxiv", e.get("arxiv_id"))) if v}
    if ids:
        paper, _ = find_existing(ids)
        if paper is not None:
            return paper
        for scheme, value in ids.items():  # the owner's own private papers carry ids in JSON
            p = Paper.objects.filter(owner_workspace=ws, **{f"private_identifiers__{scheme}": value}).first()
            if p:
                return p
    return None


def preview_import(ws: Workspace, fmt: str, filename: str, text: str) -> ImportBatch:
    try:
        entries = formats.parse(fmt, text)
    except formats.ImportFormatError as exc:
        raise ValidationError({"content": [str(exc)]}) from None
    lib_titles = {}
    for pid, title, year in items_for(ws).values_list("paper_id", "paper__title", "paper__publication_year"):
        lib_titles[(formats.norm_title(title), year)] = pid
    lib_papers = set(items_for(ws).values_list("paper_id", flat=True))
    seen: dict = {}
    for idx, e in enumerate(entries):
        e["index"] = idx
        e["paper_id"] = None
        if e["error"]:
            e["status"] = "error"
            continue
        sig = [
            k
            for k in (("doi", e["doi"]), ("arxiv", e["arxiv_id"]), ("t", formats.norm_title(e["title"]), e["year"]))
            if k[1]
        ]
        if any(s in seen for s in sig):
            e["status"], e["duplicate_of"] = "duplicate_in_file", seen[next(s for s in sig if s in seen)]
            continue
        for s in sig:
            seen[s] = idx
        known = _known_paper(ws, e)
        if known is not None:
            e["paper_id"] = str(known.id)
        title_hit = lib_titles.get((formats.norm_title(e["title"]), e["year"]))
        if (known is not None and known.id in lib_papers) or (known is None and title_hit):
            e["status"] = "duplicate_in_library"
            e["paper_id"] = str(known.id if known else title_hit)
        else:
            e["status"] = "new"
    return ImportBatch.objects.create(workspace=ws, format=fmt, filename=filename[:255], entries=entries)


def counts(entries: list[dict]) -> dict:
    c = {"new": 0, "duplicate_in_library": 0, "duplicate_in_file": 0, "error": 0}
    for e in entries:
        c[e["status"]] += 1
    return c


@transaction.atomic
def commit_import(ws: Workspace, batch: ImportBatch, *, skip=(), project=None, collection=None) -> dict:
    if batch.state != ImportBatch.State.PREVIEW:
        raise ValidationError({"detail": ["This import was already committed."]})
    skip = set(skip)
    imported, linked, skipped = 0, 0, 0
    item_ids = []
    for e in batch.entries:
        if e["status"] != "new" or e["index"] in skip:
            skipped += 1
            continue
        paper = Paper.objects.filter(pk=e["paper_id"]).first() if e["paper_id"] else None
        if paper is None:
            paper = Paper.objects.create(
                owner_workspace=ws,
                title=e["title"],
                abstract=e["abstract"] or "",
                publication_year=e["year"],
                type=(e["type"] or "").lower(),
                venue=e["venue"] or "",
                oa_url=e["url"] if (e["url"] or "").startswith(("http://", "https://")) else "",
                authors_total=len(e["authors"]),
                private_identifiers={k: v for k, v in (("doi", e["doi"]), ("arxiv", e["arxiv_id"])) if v},
            )
            Authorship.objects.bulk_create(
                [Authorship(paper=paper, position=i, name=a) for i, a in enumerate(e["authors"])]
            )
            imported += 1
        else:
            linked += 1
        items, _ = save_papers(ws, [paper.id], project=project, collection=collection)
        item_ids.append(str(items[0].id))
    report = {"created_papers": imported, "linked_existing": linked, "skipped": skipped, "item_ids": item_ids}
    batch.state, batch.report, batch.committed_at = ImportBatch.State.COMMITTED, report, timezone.now()
    batch.save(update_fields=["state", "report", "committed_at"])
    return report


# ---------------------------------------------------------------- export


def export_records(items) -> list[dict]:
    out = []
    for it in items:
        p = it.paper
        ids = dict(p.private_identifiers) if p.owner_workspace_id else {i.scheme: i.value for i in p.identifiers.all()}
        out.append(
            {
                "title": p.title,
                "authors": [a.name for a in p.authorships.all()],
                "year": p.publication_year,
                "venue": p.venue,
                "doi": ids.get("doi"),
                "arxiv_id": ids.get("arxiv"),
                "type": p.type,
                "abstract": p.abstract,
                "url": p.oa_url,
                "status": it.status,
                "tags": [t.name for t in it.tags.all()],
            }
        )
    return out
