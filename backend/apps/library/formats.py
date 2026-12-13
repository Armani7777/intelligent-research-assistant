"""Reference-file parsing (BibTeX, RIS, CSV) into normalised entries, and export back to those formats.

Parsing is pure: no database access. Entries are plain dicts so they can be stored in an ImportBatch preview.
"""

import csv
import io
import logging
import re
import unicodedata

import bibtexparser
import rispy
from bibtexparser import middlewares as bmw

from apps.papers.identifiers import arxiv_from_doi, normalize_arxiv, normalize_doi

logging.getLogger("bibtexparser").setLevel(logging.CRITICAL)  # malformed blocks are reported per entry instead

MAX_ENTRIES = 2000
FIELDS = ("title", "authors", "year", "doi", "arxiv_id", "venue", "abstract", "type", "url", "key")
CSV_COLUMNS = ["title", "authors", "year", "venue", "doi", "arxiv_id", "type", "abstract", "url", "status", "tags"]


class ImportFormatError(ValueError):
    pass


def norm_title(t: str) -> str:
    t = unicodedata.normalize("NFKD", t or "").casefold()
    return re.sub(r"[^0-9a-z]+", " ", "".join(c for c in t if not unicodedata.combining(c))).strip()


def _year(v) -> int | None:
    m = re.search(r"(1[5-9]\d\d|20\d\d|2100)", str(v or ""))
    return int(m.group(1)) if m else None


def _clean(v) -> str:
    return re.sub(r"\s+", " ", str(v or "")).strip()


def _entry(raw: dict) -> dict:
    """Build a normalised entry, attaching a validation error instead of raising."""
    doi = normalize_doi(raw.get("doi"))
    arxiv = normalize_arxiv(raw.get("arxiv_id")) or arxiv_from_doi(doi)
    e = {
        "title": _clean(raw.get("title"))[:2000],
        "authors": [_clean(a)[:300] for a in raw.get("authors") or [] if _clean(a)][:500],
        "year": _year(raw.get("year")),
        "doi": doi,
        "arxiv_id": arxiv,
        "venue": _clean(raw.get("venue"))[:500],
        "abstract": str(raw.get("abstract") or "").strip()[:20000],
        "type": _clean(raw.get("type"))[:64],
        "url": _clean(raw.get("url"))[:1000],
        "key": _clean(raw.get("key"))[:200],
    }
    e["error"] = None if e["title"] else "Missing title."
    return e


def _parse_bibtex(text: str) -> list[dict]:
    lib = bibtexparser.parse_string(text, append_middleware=[bmw.LatexDecodingMiddleware(), bmw.SeparateCoAuthors()])
    out = []
    for b in lib.entries:
        f = {k.lower(): v.value for k, v in b.fields_dict.items()}
        authors = f.get("author") or []
        arxiv = None
        if str(f.get("archiveprefix", "")).lower() == "arxiv" or "arxiv" in str(f.get("journal", "")).lower():
            arxiv = f.get("eprint") or f.get("journal")
        out.append(
            _entry(
                {
                    "title": f.get("title"),
                    "authors": authors if isinstance(authors, list) else [authors],
                    "year": f.get("year") or f.get("date"),
                    "doi": f.get("doi"),
                    "arxiv_id": arxiv,
                    "venue": f.get("journal") or f.get("booktitle") or f.get("publisher"),
                    "abstract": f.get("abstract"),
                    "type": b.entry_type,
                    "url": f.get("url"),
                    "key": b.key,
                }
            )
        )
    for _ in lib.failed_blocks:
        out.append({**{k: None for k in FIELDS}, "authors": [], "title": "", "error": "Could not parse this entry."})
    return out


def _parse_ris(text: str) -> list[dict]:
    try:
        records = rispy.loads(text)
    except Exception as exc:  # rispy raises bare IOError/ValueError for malformed files
        raise ImportFormatError(f"Not a valid RIS file: {exc}") from exc
    out = []
    for r in records:
        ids = " ".join(str(u) for u in r.get("urls", []) or [])
        arxiv = None
        m = re.search(r"arxiv\.org/abs/([^\s]+)", ids)
        if m:
            arxiv = m.group(1)
        out.append(
            _entry(
                {
                    "title": r.get("title") or r.get("primary_title"),
                    "authors": (r.get("authors") or []) + (r.get("first_authors") or []),
                    "year": r.get("year") or r.get("publication_year") or r.get("date"),
                    "doi": r.get("doi"),
                    "arxiv_id": arxiv,
                    "venue": r.get("journal_name") or r.get("secondary_title") or r.get("alternate_title1"),
                    "abstract": r.get("abstract"),
                    "type": r.get("type_of_reference"),
                    "url": (r.get("urls") or [""])[0],
                    "key": r.get("id"),
                }
            )
        )
    return out


def _parse_csv(text: str) -> list[dict]:
    reader = csv.DictReader(io.StringIO(text))
    if not reader.fieldnames or "title" not in [h.strip().lower() for h in reader.fieldnames]:
        raise ImportFormatError("CSV needs a header row with at least a 'title' column.")
    out = []
    for row in reader:
        r = {(k or "").strip().lower(): (v or "") for k, v in row.items()}
        out.append(_entry({**r, "authors": [a for a in re.split(r"\s*;\s*", r.get("authors", "")) if a]}))
    return out


