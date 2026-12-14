from django.conf import settings
from django.db import transaction
from django.shortcuts import get_object_or_404
from rest_framework.exceptions import ValidationError

from apps.accounts.models import Workspace
from apps.library.models import LibraryItem

from . import parsing, storage, tasks
from .models import Highlight, PaperFile


def files_for(ws: Workspace):
    return PaperFile.objects.filter(workspace=ws)


def get_file(ws: Workspace, file_id) -> PaperFile:
    return get_object_or_404(files_for(ws), pk=file_id)


def get_highlight(ws: Workspace, hid) -> Highlight:
    return get_object_or_404(Highlight.objects.filter(workspace=ws), pk=hid)


def _reject(msg: str):
    raise ValidationError({"file": [msg]})


def validate_pdf(uploaded) -> None:
    if uploaded.size > settings.PDF_MAX_BYTES:
        _reject(f"The file is larger than {settings.PDF_MAX_BYTES // (1024 * 1024)} MB.")
    if uploaded.size == 0:
        _reject("The file is empty.")
    if not uploaded.name.lower().endswith(".pdf"):
        _reject("Only PDF files (.pdf) are accepted.")
    head = uploaded.read(1024)
    uploaded.seek(0)
    if b"%PDF-" not in head[:1024]:
        _reject("This file is not a PDF.")
    try:
        parsing.open_reader(uploaded)
    except parsing.ParseError as exc:
        _reject(str(exc))
    finally:
        uploaded.seek(0)


def queue_parse(f: PaperFile) -> None:
    # After commit, so the worker never sees a row that does not exist yet.
    transaction.on_commit(lambda: tasks.parse_file.delay(str(f.pk)))


def attach_pdf(ws: Workspace, item: LibraryItem, uploaded) -> tuple[PaperFile, bool]:
    validate_pdf(uploaded)
    digest = storage.sha256_of(uploaded)
    existing = PaperFile.objects.filter(library_item=item, sha256=digest).first()
    if existing:
        return existing, False
    key = storage.key_for(ws.id, digest)
    storage.save(key, uploaded.chunks())
    name = uploaded.name.replace("/", "_").replace("\\", "_")[-255:]
    with transaction.atomic():
        f = PaperFile.objects.create(
            workspace=ws, library_item=item, filename=name, size_bytes=uploaded.size, sha256=digest, storage_key=key
        )
        queue_parse(f)
    return f, True


def reparse(f: PaperFile) -> PaperFile:
    if f.status not in (PaperFile.Status.FAILED, PaperFile.Status.NO_TEXT):
        raise ValidationError({"detail": ["Only failed or text-less files can be parsed again."]})
    with transaction.atomic():
        PaperFile.objects.filter(pk=f.pk).update(status=PaperFile.Status.QUEUED, status_detail="")
        queue_parse(f)
    f.refresh_from_db()
    return f


def delete_file(f: PaperFile) -> None:
    key = f.storage_key
    f.delete()
    if not PaperFile.objects.filter(storage_key=key).exists():
        storage.delete(key)


def search(f: PaperFile, q: str, limit: int = 100) -> tuple[list[dict], int]:
    qs = f.chunks.filter(text__icontains=q).order_by("index")
    total = qs.count()
    out = []
    ql = q.casefold()
    for c in qs[:limit]:
        i = c.text.casefold().find(ql)
        s, e = max(0, i - 80), min(len(c.text), i + len(q) + 80)
        snippet = ("…" if s else "") + " ".join(c.text[s:e].split()) + ("…" if e < len(c.text) else "")
        out.append({"page": c.page, "snippet": snippet, "chunk_id": c.id})
    return out, total
