"""Generates the synthetic test PDFs in this folder (labelled synthetic; no third-party content).

Run: python tests/fixtures/pdfs/make_pdfs.py   (needs reportlab, a dev dependency)
"""

from io import BytesIO
from pathlib import Path

from pypdf import PdfReader, PdfWriter
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas

HERE = Path(__file__).parent
PARAS = [
    "Graph propagation for citation recommendation. This synthetic paper is a test fixture for the reader.",
    "We combine lexical similarity with citation-graph propagation and report must-cite recall at twenty.",
    "Dense retrievers are strong baselines. Hybrid retrieval fuses lexical and dense scores before reranking.",
]


def text_pdf() -> bytes:
    buf = BytesIO()
    c = canvas.Canvas(buf, pagesize=A4, invariant=1)
    c.setTitle("Synthetic test paper")
    for page in range(1, 4):
        c.setFont("Helvetica-Bold", 16)
        c.drawString(72, 770, f"Section {page}: Synthetic test paper")
        c.setFont("Helvetica", 11)
        y = 740
        for rep in range(6):
            for para in PARAS:
                c.drawString(72, y, f"{para[:95]}")
                y -= 16
                c.drawString(72, y, f"{para[95:]} (page {page}, block {rep + 1})")
                y -= 22
        c.showPage()
    c.save()
    return buf.getvalue()


def scanned_pdf() -> bytes:
    # Only vector shapes, no text objects: stands in for a scanned page (no extractable text).
    buf = BytesIO()
    c = canvas.Canvas(buf, pagesize=A4, invariant=1)
    for page in range(2):
        for i in range(30):
            c.rect(72, 760 - i * 22, 300 + (i * 37 + page * 11) % 150, 10, fill=1, stroke=0)
        c.showPage()
    c.save()
    return buf.getvalue()


def encrypted_pdf() -> bytes:
    w = PdfWriter(clone_from=PdfReader(BytesIO(text_pdf())))
    w.encrypt(user_password="secret-pass", owner_password="owner-pass", algorithm="AES-128")  # noqa: S106 - fixture
    out = BytesIO()
    w.write(out)
    return out.getvalue()


if __name__ == "__main__":
    (HERE / "synthetic-text.pdf").write_bytes(text_pdf())
    (HERE / "synthetic-scan.pdf").write_bytes(scanned_pdf())
    (HERE / "synthetic-encrypted.pdf").write_bytes(encrypted_pdf())
    (HERE / "not-a-pdf.pdf").write_bytes(b"This is plain text pretending to be a PDF.\n")
    print("ok")
