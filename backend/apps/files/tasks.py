import logging

from celery import shared_task
from django.db import OperationalError, transaction
from django.utils import timezone

from . import parsing, storage
from .models import Chunk, PaperFile

log = logging.getLogger(__name__)


@shared_task(bind=True, autoretry_for=(OperationalError, OSError), retry_backoff=5, max_retries=3, acks_late=True)
def parse_file(self, file_id: str) -> str:
    f = PaperFile.objects.filter(pk=file_id).first()
    if f is None:
        return "missing"
    PaperFile.objects.filter(pk=f.pk).update(status=PaperFile.Status.PROCESSING, attempts=f.attempts + 1)
    try:
        with storage.open_file(f.storage_key) as fh:
            parsed = parsing.extract(fh)
    except parsing.ParseError as exc:
        _finish(f, PaperFile.Status.FAILED, str(exc))
        return "failed"
    except Exception as exc:
        if isinstance(exc, (OperationalError, OSError)) and self.request.retries < self.max_retries:
            raise
        log.exception("parse failed for file %s", f.pk)
        _finish(f, PaperFile.Status.FAILED, f"Text extraction failed ({type(exc).__name__}). You can retry.")
        return "failed"
    rows, idx = [], 0
    for page_no, text in enumerate(parsed.pages, start=1):
        for s, e in parsing.chunk_page(text):
            rows.append(Chunk(file=f, page=page_no, index=idx, text=text[s:e], char_start=s, char_end=e))
            idx += 1
    with transaction.atomic():
        Chunk.objects.filter(file=f).delete()
        Chunk.objects.bulk_create(rows, batch_size=500)
        if parsed.text_pages == 0:
            status = PaperFile.Status.NO_TEXT
            detail = "No page has extractable text. This is probably a scanned PDF; OCR is not available."
        else:
            status, detail = PaperFile.Status.READY, ""
            if parsed.text_pages < parsed.page_count:
                detail = (
                    f"{parsed.page_count - parsed.text_pages} of {parsed.page_count} pages have no extractable text."
                )
        PaperFile.objects.filter(pk=f.pk).update(page_count=parsed.page_count, text_pages=parsed.text_pages)
        _finish(f, status, detail)
    return status


def _finish(f: PaperFile, status: str, detail: str) -> None:
    PaperFile.objects.filter(pk=f.pk).update(
        status=status, status_detail=detail[:500], parser=parsing.PARSER, parsed_at=timezone.now()
    )
