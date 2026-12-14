"""PDF text extraction with pypdf (BSD-3; PyMuPDF rejected for AGPL, D-007). Pure functions, no database."""

import re
from dataclasses import dataclass, field

import pypdf
from pypdf.errors import FileNotDecryptedError, PdfReadError

PARSER = f"pypdf-{pypdf.__version__}"
CHUNK_CHARS = 1200
MIN_TEXT_CHARS = 20  # a page with fewer non-space characters counts as having no text


class ParseError(Exception):
    """A definite, user-visible reason the PDF cannot be parsed (not worth retrying)."""


@dataclass
class ParsedPdf:
    page_count: int
    pages: list[str] = field(default_factory=list)

    @property
    def text_pages(self) -> int:
        return sum(1 for p in self.pages if len(re.sub(r"\s", "", p)) >= MIN_TEXT_CHARS)


def open_reader(fh) -> pypdf.PdfReader:
    try:
        reader = pypdf.PdfReader(fh)
        if reader.is_encrypted:
            # Many PDFs are "encrypted" with an empty user password only to restrict printing; those open fine.
            if not reader.decrypt(""):
                raise ParseError("The PDF is password-protected.")
        _ = len(reader.pages)
    except ParseError:
        raise
    except FileNotDecryptedError as exc:
        raise ParseError("The PDF is password-protected.") from exc
    except (PdfReadError, ValueError, KeyError, TypeError) as exc:
        raise ParseError(f"The file is not a readable PDF ({type(exc).__name__}).") from exc
    except Exception as exc:  # noqa: BLE001 - any parser crash on open is reported, not raised as a 500
        raise ParseError(f"The PDF could not be opened ({type(exc).__name__}).") from exc
    return reader


def extract(fh) -> ParsedPdf:
    reader = open_reader(fh)
    out = ParsedPdf(page_count=len(reader.pages))
    for page in reader.pages:
        try:
            text = page.extract_text() or ""
        except Exception:  # noqa: BLE001 - one bad page must not hide the others
            text = ""
        out.pages.append(text.replace("\x00", ""))
    return out


def chunk_page(text: str, size: int = CHUNK_CHARS) -> list[tuple[int, int]]:
    """Split one page's text into spans of about `size` characters, preferring paragraph, then sentence, then
    word boundaries. Returns (start, end) offsets; spans cover the page text without gaps or overlap."""
    spans, start, n = [], 0, len(text)
    while start < n:
        end = min(start + size, n)
        if end < n:
            window = text[start:end]
            for pat in (r"\n\s*\n", r"[.!?]\s", r"\s"):
                cut = [m.end() for m in re.finditer(pat, window) if m.end() > size // 2]
                if cut:
                    end = start + cut[-1]
                    break
        spans.append((start, end))
        start = end
    return [(s, e) for s, e in spans if text[s:e].strip()]
