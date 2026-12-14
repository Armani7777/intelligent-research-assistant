import uuid
from datetime import timedelta

import pytest
from django.utils import timezone

from apps.documents import content as cnt
from apps.documents.models import Document, Snapshot
from tests.test_library import make_paper, save

API = "/api/v1"


@pytest.fixture
def ac(alice, client_for):
    return client_for(alice)


@pytest.fixture
def bc(bob, client_for):
    return client_for(bob)


@pytest.fixture
def project(ac, db):
    return ac.post(f"{API}/projects", {"title": "Thesis"}, format="json").json()


@pytest.fixture
def item(ac, db):
    return save(ac, make_paper()).json()


@pytest.fixture
def item2(ac, db):
    return save(ac, make_paper(title="Retrieval-augmented generation", doi="10.5555/rag", year=2021)).json()


@pytest.fixture
def doc(ac, project):
    return ac.post(f"{API}/projects/{project['id']}/documents", {"title": "Chapter 2"}, format="json").json()


def cite(item_id, cid=None, locator=""):
    return {
        "type": "citation",
        "attrs": {"id": cid or str(uuid.uuid4()), "items": [{"item_id": item_id, "locator": locator}]},
    }


def body(*inline, heading="Related work"):
    return {
        "type": "doc",
        "content": [
            {"type": "heading", "attrs": {"level": 1}, "content": [{"type": "text", "text": heading}]},
            {"type": "paragraph", "content": [{"type": "text", "text": "Dense retrieval works "}, *inline]},
        ],
    }


def patch(c, d, rev, **data):
    return c.patch(f"{API}/documents/{d['id']}", {"base_revision": rev, **data}, format="json")


# ---- content validation (unit) -----------------------------------------------------------------


def test_validate_drops_unknown_attrs_and_counts_words():
    raw = body(heading="Intro")
    raw["content"][1]["attrs"] = {"onclick": "x"}
    raw["content"][1]["content"][0]["marks"] = [{"type": "bold", "attrs": {"style": "x"}}]
    c = cnt.validate(raw)
    assert "attrs" not in c.doc["content"][1]
    assert c.doc["content"][1]["content"][0]["marks"] == [{"type": "bold"}]
    assert c.word_count == 4


@pytest.mark.parametrize(
    "raw,msg",
    [
        ({"type": "paragraph"}, "ProseMirror document"),
        ({"type": "doc", "content": [{"type": "image", "attrs": {"src": "x"}}]}, "Unsupported node"),
        (
            {
                "type": "doc",
                "content": [
                    {
                        "type": "paragraph",
                        "content": [
                            {
                                "type": "text",
                                "text": "a",
                                "marks": [{"type": "link", "attrs": {"href": "javascript:alert(1)"}}],
                            }
                        ],
                    }
                ],
            },
            "http",
        ),
        ({"type": "doc", "content": [{"type": "heading", "attrs": {"level": 5}}]}, "Heading level"),
        (
            {
                "type": "doc",
                "content": [
                    {"type": "paragraph", "content": [{"type": "citation", "attrs": {"id": "nope", "items": []}}]}
                ],
            },
            "UUID",
        ),
        ({"type": "doc", "content": [{"type": "paragraph", "content": [{"type": "text", "text": ""}]}]}, "need text"),
    ],
)
def test_validate_rejects(raw, msg):
    with pytest.raises(cnt.ContentError, match=msg):
        cnt.validate(raw)


def test_validate_rejects_duplicate_citation_ids_and_deep_nesting():
    i = str(uuid.uuid4())
    with pytest.raises(cnt.ContentError, match="unique"):
        cnt.validate(body(cite(i, cid=i), cite(i, cid=i)))
    deep = {"type": "paragraph"}
    for _ in range(45):
        deep = {"type": "blockquote", "content": [deep]}
    with pytest.raises(cnt.ContentError, match="deeply"):
        cnt.validate({"type": "doc", "content": [deep]})


def test_markdown_and_html_escape_everything():
    raw = {
        "type": "doc",
        "content": [
            {"type": "paragraph", "content": [{"type": "text", "text": "<script>alert(1)</script> *x*"}]},
            {
                "type": "bulletList",
                "content": [
                    {
                        "type": "listItem",
                        "content": [{"type": "paragraph", "content": [{"type": "text", "text": "one"}]}],
                    }
                ],
            },
        ],
    }
    doc = cnt.validate(raw).doc
    h = cnt.to_html_body(doc, {})
    assert "<script>" not in h and "&lt;script&gt;" in h and "<ul><li><p>one</p></li></ul>" in h
    md = cnt.to_markdown(doc, {})
    assert "\\<script\\>" in md and "\\*x\\*" in md and "- one" in md


# ---- CRUD and isolation ------------------------------------------------------------------------


def test_create_list_get(ac, project, doc):
    assert doc["revision"] == 1 and doc["citation_style"] == "apa" and doc["project"]["title"] == "Thesis"
    assert doc["content"]["type"] == "doc"
    assert [d["id"] for d in ac.get(f"{API}/documents").json()] == [doc["id"]]
    assert ac.get(f"{API}/documents", {"project": project["id"]}).json()[0]["title"] == "Chapter 2"
    assert "content" not in ac.get(f"{API}/documents").json()[0]