def parse(fmt: str, text: str) -> list[dict]:
    text = text.lstrip("﻿")
    if not text.strip():
        raise ImportFormatError("The file is empty.")
    entries = {"bibtex": _parse_bibtex, "ris": _parse_ris, "csv": _parse_csv}[fmt](text)
    if not entries:
        raise ImportFormatError("No references found in this file.")
    if len(entries) > MAX_ENTRIES:
        raise ImportFormatError(f"At most {MAX_ENTRIES} references per import.")
    return entries


# ---------------------------------------------------------------- export

BIB_TYPES = {
    "article": "article",
    "journal-article": "article",
    "proceedings-article": "inproceedings",
    "inproceedings": "inproceedings",
    "book": "book",
    "book-chapter": "incollection",
    "preprint": "misc",
    "dissertation": "phdthesis",
}
RIS_TYPES = {
    "article": "JOUR",
    "journal-article": "JOUR",
    "proceedings-article": "CPAPER",
    "inproceedings": "CPAPER",
    "book": "BOOK",
    "book-chapter": "CHAP",
    "dissertation": "THES",
    "preprint": "UNPB",
}
_BIB_ESC = str.maketrans(
    {
        "\\": r"\textbackslash{}",
        "{": r"\{",
        "}": r"\}",
        "&": r"\&",
        "%": r"\%",
        "$": r"\$",
        "#": r"\#",
        "_": r"\_",
        "~": r"\textasciitilde{}",
        "^": r"\^{}",
    }
)


def citation_key(rec: dict, used: set[str]) -> str:
    first = norm_title((rec["authors"] or ["anon"])[0].split(",")[0]).split(" ")[-1] or "anon"
    word = next((w for w in norm_title(rec["title"]).split() if len(w) > 3), "paper")
    base = f"{first}{rec['year'] or 'nd'}{word}"[:60]
    key, n = base, 1
    while key in used:
        n += 1
        key = f"{base}{chr(96 + n) if n <= 26 else n}"
    used.add(key)
    return key


def to_bibtex(records: list[dict]) -> str:
    used: set[str] = set()
    out = []
    for r in records:
        typ = BIB_TYPES.get((r["type"] or "").lower(), "misc")
        fields = [("title", "{" + r["title"].translate(_BIB_ESC) + "}")]
        if r["authors"]:
            fields.append(("author", " and ".join(a.translate(_BIB_ESC) for a in r["authors"])))
        if r["year"]:
            fields.append(("year", str(r["year"])))
        if r["venue"]:
            fields.append(
                (
                    "journal" if typ == "article" else "booktitle" if typ == "inproceedings" else "howpublished",
                    r["venue"].translate(_BIB_ESC),
                )
            )
        if r["doi"]:
            fields.append(("doi", r["doi"]))
        if r["arxiv_id"]:
            fields += [("eprint", r["arxiv_id"]), ("archiveprefix", "arXiv")]
        if r["url"]:
            fields.append(("url", r["url"]))
        body = ",\n".join(f"  {k} = {{{v}}}" for k, v in fields)
        out.append(f"@{typ}{{{citation_key(r, used)},\n{body}\n}}\n")
    return "\n".join(out)


def _ris_line(tag: str, value) -> str:
    return f"{tag}  - {re.sub(r'[\r\n]+', ' ', str(value)).strip()}"


def to_ris(records: list[dict]) -> str:
    out = []
    for r in records:
        lines = [_ris_line("TY", RIS_TYPES.get((r["type"] or "").lower(), "GEN")), _ris_line("TI", r["title"])]
        lines += [_ris_line("AU", a) for a in r["authors"]]
        if r["year"]:
            lines.append(_ris_line("PY", r["year"]))
        if r["venue"]:
            lines.append(_ris_line("T2", r["venue"]))
        if r["doi"]:
            lines.append(_ris_line("DO", r["doi"]))
        if r["arxiv_id"]:
            lines.append(_ris_line("UR", f"https://arxiv.org/abs/{r['arxiv_id']}"))
        elif r["url"]:
            lines.append(_ris_line("UR", r["url"]))
        if r["abstract"]:
            lines.append(_ris_line("AB", r["abstract"]))
        lines.append("ER  - ")
        out.append("\n".join(lines))
    return "\n\n".join(out) + "\n"


def _csv_safe(v: str) -> str:
    # Spreadsheet formula injection: a cell starting with = + - @ tab or CR is prefixed with a quote.
    return "'" + v if v and v[0] in "=+-@\t\r" else v


def to_csv(records: list[dict]) -> str:
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\n")
    w.writerow(CSV_COLUMNS)
    for r in records:
        row = {
            **r,
            "authors": "; ".join(r["authors"]),
            "tags": "; ".join(r.get("tags", [])),
            "year": "" if r["year"] is None else str(r["year"]),
        }
        w.writerow([_csv_safe(str(row.get(c) or "")) for c in CSV_COLUMNS])
    return buf.getvalue()
