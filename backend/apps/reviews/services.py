import csv
import io
from decimal import Decimal, InvalidOperation

from django.db import transaction
from django.db.models import Count, Q
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from apps.accounts.models import Workspace
from apps.files.models import PaperFile
from apps.library.formats import _csv_safe
from apps.library.models import LibraryItem
from apps.projects.models import Project

from .models import Cell, Column, Entry, Review


def invalid(field: str, msg: str, code: str = "validation_error"):
    err = ValidationError({field: [msg]})
    err.envelope_code = code
    return err


def reviews_for(ws: Workspace):
    return Review.objects.filter(workspace=ws).select_related("project")


def get_review(ws: Workspace, rid) -> Review:
    return get_object_or_404(reviews_for(ws), pk=rid)


def get_entry(ws: Workspace, eid) -> Entry:
    return get_object_or_404(Entry.objects.filter(review__workspace=ws).select_related("review"), pk=eid)


def get_column(ws: Workspace, cid) -> Column:
    return get_object_or_404(Column.objects.filter(review__workspace=ws).select_related("review"), pk=cid)


def counts(review: Review) -> dict:
    agg = review.entries.aggregate(
        total=Count("id"),
        **{d: Count("id", filter=Q(decision=d)) for d in Entry.Decision.values},
    )
    by_reason = dict(
        review.entries.filter(decision=Entry.Decision.EXCLUDED).values_list("reason").annotate(n=Count("id")).order_by()
    )
    return {**agg, "excluded_by_reason": by_reason}


def clean_reasons(reasons: list[str]) -> list[str]:
    out = []
    for r in reasons:
        r = " ".join(r.split())
        if r and r.lower() not in {x.lower() for x in out}:
            out.append(r)
    return out


def create_review(ws: Workspace, project: Project, data: dict) -> Review:
    if project.status == Project.Status.ARCHIVED:
        raise invalid("project", "This project is archived. Restore it to start a review.", "project_archived")
    if "exclusion_reasons" in data:
        data["exclusion_reasons"] = clean_reasons(data["exclusion_reasons"])
    return Review.objects.create(workspace=ws, project=project, **data)


def update_review(review: Review, data: dict) -> Review:
    if "exclusion_reasons" in data:
        new = clean_reasons(data["exclusion_reasons"])
        used = set(review.entries.filter(decision=Entry.Decision.EXCLUDED).values_list("reason", flat=True))
        missing = sorted(used - set(new))
        if missing:
            raise invalid(
                "exclusion_reasons",
                f'"{missing[0]}" is used by excluded papers. Re-screen them first.',
                "reason_in_use",
            )
        data["exclusion_reasons"] = new
    for k, v in data.items():
        setattr(review, k, v)
    review.save()
    return review


def add_entries(ws: Workspace, review: Review, item_ids: list | None, from_project: bool) -> dict:
    qs = LibraryItem.objects.filter(workspace=ws)
    if from_project:
        qs = qs.filter(projects=review.project)
    else:
        ids = list(dict.fromkeys(item_ids or []))
        qs = qs.filter(pk__in=ids)
        if qs.count() != len(ids):
            raise invalid("item_ids", "Unknown library item.")
    present = set(review.entries.values_list("item_id", flat=True))
    new = [Entry(review=review, item=i) for i in qs if i.pk not in present]
    Entry.objects.bulk_create(new)
    total = len(new) + len(present & set(qs.values_list("pk", flat=True)))
    review.save(update_fields=["updated_at"])
    return {"added": len(new), "skipped": total - len(new)}


def entries(review: Review, decision: str | None = None, q: str | None = None):
    qs = review.entries.select_related("item__paper").prefetch_related(
        "item__paper__authorships", "item__files", "cells__column"
    )
    if decision:
        qs = qs.filter(decision=decision)
    if q:
        qs = qs.filter(item__paper__title__icontains=q)
    return qs


def decide(entry: Entry, data: dict) -> Entry:
    review = entry.review
    decision = data.get("decision", entry.decision)
    reason = data.get("reason", entry.reason if decision == entry.decision else "")
    if decision == Entry.Decision.EXCLUDED:
        if not reason:
            raise invalid("reason", "Choose why this paper is excluded.")
        if reason not in review.exclusion_reasons:
            raise invalid("reason", "Use one of this review's exclusion reasons.")
    else:
        reason = ""
    if decision != entry.decision:
        entry.decided_at = None if decision == Entry.Decision.PENDING else timezone.now()
    entry.decision, entry.reason = decision, reason
    if "note" in data:
        entry.note = data["note"]
    entry.save()
    Review.objects.filter(pk=review.pk).update(updated_at=timezone.now())
    return entry


