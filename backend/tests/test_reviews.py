import csv
import io

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile

from tests.test_files import PDFS
from tests.test_library import make_paper, save

API = "/api/v1"


@pytest.fixture(autouse=True)
def private_root(settings, tmp_path):
    settings.PRIVATE_MEDIA_ROOT = tmp_path / "files"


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
def items(ac, project):
    out = []
    for i, t in enumerate(["Dense Passage Retrieval", "ColBERT", "=HYPERLINK(evil)"]):
        out.append(save(ac, make_paper(title=t, doi=f"10.1/{i}"), project_id=project["id"]).json())
    return out


@pytest.fixture
def review(ac, project):
    return ac.post(f"{API}/projects/{project['id']}/reviews", {"title": "Retrieval review"}, format="json").json()


def entries(c, r, **q):
    return c.get(f"{API}/reviews/{r['id']}/entries", q).json()


def test_create_from_project_and_counts(ac, review, items):
    assert review["exclusion_reasons"][0] == "Off-topic" and review["counts"]["total"] == 0
    r = ac.post(f"{API}/reviews/{review['id']}/entries", {"from_project": True}, format="json").json()
    assert r == {"added": 3, "skipped": 0}
    again = ac.post(f"{API}/reviews/{review['id']}/entries", {"item_ids": [items[0]["id"]]}, format="json").json()
    assert again == {"added": 0, "skipped": 1}
    es = entries(ac, review)
    assert [e["item"]["title"] for e in es] == ["Dense Passage Retrieval", "ColBERT", "=HYPERLINK(evil)"]
    assert all(e["decision"] == "pending" for e in es)


def test_screening_rules(ac, review, items):
    ac.post(f"{API}/reviews/{review['id']}/entries", {"from_project": True}, format="json")
    e = entries(ac, review)[0]
    url = f"{API}/review-entries/{e['id']}"
    bad = ac.patch(url, {"decision": "excluded"}, format="json")
    assert bad.status_code == 400 and "why" in bad.json()["error"]["fields"]["reason"][0]
    assert ac.patch(url, {"decision": "excluded", "reason": "Made up"}, format="json").status_code == 400
    ok = ac.patch(url, {"decision": "excluded", "reason": "Off-topic", "note": "About QA only"}, format="json").json()
    assert ok["decided_at"] and ok["reason"] == "Off-topic"
    inc = ac.patch(url, {"decision": "included"}, format="json").json()
    assert inc["reason"] == "" and inc["note"] == "About QA only"
    back = ac.patch(url, {"decision": "pending"}, format="json").json()
    assert back["decided_at"] is None
    ac.patch(url, {"decision": "excluded", "reason": "Duplicate"}, format="json")
    counts = ac.get(f"{API}/reviews/{review['id']}").json()["counts"]
    assert counts == {
        "total": 3,
        "pending": 2,
        "included": 0,
        "excluded": 1,
        "maybe": 0,
        "excluded_by_reason": {"Duplicate": 1},
    }
    r = ac.patch(f"{API}/reviews/{review['id']}", {"exclusion_reasons": ["Off-topic"]}, format="json")
    assert r.status_code == 400 and r.json()["error"]["code"] == "reason_in_use"
    assert [x["decision"] for x in entries(ac, review, decision="excluded")] == ["excluded"]


def test_columns_and_typed_cells(ac, review, items):
    ac.post(f"{API}/reviews/{review['id']}/entries", {"from_project": True}, format="json")
    e = entries(ac, review)[0]
    num = ac.post(
        f"{API}/reviews/{review['id']}/columns", {"name": "Recall@20", "kind": "number"}, format="json"
    ).json()
    ch = ac.post(
        f"{API}/reviews/{review['id']}/columns",
        {"name": "Dataset", "kind": "choice", "choices": ["NQ", "MS MARCO"]},
        format="json",
    ).json()
    assert ac.post(f"{API}/reviews/{review['id']}/columns", {"name": "dataset"}, format="json").status_code == 400
    assert (
        ac.post(f"{API}/reviews/{review['id']}/columns", {"name": "X", "kind": "choice"}, format="json").status_code
        == 400
    )
    cell = f"{API}/review-entries/{e['id']}/cells"
    assert ac.put(f"{cell}/{num['id']}", {"value": "high"}, format="json").status_code == 400
    assert ac.put(f"{cell}/{num['id']}", {"value": "0,78"}, format="json").json()["value"] == "0.78"
    assert ac.put(f"{cell}/{ch['id']}", {"value": "SQuAD"}, format="json").status_code == 400
    assert ac.put(f"{cell}/{ch['id']}", {"value": "NQ"}, format="json").status_code == 200
    r = ac.patch(f"{API}/review-columns/{num['id']}", {"kind": "text"}, format="json")
    assert r.status_code == 400 and r.json()["error"]["code"] == "column_in_use"
    assert ac.patch(f"{API}/review-columns/{ch['id']}", {"choices": ["MS MARCO"]}, format="json").status_code == 400
    assert ac.put(f"{cell}/{num['id']}", {"value": ""}, format="json").status_code == 204
    got = entries(ac, review)[0]["cells"]
    assert set(got) == {ch["id"]} and got[ch["id"]]["evidence"] is None
    assert ac.delete(f"{API}/review-columns/{ch['id']}").status_code == 204
    assert entries(ac, review)[0]["cells"] == {}


