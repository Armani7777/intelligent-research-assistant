from pathlib import Path

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile

from apps.files import parsing
from apps.files.models import Chunk, Highlight, PaperFile
from tests.test_library import make_paper, save

API = "/api/v1"
PDFS = Path(__file__).parent / "fixtures" / "pdfs"


@pytest.fixture(autouse=True)
def private_root(settings, tmp_path):
    settings.PRIVATE_MEDIA_ROOT = tmp_path / "files"
    return settings.PRIVATE_MEDIA_ROOT


@pytest.fixture
def ac(alice, client_for):
    return client_for(alice)


@pytest.fixture
def bc(bob, client_for):
    return client_for(bob)


@pytest.fixture
def item(ac, db):
    return save(ac, make_paper()).json()


def pdf(name="synthetic-text.pdf", as_name=None):
    return SimpleUploadedFile(as_name or name, (PDFS / name).read_bytes(), content_type="application/pdf")


def upload(client, item_id, f, capture):
    with capture(execute=True):
        return client.post(f"{API}/library/items/{item_id}/files", {"file": f}, format="multipart")


# ---- parsing (pure) ----------------------------------------------------------------------------


def test_extract_text_pdf():
    with open(PDFS / "synthetic-text.pdf", "rb") as fh:
        p = parsing.extract(fh)
    assert p.page_count == 3 and p.text_pages == 3
    assert "citation-graph propagation" in p.pages[1]


def test_extract_scan_has_no_text():
    with open(PDFS / "synthetic-scan.pdf", "rb") as fh:
        p = parsing.extract(fh)
    assert p.page_count == 2 and p.text_pages == 0


@pytest.mark.parametrize("name,msg", [("synthetic-encrypted.pdf", "password"), ("not-a-pdf.pdf", "not a readable")])
def test_unreadable_pdfs_raise_parse_error(name, msg):
    with open(PDFS / name, "rb") as fh, pytest.raises(parsing.ParseError, match=msg):
        parsing.extract(fh)


def test_chunks_cover_page_without_gaps():
    text = ("Sentence number %d is here. " * 200) % tuple(range(200))
    spans = parsing.chunk_page(text, size=300)
    assert spans[0][0] == 0 and spans[-1][1] == len(text)
    assert all(a[1] == b[0] for a, b in zip(spans, spans[1:], strict=False))
    assert all(e - s <= 300 for s, e in spans)
    assert all(text[e - 2 : e] == ". " for s, e in spans[:-1])  # cut at sentence ends


# ---- upload, parse, serve ----------------------------------------------------------------------


def test_upload_parse_and_serve(ac, item, django_capture_on_commit_callbacks, private_root):
    r = upload(ac, item["id"], pdf(), django_capture_on_commit_callbacks)
    assert r.status_code == 201, r.content
    fid = r.json()["id"]
    f = ac.get(f"{API}/files/{fid}").json()
    assert f["status"] == "ready" and f["page_count"] == 3 and f["text_pages"] == 3
    assert f["parser"].startswith("pypdf-") and f["filename"] == "synthetic-text.pdf"
    chunks = list(Chunk.objects.filter(file_id=fid))
    assert {c.page for c in chunks} == {1, 2, 3}
    # provenance offsets point at the chunk text within the page
    assert all(c.char_end - c.char_start == len(c.text) for c in chunks)
    content = ac.get(f"{API}/files/{fid}/content")
    assert content.status_code == 200 and content["Content-Type"] == "application/pdf"
    assert content["Cache-Control"] == "private, no-store" and content["Content-Security-Policy"] == "sandbox"
    assert b"".join(content.streaming_content) == (PDFS / "synthetic-text.pdf").read_bytes()
    # stored outside any served directory, content-addressed
    stored = list(Path(private_root).rglob("*.pdf"))
    assert len(stored) == 1 and stored[0].name == f"{f['sha256']}.pdf"
    # the library item lists the file
    files = ac.get(f"{API}/library/items/{item['id']}").json()["files"]
    assert files == [{"id": fid, "filename": "synthetic-text.pdf", "status": "ready", "page_count": 3}]


def test_same_bytes_twice_is_idempotent(ac, item, django_capture_on_commit_callbacks):
    a = upload(ac, item["id"], pdf(), django_capture_on_commit_callbacks)
    b = upload(ac, item["id"], pdf(as_name="renamed.pdf"), django_capture_on_commit_callbacks)
    assert a.status_code == 201 and b.status_code == 200 and a.json()["id"] == b.json()["id"]
    assert PaperFile.objects.count() == 1


def test_scan_is_reported_not_faked(ac, item, django_capture_on_commit_callbacks):
    fid = upload(ac, item["id"], pdf("synthetic-scan.pdf"), django_capture_on_commit_callbacks).json()["id"]
    f = ac.get(f"{API}/files/{fid}").json()
    assert f["status"] == "no_text" and "OCR is not available" in f["status_detail"]
    assert ac.get(f"{API}/files/{fid}/search", {"q": "graph"}).json() == {"results": [], "total": 0}


@pytest.mark.parametrize(
    "name,as_name,msg",
    [
        ("not-a-pdf.pdf", None, "not a PDF"),
        ("synthetic-encrypted.pdf", None, "password-protected"),
        ("synthetic-text.pdf", "paper.docx", "Only PDF"),
    ],
)
def test_upload_rejections(ac, item, django_capture_on_commit_callbacks, name, as_name, msg):
    r = upload(ac, item["id"], pdf(name, as_name), django_capture_on_commit_callbacks)
    assert r.status_code == 400 and msg in r.json()["error"]["fields"]["file"][0]
    assert PaperFile.objects.count() == 0


