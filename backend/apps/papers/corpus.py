"""Local corpus import: the owner's arXiv JSONL and the plan's CSV schema. Validates, dedups, records provenance."""

import csv
import hashlib
import json
from collections import Counter
from collections.abc import Iterator
from dataclasses import dataclass, field
from datetime import UTC, date, datetime
from pathlib import Path

from django.db import transaction

from .dto import AuthorDTO, PaperDTO
from .identifiers import normalize_arxiv
from .models import Corpus
from .services import upsert_paper

LICENCE = "arXiv metadata CC0 1.0"
CSV_FIELDS = {
    "id",
    "title",
    "category",
    "category_code",
    "published_date",
    "updated_date",
    "authors",
    "first_author",
    "summary",
    "summary_word_count",
}
JSONL_FIELDS = {"arxiv_id", "title", "abstract", "authors", "primary_category", "publication_date"}


@dataclass
class ImportReport:
    corpus: str
    file_sha256: str
    rows: int = 0
    created: int = 0
    merged: int = 0
    skipped: Counter = field(default_factory=Counter)
    already_imported: bool = False

    def as_dict(self) -> dict:
        return {**self.__dict__, "skipped": dict(self.skipped)}


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def _date(v) -> date | None:
    try:
        return date.fromisoformat(str(v)[:10]) if v else None
    except ValueError:
        return None


def _authors(v) -> list[str]:
    if isinstance(v, list):
        return [str(a).strip() for a in v if str(a).strip()]
    if isinstance(v, str):
        s = v.strip()
        if s.startswith("["):
            try:
                return _authors(json.loads(s.replace("'", '"')))
            except ValueError:
                pass
        sep = ";" if ";" in s else ","
        return [a.strip() for a in s.split(sep) if a.strip()]
    return []


def _rows(path: Path, fmt: str) -> Iterator[dict]:
    if fmt == "jsonl":
        with path.open(encoding="utf-8") as f:
            for line in f:
                if line.strip():
                    try:
                        yield json.loads(line)
                    except ValueError:
                        yield {"__invalid__": "invalid_json"}
    else:
        with path.open(encoding="utf-8", newline="") as f:
            reader = csv.DictReader(f)
            missing = CSV_FIELDS - set(reader.fieldnames or [])
            if missing:
                raise ValueError(f"CSV is missing columns: {sorted(missing)}")
            yield from reader


def to_dto(row: dict, fmt: str, corpus: str, retrieved_at: datetime) -> tuple[PaperDTO | None, str]:
    if "__invalid__" in row:
        return None, row["__invalid__"]
    if fmt == "jsonl":
        missing = JSONL_FIELDS - row.keys()
        if missing:
            return None, "missing_fields"
        arxiv, title, abstract = row["arxiv_id"], row["title"], row["abstract"]
        cats, pub, venue_cat = row.get("categories") or [], row["publication_date"], row["primary_category"]
    else:
        arxiv, title, abstract = row["id"], row["title"], row["summary"]
        cats, pub, venue_cat = [row.get("category_code")], row["published_date"], row.get("category_code")
    aid = normalize_arxiv(str(arxiv))
    title = " ".join(str(title or "").split())
    if not aid:
        return None, "invalid_arxiv_id"
    if not title:
        return None, "empty_title"
    d = _date(pub)
    authors = _authors(row.get("authors"))
    return (
        PaperDTO(
            provider=f"arxiv-corpus:{corpus}",
            external_id=aid,
            title=title,
            retrieved_at=retrieved_at,
            licence=LICENCE,
            raw={k: v for k, v in row.items() if k != "abstract" and k != "summary"}
            | {"category": venue_cat, "categories": cats},
            abstract=" ".join(str(abstract or "").split()),
            authors=tuple(AuthorDTO(name=a) for a in authors),
            authors_total=len(authors),
            publication_year=d.year if d else None,
            publication_date=d,
            type="preprint",
            is_oa=True,  # arXiv e-prints are openly readable; re-hosting rights are a separate question
            oa_url=f"https://arxiv.org/abs/{aid}",
            identifiers={"arxiv": aid, "doi": f"10.48550/arxiv.{aid}"},
        ),
        "",
    )


def import_corpus(path: Path, name: str, fmt: str | None = None, batch: int = 500) -> ImportReport:
    fmt = fmt or ("csv" if path.suffix.lower() == ".csv" else "jsonl")
    digest = sha256_file(path)
    report = ImportReport(corpus=name, file_sha256=digest)
    corpus, _ = Corpus.objects.get_or_create(name=name, defaults={"file_sha256": digest})
    if corpus.file_sha256 == digest and corpus.record_count:
        report.already_imported = True
        return report
    now = datetime.now(UTC)
    seen: set[str] = set()
    pending = []
    for row in _rows(path, fmt):
        report.rows += 1
        dto, reason = to_dto(row, fmt, name, now)
        if dto is None:
            report.skipped[reason] += 1
            continue
        if dto.external_id in seen:
            report.skipped["duplicate_in_file"] += 1
            continue
        seen.add(dto.external_id)
        pending.append(dto)
        if len(pending) >= batch:
            _flush(corpus, pending, report)
            pending = []
    _flush(corpus, pending, report)
    corpus.file_sha256 = digest
    corpus.record_count = corpus.papers.count()
    corpus.save(update_fields=["file_sha256", "record_count"])
    return report


@transaction.atomic
def _flush(corpus: Corpus, dtos: list[PaperDTO], report: ImportReport) -> None:
    papers = []
    for dto in dtos:
        paper, created = upsert_paper(dto)
        papers.append(paper)
        report.created += created
        report.merged += not created
    corpus.papers.add(*papers)