def test_evidence_must_be_this_papers_ready_pdf(ac, review, items, django_capture_on_commit_callbacks):
    ac.post(f"{API}/reviews/{review['id']}/entries", {"from_project": True}, format="json")
    e0, e1 = entries(ac, review)[:2]
    with django_capture_on_commit_callbacks(execute=True):
        f = ac.post(
            f"{API}/library/items/{items[0]['id']}/files",
            {"file": SimpleUploadedFile("a.pdf", (PDFS / "synthetic-text.pdf").read_bytes(), "application/pdf")},
            format="multipart",
        ).json()
    col = ac.post(f"{API}/reviews/{review['id']}/columns", {"name": "Finding"}, format="json").json()
    ev = {"file_id": f["id"], "page": 2, "quote": "dense retrieval improves recall"}
    ok = ac.put(
        f"{API}/review-entries/{e0['id']}/cells/{col['id']}", {"value": "Better recall", "evidence": ev}, format="json"
    )
    assert ok.status_code == 200 and ok.json()["evidence"] == ev
    assert entries(ac, review)[0]["item"]["files"][0]["id"] == f["id"]
    wrong = ac.put(f"{API}/review-entries/{e1['id']}/cells/{col['id']}", {"value": "x", "evidence": ev}, format="json")
    assert wrong.status_code == 400
    past = ac.put(
        f"{API}/review-entries/{e0['id']}/cells/{col['id']}",
        {"value": "x", "evidence": {**ev, "page": 99}},
        format="json",
    )
    assert past.status_code == 400


def test_export_csv_is_injection_safe(ac, review, items):
    ac.post(f"{API}/reviews/{review['id']}/entries", {"from_project": True}, format="json")
    es = entries(ac, review)
    col = ac.post(f"{API}/reviews/{review['id']}/columns", {"name": "Method"}, format="json").json()
    ac.put(f"{API}/review-entries/{es[2]['id']}/cells/{col['id']}", {"value": "+cmd"}, format="json")
    ac.patch(f"{API}/review-entries/{es[1]['id']}", {"decision": "excluded", "reason": "Off-topic"}, format="json")
    r = ac.get(f"{API}/reviews/{review['id']}/export", {"format": "csv"})
    assert r["Content-Type"].startswith("text/csv") and 'filename="retrieval-review.csv"' in r["Content-Disposition"]
    rows = list(csv.reader(io.StringIO(r.content.decode())))
    assert rows[0][:8] == ["title", "authors", "year", "venue", "doi", "decision", "reason", "note"]
    assert rows[0][8:] == ["Method", "Method — evidence"]
    assert rows[2][5:7] == ["excluded", "Off-topic"]
    assert rows[3][0] == "'=HYPERLINK(evil)" and rows[3][8] == "'+cmd"


def test_isolation(ac, bc, review, items, project):
    ac.post(f"{API}/reviews/{review['id']}/entries", {"from_project": True}, format="json")
    e = entries(ac, review)[0]
    col = ac.post(f"{API}/reviews/{review['id']}/columns", {"name": "M"}, format="json").json()
    for url in (
        f"/reviews/{review['id']}",
        f"/reviews/{review['id']}/entries",
        f"/reviews/{review['id']}/columns",
        f"/reviews/{review['id']}/export?format=csv",
    ):
        assert bc.get(API + url).status_code == 404
    assert bc.patch(f"{API}/review-entries/{e['id']}", {"decision": "included"}, format="json").status_code == 404
    assert bc.put(f"{API}/review-entries/{e['id']}/cells/{col['id']}", {"value": "x"}, format="json").status_code == 404
    assert bc.delete(f"{API}/review-columns/{col['id']}").status_code == 404
    assert bc.post(f"{API}/projects/{project['id']}/reviews", {"title": "x"}, format="json").status_code == 404
    assert bc.get(f"{API}/reviews").json() == []
    bob_item = save(bc, make_paper(title="Bob", doi="10.9/bob")).json()
    assert (
        ac.post(f"{API}/reviews/{review['id']}/entries", {"item_ids": [bob_item["id"]]}, format="json").status_code
        == 400
    )
    # Bob's review cannot use Alice's column.
    bp = bc.post(f"{API}/projects", {"title": "B"}, format="json").json()
    br = bc.post(f"{API}/projects/{bp['id']}/reviews", {"title": "B"}, format="json").json()
    bc.post(f"{API}/reviews/{br['id']}/entries", {"item_ids": [bob_item["id"]]}, format="json")
    be = entries(bc, br)[0]
    assert (
        bc.put(f"{API}/review-entries/{be['id']}/cells/{col['id']}", {"value": "x"}, format="json").status_code == 404
    )


def test_deleting_entry_keeps_library_item(ac, review, items):
    ac.post(f"{API}/reviews/{review['id']}/entries", {"from_project": True}, format="json")
    e = entries(ac, review)[0]
    assert ac.delete(f"{API}/review-entries/{e['id']}").status_code == 204
    assert ac.get(f"{API}/library/items/{items[0]['id']}").status_code == 200
    assert ac.delete(f"{API}/reviews/{review['id']}").status_code == 204
    assert ac.get(f"{API}/library/items/{items[1]['id']}").status_code == 200