def test_other_workspace_gets_404_everywhere(ac, bc, doc, project, item):
    for url in (
        f"/documents/{doc['id']}",
        f"/documents/{doc['id']}/snapshots",
        f"/documents/{doc['id']}/bibliography",
        f"/documents/{doc['id']}/export?format=html",
        f"/library/items/{item['id']}/citation-metadata",
    ):
        assert bc.get(API + url).status_code == 404, url
    assert patch(bc, doc, 1, title="x").status_code == 404
    assert bc.delete(f"{API}/documents/{doc['id']}").status_code == 404
    assert bc.post(f"{API}/projects/{project['id']}/documents", {"title": "x"}, format="json").status_code == 404
    assert bc.get(f"{API}/documents").json() == []
    snap = ac.post(f"{API}/documents/{doc['id']}/snapshots", {}, format="json").json()
    assert bc.get(f"{API}/snapshots/{snap['id']}").status_code == 404
    assert bc.post(f"{API}/snapshots/{snap['id']}/restore", {"base_revision": 1}, format="json").status_code == 404


def test_cannot_cite_another_workspace_item(ac, bc, doc):
    foreign = save(bc, make_paper(title="Bob's paper", doi="10.1/bob")).json()
    r = patch(ac, doc, 1, content=body(cite(foreign["id"])))
    assert r.status_code == 400 and "Unknown library item" in r.json()["error"]["fields"]["content"][0]


def test_archived_project_rejects_new_documents(ac, project):
    ac.post(f"{API}/projects/{project['id']}/archive")
    r = ac.post(f"{API}/projects/{project['id']}/documents", {"title": "x"}, format="json")
    assert r.status_code == 400 and r.json()["error"]["code"] == "project_archived"


# ---- autosave and conflicts --------------------------------------------------------------------


def test_save_bumps_revision_and_conflict_writes_nothing(ac, doc):
    r = patch(ac, doc, 1, title="Chapter 2: Related work", content=body())
    assert r.status_code == 200 and r.json()["revision"] == 2 and r.json()["word_count"] == 5
    stale = patch(ac, doc, 1, title="stale tab")
    assert stale.status_code == 409
    err = stale.json()["error"]
    assert err["code"] == "revision_conflict" and err["fields"]["current_revision"] == ["2"]
    assert ac.get(f"{API}/documents/{doc['id']}").json()["title"] == "Chapter 2: Related work"


def test_keep_mine_snapshots_the_overwritten_version(ac, doc):
    patch(ac, doc, 1, content=body(heading="Theirs"))
    r = patch(ac, doc, 2, content=body(heading="Mine"), keep_mine=True)
    assert r.status_code == 200 and r.json()["revision"] == 3
    snaps = ac.get(f"{API}/documents/{doc['id']}/snapshots").json()
    conflict = next(s for s in snaps if s["kind"] == "conflict")
    detail = ac.get(f"{API}/snapshots/{conflict['id']}").json()
    assert detail["revision"] == 2 and detail["content"]["content"][0]["content"][0]["text"] == "Theirs"


def test_auto_snapshot_at_most_every_ten_minutes(ac, doc):
    patch(ac, doc, 1, content=body(heading="a"))
    patch(ac, doc, 2, content=body(heading="b"))
    assert Snapshot.objects.filter(kind="auto").count() == 1
    Snapshot.objects.update(created_at=timezone.now() - timedelta(minutes=11))
    patch(ac, doc, 3, content=body(heading="c"))
    assert Snapshot.objects.filter(kind="auto").count() == 2
    assert patch(ac, doc, 4, title="only title").status_code == 200
    assert Snapshot.objects.filter(kind="auto").count() == 2


def test_manual_snapshot_and_restore(ac, doc):
    patch(ac, doc, 1, content=body(heading="Version A"))
    snap = ac.post(f"{API}/documents/{doc['id']}/snapshots", {"label": "Before supervisor"}, format="json").json()
    assert snap["kind"] == "manual" and snap["revision"] == 2
    patch(ac, doc, 2, content=body(heading="Version B"))
    assert ac.post(f"{API}/snapshots/{snap['id']}/restore", {"base_revision": 2}, format="json").status_code == 409
    r = ac.post(f"{API}/snapshots/{snap['id']}/restore", {"base_revision": 3}, format="json")
    assert r.status_code == 200 and r.json()["revision"] == 4
    assert r.json()["content"]["content"][0]["content"][0]["text"] == "Version A"
    kinds = [s["kind"] for s in ac.get(f"{API}/documents/{doc['id']}/snapshots").json()]
    assert "before_restore" in kinds


def test_invalid_content_is_rejected_with_field_error(ac, doc):
    r = patch(ac, doc, 1, content={"type": "doc", "content": [{"type": "iframe"}]})
    assert r.status_code == 400 and "Unsupported node" in r.json()["error"]["fields"]["content"][0]
    assert ac.get(f"{API}/documents/{doc['id']}").json()["revision"] == 1


