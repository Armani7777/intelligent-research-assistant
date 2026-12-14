"""Documents: compare-and-set saves, snapshots, citation index, bibliography and export."""

from datetime import timedelta

from django.db import transaction
from django.db.models import F
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from apps.accounts.models import Workspace
from apps.library.models import LibraryItem
from apps.projects.models import Project

from . import citations as cite
from . import content as cnt
from .models import CitationMetadata, Document, DocumentCitation, Snapshot

AUTO_SNAPSHOT_EVERY = timedelta(minutes=10)
MAX_AUTO_SNAPSHOTS = 50


class RevisionConflict(Exception):
    def __init__(self, current: int):
        self.current = current


def _invalid(field: str, msg: str, code: str = "validation_error"):
    err = ValidationError({field: [msg]})
    err.envelope_code = code
    return err


def documents_for(ws: Workspace):
    return Document.objects.filter(workspace=ws).select_related("project")


def get_document(ws: Workspace, did) -> Document:
    return get_object_or_404(documents_for(ws), pk=did)


def get_snapshot(ws: Workspace, sid) -> Snapshot:
    return get_object_or_404(Snapshot.objects.filter(document__workspace=ws).select_related("document"), pk=sid)


def check_content(ws: Workspace, raw, doc: Document | None = None) -> cnt.Checked:
    try:
        checked = cnt.validate(raw)
    except cnt.ContentError as e:
        raise _invalid("content", str(e)) from None
    if checked.item_refs:
        known = {
            str(i)
            for i in LibraryItem.objects.filter(workspace=ws, pk__in=checked.item_refs).values_list("pk", flat=True)
        }
        # Sources deleted after being cited stay allowed in this document (shown as missing), new unknown ids not.
        before = (
            set(map(str, DocumentCitation.objects.filter(document=doc).values_list("item_ref", flat=True)))
            if doc
            else set()
        )
        unknown = sorted(set(checked.item_refs) - known - before)
        if unknown:
            raise _invalid("content", f"Unknown library item {unknown[0]}.")
    return checked


def _index_citations(doc: Document, checked: cnt.Checked) -> None:
    present = set(
        map(
            str,
            LibraryItem.objects.filter(workspace=doc.workspace_id, pk__in=list(checked.item_refs)).values_list(
                "pk", flat=True
            ),
        )
    )
    DocumentCitation.objects.filter(document=doc).exclude(item_ref__in=list(checked.item_refs)).delete()
    existing = {str(c.item_ref): c for c in DocumentCitation.objects.filter(document=doc)}
    for ref, n in checked.item_refs.items():
        if ref in existing:
            if existing[ref].count != n:
                DocumentCitation.objects.filter(pk=existing[ref].pk).update(count=n)
        else:
            DocumentCitation.objects.create(
                document=doc, item_id=ref if ref in present else None, item_ref=ref, count=n
            )
    # Document/source linkage: a cited item belongs to the document's project (D-033).
    if present:
        doc.project.library_items.add(*LibraryItem.objects.filter(workspace=doc.workspace_id, pk__in=present))


def create_document(ws: Workspace, project: Project, title: str, style: str) -> Document:
    if project.status == Project.Status.ARCHIVED:
        raise _invalid("project", "This project is archived. Restore it to add documents.", "project_archived")
    return Document.objects.create(workspace=ws, project=project, title=title, citation_style=style)


def _snapshot(doc: Document, kind: str, label: str = "") -> Snapshot:
    s = Snapshot.objects.create(
        document=doc,
        revision=doc.revision,
        kind=kind,
        label=label,
        title=doc.title,
        content=doc.content,
        word_count=doc.word_count,
    )
    if kind == Snapshot.Kind.AUTO:
        old = Snapshot.objects.filter(document=doc, kind=Snapshot.Kind.AUTO).order_by("-created_at")[
            MAX_AUTO_SNAPSHOTS:
        ]
        Snapshot.objects.filter(pk__in=[o.pk for o in old]).delete()
    return s


@transaction.atomic
def save(ws: Workspace, doc: Document, base_revision: int, data: dict, *, conflict_snapshot: bool = False) -> Document:
    fields: dict = {}
    checked = None
    if "content" in data:
        checked = check_content(ws, data["content"], doc)
        fields.update(content=checked.doc, word_count=checked.word_count, citation_count=len(checked.citation_ids))
    if "title" in data:
        fields["title"] = data["title"]
    if "citation_style" in data:
        fields["citation_style"] = data["citation_style"]
    locked = Document.objects.select_for_update().get(pk=doc.pk)
    if locked.revision != base_revision:
        raise RevisionConflict(locked.revision)
    Document.objects.filter(pk=doc.pk, revision=base_revision).update(
        **fields, revision=F("revision") + 1, updated_at=timezone.now()
    )
    doc = documents_for(ws).get(pk=doc.pk)
    if checked is not None:
        _index_citations(doc, checked)
    last = Snapshot.objects.filter(document=doc).order_by("-created_at").values_list("created_at", flat=True).first()
    if "content" in data and (last is None or timezone.now() - last >= AUTO_SNAPSHOT_EVERY):
        _snapshot(doc, Snapshot.Kind.AUTO)
    return doc