def test_size_limit(ac, item, settings, django_capture_on_commit_callbacks):
    settings.PDF_MAX_BYTES = 1000
    r = upload(ac, item["id"], pdf(), django_capture_on_commit_callbacks)
    assert r.status_code == 400 and "larger than" in r.json()["error"]["fields"]["file"][0]


def test_failed_parse_is_visible_and_retry_works(ac, item, django_capture_on_commit_callbacks, monkeypatch):
    def boom(fh):
        raise RuntimeError("parser crashed")

    monkeypatch.setattr(parsing, "extract", boom)
    fid = upload(ac, item["id"], pdf(), django_capture_on_commit_callbacks).json()["id"]
    f = ac.get(f"{API}/files/{fid}").json()
    assert f["status"] == "failed" and "RuntimeError" in f["status_detail"] and "retry" in f["status_detail"]
    monkeypatch.undo()
    with django_capture_on_commit_callbacks(execute=True):
        r = ac.post(f"{API}/files/{fid}/reparse")
    assert r.status_code == 202
    assert ac.get(f"{API}/files/{fid}").json()["status"] == "ready"
    assert PaperFile.objects.get(pk=fid).attempts == 2
    assert ac.post(f"{API}/files/{fid}/reparse").status_code == 400  # ready files are not re-queued


def test_search_returns_pages_and_snippets(ac, item, django_capture_on_commit_callbacks):
    fid = upload(ac, item["id"], pdf(), django_capture_on_commit_callbacks).json()["id"]
    r = ac.get(f"{API}/files/{fid}/search", {"q": "MUST-CITE recall"}).json()
    assert r["total"] >= 3 and {h["page"] for h in r["results"]} == {1, 2, 3}
    assert "must-cite recall" in r["results"][0]["snippet"]


def test_delete_file_removes_bytes(ac, item, django_capture_on_commit_callbacks, private_root):
    fid = upload(ac, item["id"], pdf(), django_capture_on_commit_callbacks).json()["id"]
    assert ac.delete(f"{API}/files/{fid}").status_code == 204
    assert list(Path(private_root).rglob("*.pdf")) == [] and Chunk.objects.count() == 0


# ---- highlights --------------------------------------------------------------------------------


def test_highlights_crud(ac, item, django_capture_on_commit_callbacks):
    fid = upload(ac, item["id"], pdf(), django_capture_on_commit_callbacks).json()["id"]
    body = {"page": 2, "rects": [[0.1, 0.2, 0.5, 0.02]], "quote": "citation-graph propagation", "comment": "key"}
    h = ac.post(f"{API}/files/{fid}/highlights", body, format="json")
    assert h.status_code == 201 and h.json()["color"] == "yellow"
    ac.post(f"{API}/files/{fid}/highlights", {**body, "page": 1, "rects": [[0.1, 0.9, 0.2, 0.02]]}, format="json")
    assert [x["page"] for x in ac.get(f"{API}/files/{fid}/highlights").json()] == [1, 2]
    r = ac.patch(f"{API}/highlights/{h.json()['id']}", {"color": "green", "comment": "edited"}, format="json")
    assert r.json()["color"] == "green" and r.json()["comment"] == "edited"
    assert ac.post(f"{API}/files/{fid}/highlights", {**body, "page": 9}, format="json").status_code == 400
    bad = {**body, "rects": [[0.1, 0.2, 1.5, 0.02]]}
    assert ac.post(f"{API}/files/{fid}/highlights", bad, format="json").status_code == 400
    assert ac.delete(f"{API}/highlights/{h.json()['id']}").status_code == 204
    assert Highlight.objects.count() == 1


# ---- isolation ---------------------------------------------------------------------------------


@pytest.fixture
def alice_file(ac, item, django_capture_on_commit_callbacks):
    fid = upload(ac, item["id"], pdf(), django_capture_on_commit_callbacks).json()["id"]
    hid = ac.post(
        f"{API}/files/{fid}/highlights", {"page": 1, "rects": [[0, 0, 0.1, 0.1]], "quote": "x"}, format="json"
    ).json()["id"]
    return {"file": fid, "item": item["id"], "highlight": hid}


@pytest.mark.parametrize(
    "method,path",
    [
        ("get", "files/{file}"),
        ("get", "files/{file}/content"),
        ("get", "files/{file}/search?q=graph"),
        ("get", "files/{file}/highlights"),
        ("post", "files/{file}/highlights"),
        ("post", "files/{file}/reparse"),
        ("delete", "files/{file}"),
        ("patch", "highlights/{highlight}"),
        ("delete", "highlights/{highlight}"),
        ("get", "library/items/{item}/files"),
    ],
)
def test_foreign_files_are_404(bc, alice_file, method, path):
    body = {"page": 1, "rects": [[0, 0, 0.1, 0.1]], "quote": "x", "color": "pink"}
    kw = {"data": body, "format": "json"} if method in ("post", "patch") else {}
    r = getattr(bc, method)(f"{API}/" + path.format(**alice_file), **kw)
    assert r.status_code == 404 and r.json()["error"]["code"] == "not_found"


def test_foreign_upload_target_is_404(bc, alice_file, django_capture_on_commit_callbacks):
    r = upload(bc, alice_file["item"], pdf(), django_capture_on_commit_callbacks)
    assert r.status_code == 404
    assert PaperFile.objects.count() == 1


def test_anonymous_cannot_read_content(client, alice_file):
    assert client.get(f"{API}/files/{alice_file['file']}/content").status_code in (401, 403)