def _check_choices(kind: str, choices: list[str]) -> list[str]:
    choices = clean_reasons(choices or [])
    if kind == Column.Kind.CHOICE and not choices:
        raise invalid("choices", "A choice column needs at least one choice.")
    return choices if kind == Column.Kind.CHOICE else []


def add_column(review: Review, data: dict) -> Column:
    if review.columns.filter(name__iexact=data["name"]).exists():
        raise invalid("name", "A column with this name already exists.")
    pos = (review.columns.order_by("-position").values_list("position", flat=True).first() or 0) + 1
    return Column.objects.create(
        review=review,
        name=data["name"],
        kind=data["kind"],
        choices=_check_choices(data["kind"], data.get("choices")),
        position=pos,
    )


def update_column(col: Column, data: dict) -> Column:
    if "name" in data and col.review.columns.exclude(pk=col.pk).filter(name__iexact=data["name"]).exists():
        raise invalid("name", "A column with this name already exists.")
    kind = data.get("kind", col.kind)
    if kind != col.kind and col.cells.exclude(value="").exists():
        raise invalid("kind", "This column already has values. Its type can't change.", "column_in_use")
    choices = _check_choices(kind, data.get("choices", col.choices))
    if kind == Column.Kind.CHOICE:
        used = set(col.cells.exclude(value="").values_list("value", flat=True))
        if used - set(choices):
            raise invalid("choices", f'"{sorted(used - set(choices))[0]}" is in use.', "column_in_use")
    col.name = data.get("name", col.name)
    col.kind, col.choices = kind, choices
    if "position" in data:
        col.position = data["position"]
    col.save()
    return col


@transaction.atomic
def set_cell(entry: Entry, col: Column, value: str, evidence: dict | None) -> Cell | None:
    value = value.strip()
    if col.review_id != entry.review_id:
        raise invalid("column", "Column belongs to another review.")
    if value and col.kind == Column.Kind.NUMBER:
        try:
            Decimal(value.replace(",", "."))
        except InvalidOperation:
            raise invalid("value", "Enter a number.") from None
        value = value.replace(",", ".")
    if value and col.kind == Column.Kind.CHOICE and value not in col.choices:
        raise invalid("value", "Pick one of the column's choices.")
    f = None
    if evidence:
        f = PaperFile.objects.filter(
            pk=evidence["file_id"], library_item_id=entry.item_id, status=PaperFile.Status.READY
        ).first()
        if not f:
            raise invalid("evidence", "Evidence must come from a processed PDF of this paper.")
        if f.page_count and evidence["page"] > f.page_count:
            raise invalid("evidence", "That page does not exist in the PDF.")
    if not value and not evidence:
        Cell.objects.filter(entry=entry, column=col).delete()
        return None
    cell, _ = Cell.objects.update_or_create(
        entry=entry,
        column=col,
        defaults={
            "value": value,
            "evidence_file": f,
            "evidence_page": evidence["page"] if evidence else None,
            "evidence_quote": evidence["quote"].strip() if evidence else "",
        },
    )
    return cell


def export_csv(review: Review) -> str:
    cols = list(review.columns.all())
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\n")
    head = ["title", "authors", "year", "venue", "doi", "decision", "reason", "note"]
    for c in cols:
        head += [c.name, f"{c.name} — evidence"]
    w.writerow([_csv_safe(h) for h in head])
    for e in entries(review).prefetch_related("item__paper__identifiers"):
        p = e.item.paper
        ids = dict(p.private_identifiers) if p.owner_workspace_id else {i.scheme: i.value for i in p.identifiers.all()}
        row = [
            p.title,
            "; ".join(a.name for a in p.authorships.all()),
            p.publication_year or "",
            p.venue,
            ids.get("doi", ""),
            e.decision,
            e.reason,
            e.note,
        ]
        cells = {c.column_id: c for c in e.cells.all()}
        for c in cols:
            cell = cells.get(c.id)
            row.append(cell.value if cell else "")
            row.append(f'p. {cell.evidence_page}: "{cell.evidence_quote}"' if cell and cell.evidence_page else "")
        w.writerow([_csv_safe(str(v)) for v in row])
    return buf.getvalue()