@transaction.atomic
def keep_mine_snapshot(doc: Document) -> None:
    """Before a 'keep mine' overwrite, keep the other version so nothing is lost."""
    _snapshot(Document.objects.get(pk=doc.pk), Snapshot.Kind.CONFLICT, "Version replaced after an edit conflict")


def manual_snapshot(doc: Document, label: str) -> Snapshot:
    return _snapshot(doc, Snapshot.Kind.MANUAL, label)


@transaction.atomic
def restore(ws: Workspace, snap: Snapshot, base_revision: int) -> Document:
    doc = Document.objects.select_for_update().get(pk=snap.document_id)
    if doc.revision != base_revision:
        raise RevisionConflict(doc.revision)
    _snapshot(doc, Snapshot.Kind.BEFORE_RESTORE, f"Before restoring revision {snap.revision}")
    # Re-validate: items cited in the snapshot may have been deleted since; those become missing citations.
    try:
        checked = cnt.validate(snap.content)
    except cnt.ContentError as e:
        raise _invalid("content", str(e)) from None
    Document.objects.filter(pk=doc.pk).update(
        title=snap.title,
        content=checked.doc,
        word_count=checked.word_count,
        citation_count=len(checked.citation_ids),
        revision=F("revision") + 1,
        updated_at=timezone.now(),
    )
    doc = documents_for(ws).get(pk=doc.pk)
    _index_citations(doc, checked)
    return doc


# ---------------------------------------------------------------- citations


def citation_nodes(doc_content: dict) -> list[dict]:
    out = []

    def walk(n):
        if n.get("type") == "citation":
            out.append(n["attrs"])
        for c in n.get("content", []) or []:
            walk(c)

    walk(doc_content)
    return out


def _items_with_fields(ws: Workspace, ids) -> dict:
    qs = (
        LibraryItem.objects.filter(workspace=ws, pk__in=list(ids))
        .select_related("paper", "citation_metadata")
        .prefetch_related("paper__authorships", "paper__identifiers")
    )
    return {str(it.pk): cite.effective(it)[0] for it in qs}


def bibliography(ws: Workspace, doc: Document, style: str) -> dict:
    nodes = citation_nodes(doc.content)
    ids = {it["item_id"] for n in nodes for it in n["items"]}
    items = _items_with_fields(ws, ids)
    rendered = cite.render(style, nodes, items) if nodes else {"citations": [], "entries": []}
    missing = sorted(ids - set(items))
    return {
        "style": style,
        "style_title": cite.style_title(style),
        "engine": cite.ENGINE,
        **rendered,
        "missing_item_ids": missing,
    }


def citation_metadata(item: LibraryItem) -> dict:
    eff, overrides, source = cite.effective(item)
    return {"effective": eff, "overrides": overrides, "source": source}


def set_citation_metadata(item: LibraryItem, overrides: dict) -> dict:
    if overrides:
        CitationMetadata.objects.update_or_create(item=item, defaults={"overrides": overrides})
    else:
        CitationMetadata.objects.filter(item=item).delete()
    item = LibraryItem.objects.select_related("paper", "citation_metadata").get(pk=item.pk)
    return citation_metadata(item)


# ---------------------------------------------------------------- export


def export(ws: Workspace, doc: Document, fmt: str, style: str) -> str:
    import html as _html

    import nh3

    bib = bibliography(ws, doc, style)
    cites = {c["id"]: c["text"] for c in bib["citations"]}
    if fmt == "markdown":
        body = cnt.to_markdown(doc.content, cites)
        refs = "\n\n".join(cnt._md_escape(e["text"]) for e in bib["entries"])
        out = f"# {cnt._md_escape(doc.title)}\n\n{body}\n"
        if refs:
            out += f"\n## References\n\n{refs}\n"
        return out
    body = cnt.to_html_body(doc.content, cites)
    if bib["entries"]:
        body += "\n<h2>References</h2>\n" + "\n".join(
            f'<p class="ref">{e["html"] or _html.escape(e["text"])}</p>' for e in bib["entries"]
        )
    safe = nh3.clean(
        body,
        tags={
            "p",
            "h2",
            "h3",
            "h4",
            "strong",
            "em",
            "s",
            "code",
            "pre",
            "blockquote",
            "ul",
            "ol",
            "li",
            "br",
            "hr",
            "a",
            "span",
            "i",
            "b",
            "sup",
            "sub",
        },
        attributes={"a": {"href"}, "ol": {"start"}, "span": {"class"}, "p": {"class"}},
        url_schemes={"http", "https", "mailto"},
        link_rel="noopener noreferrer",
    )
    title = _html.escape(doc.title)
    return (
        '<!DOCTYPE html>\n<html lang="en">\n<head>\n<meta charset="utf-8">\n'
        "<meta http-equiv=\"Content-Security-Policy\" content=\"default-src 'none'; style-src 'unsafe-inline'\">\n"
        f"<title>{title}</title>\n"
        "<style>body{max-width:42rem;margin:2rem auto;padding:0 1rem;font:16px/1.7 Georgia,serif;color:#1a1a1a}"
        "h1,h2,h3,h4{line-height:1.3}.ref{padding-left:2em;text-indent:-2em}"
        "blockquote{border-left:3px solid #ccc;margin-left:0;padding-left:1em;color:#444}</style>\n"
        f"</head>\n<body>\n<h1>{title}</h1>\n{safe}\n</body>\n</html>\n"
    )