# ---- citations, linkage, bibliography -----------------------------------------------------------


def test_citing_links_item_to_project_and_counts(ac, doc, project, item):
    r = patch(ac, doc, 1, content=body(cite(item["id"]), cite(item["id"])))
    assert r.json()["citation_count"] == 2
    items = ac.get(f"{API}/library/items", {"project": project["id"]}).json()["results"]
    assert [i["id"] for i in items] == [item["id"]]


@pytest.mark.parametrize(
    "style,first,entry",
    [
        ("apa", "(Karpukhin & Oguz, 2020, p. 4)", "Karpukhin, V., & Oguz, B. (2020). Dense Passage Retrieval. EMNLP."),
        ("ieee", "[1, p. 4]", "[1] V. Karpukhin and B. Oguz, “Dense Passage Retrieval”, EMNLP, 2020"),
    ],
)
def test_bibliography_apa_and_ieee(ac, doc, item, item2, style, first, entry):
    c1, c2 = str(uuid.uuid4()), str(uuid.uuid4())
    patch(ac, doc, 1, content=body(cite(item["id"], c1, "p. 4"), cite(item2["id"], c2)))
    b = ac.get(f"{API}/documents/{doc['id']}/bibliography", {"style": style}).json()
    assert b["engine"].startswith("citeproc-py") and b["style"] == style
    assert [c["id"] for c in b["citations"]] == [c1, c2]
    assert b["citations"][0]["text"] == first
    assert b["entries"][0]["text"].startswith(entry)
    assert len(b["entries"]) == 2 and b["missing_item_ids"] == []


def test_deleted_source_becomes_missing_not_silent(ac, doc, item, item2):
    c1 = str(uuid.uuid4())
    content = body(cite(item["id"], c1), cite(item2["id"]))
    patch(ac, doc, 1, content=content)
    ac.delete(f"{API}/library/items/{item['id']}")
    b = ac.get(f"{API}/documents/{doc['id']}/bibliography").json()
    assert b["missing_item_ids"] == [item["id"]]
    assert b["citations"][0] == {"id": c1, "text": "[missing source]", "missing_item_ids": [item["id"]]}
    assert len(b["entries"]) == 1
    # Autosave keeps working with the broken citation still in the text.
    assert patch(ac, doc, 2, content=content).status_code == 200


def test_citation_metadata_correction_is_private(ac, bc, doc, item):
    url = f"{API}/library/items/{item['id']}/citation-metadata"
    m = ac.get(url).json()
    assert m["effective"]["authors"][0] == {"family": "Karpukhin", "given": "Vladimir"} and m["overrides"] == {}
    r = ac.put(
        url,
        {"overrides": {"volume": "1", "page": "6769-6781", "container_title": "Proceedings of EMNLP 2020"}},
        format="json",
    )
    assert (
        r.status_code == 200 and r.json()["source"]["volume"] == "override" and r.json()["source"]["title"] == "paper"
    )
    patch(ac, doc, 1, content=body(cite(item["id"])))
    entry = ac.get(f"{API}/documents/{doc['id']}/bibliography").json()["entries"][0]["text"]
    assert "Proceedings of EMNLP 2020, 1, 6769–6781" in entry
    # Bob saving the same public paper sees the uncorrected record.
    bob_item = save(bc, make_paper()).json()
    assert bc.get(f"{API}/library/items/{bob_item['id']}/citation-metadata").json()["overrides"] == {}
    bad = ac.put(url, {"overrides": {"authors": [{"given": "Only"}], "year": 3000}}, format="json")
    assert bad.status_code == 400
    assert ac.put(url, {"overrides": {}}, format="json").json()["overrides"] == {}


# ---- export ------------------------------------------------------------------------------------


def test_export_markdown_and_html(ac, doc, item):
    raw = body(cite(item["id"]))
    raw["content"].append({"type": "paragraph", "content": [{"type": "text", "text": "<img src=x onerror=alert(1)>"}]})
    patch(ac, doc, 1, title="Chapter <2>", content=raw)
    md = ac.get(f"{API}/documents/{doc['id']}/export", {"format": "markdown"})
    assert md["Content-Type"].startswith("text/markdown") and 'filename="chapter-2.md"' in md["Content-Disposition"]
    text = md.content.decode()
    assert text.startswith("# Chapter \\<2\\>") and "## Related work" in text and "(Karpukhin & Oguz, 2020)" in text
    assert "## References" in text
    h = ac.get(f"{API}/documents/{doc['id']}/export", {"format": "html", "style": "ieee"})
    page = h.content.decode()
    assert "<img" not in page and "onerror=alert" not in page.replace("&lt;img src=x onerror=alert(1)&gt;", "")
    assert "Content-Security-Policy" in page and "[1]" in page and "<h2>References</h2>" in page
    assert ac.get(f"{API}/documents/{doc['id']}/export", {"format": "docx"}).status_code == 400


def test_delete_document_removes_snapshots(ac, doc):
    patch(ac, doc, 1, content=body())
    assert ac.delete(f"{API}/documents/{doc['id']}").status_code == 204
    assert not Document.objects.exists() and not Snapshot.objects.exists()
