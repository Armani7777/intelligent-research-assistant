import csv
import io
from datetime import UTC, datetime

import pytest

from apps.library import formats
from apps.library.models import Collection, ImportBatch, LibraryItem, Note
from apps.papers.dto import AuthorDTO, PaperDTO
from apps.papers.models import Paper
from apps.papers.services import upsert_paper

API = "/api/v1"


def make_paper(title="Dense Passage Retrieval", doi="10.18653/v1/2020.emnlp-main.550", arxiv=None, year=2020):
    ids = {"openalex": f"W{abs(hash(title)) % 10**9}"}
    if doi:
        ids["doi"] = doi
    if arxiv:
        ids["arxiv"] = arxiv
    paper, _ = upsert_paper(
        PaperDTO(
            provider="openalex",
            external_id=ids["openalex"],
            title=title,
            authors=[AuthorDTO(name="Vladimir Karpukhin"), AuthorDTO(name="Barlas Oguz")],
            publication_year=year,
            venue="EMNLP",
            type="article",
            identifiers=ids,
            raw={},
            licence="CC0",
            retrieved_at=datetime(2026, 12, 13, tzinfo=UTC),
        )
    )
    return paper


@pytest.fixture
def paper(db):
    return make_paper()


@pytest.fixture
def ac(alice, client_for):
    return client_for(alice)


@pytest.fixture
def bc(bob, client_for):
    return client_for(bob)


def save(client, paper, **extra):
    return client.post(f"{API}/library/items", {"paper_id": str(paper.id), **extra}, format="json")


# ---- saving ------------------------------------------------------------------------------------


def test_save_is_idempotent(ac, paper):
    r1, r2 = save(ac, paper), save(ac, paper)
    assert r1.status_code == 201 and r2.status_code == 200
    assert r1.json()["id"] == r2.json()["id"]
    assert r1.json()["status"] == "to_read"
    assert r1.json()["paper"]["doi"] == "10.18653/v1/2020.emnlp-main.550"
    assert LibraryItem.objects.count() == 1


def test_save_into_project_and_collection(ac, paper):
    pid = ac.post(f"{API}/projects", {"title": "RAG survey"}, format="json").json()["id"]
    cid = ac.post(f"{API}/library/collections", {"name": "Retrieval"}, format="json").json()["id"]
    item = save(ac, paper, project_id=pid, collection_id=cid).json()
    assert item["projects"] == [{"id": pid, "name": "RAG survey"}]
    assert item["collections"][0]["id"] == cid
    assert ac.get(f"{API}/library/items", {"project": pid}).json()["total"] == 1
    assert ac.get(f"{API}/library/items", {"collection": cid}).json()["total"] == 1
    assert ac.get(f"{API}/library/items", {"collection": "none"}).json()["total"] == 0


def test_unknown_paper_is_404(ac, db):
    r = ac.post(f"{API}/library/items", {"paper_id": "00000000-0000-0000-0000-000000000000"}, format="json")
    assert r.status_code == 404 and r.json()["error"]["code"] == "not_found"


def test_bulk_save(ac, db):
    papers = [make_paper(title=f"Paper {i}", doi=f"10.1/{i}") for i in range(3)]
    r = ac.post(f"{API}/library/items/bulk-save", {"paper_ids": [str(p.id) for p in papers]}, format="json")
    assert r.json()["saved"] == 3 and r.json()["created"] == 3
    r = ac.post(f"{API}/library/items/bulk-save", {"paper_ids": [str(p.id) for p in papers]}, format="json")
    assert r.json()["created"] == 0


def test_search_results_carry_library_item_id(ac, alice, db, tmp_path):
    from pathlib import Path

    from apps.papers.corpus import import_corpus

    sample = (Path(__file__).parent / "fixtures" / "corpus_sample.jsonl").read_text().splitlines()[0]
    f = tmp_path / "c.jsonl"
    f.write_text(sample + "\n")
    import_corpus(f, name="t")
    p = Paper.objects.get(title__startswith="GRASP")
    item_id = save(ac, p).json()["id"]
    res = ac.get(f"{API}/papers/search", {"q": "GRASP graph retrieval", "source": "local"}).json()["results"]
    assert res[0]["library_item_id"] == item_id
    assert ac.get(f"{API}/papers/{p.id}").json()["library_item_id"] == item_id


# ---- organising --------------------------------------------------------------------------------


def test_patch_status_tags_collections(ac, paper):
    item = save(ac, paper).json()
    cid = ac.post(f"{API}/library/collections", {"name": "Core"}, format="json").json()["id"]
    r = ac.patch(
        f"{API}/library/items/{item['id']}",
        {"status": "reading", "tags": ["RAG", "rag ", "baseline"], "collection_ids": [cid]},
        format="json",
    )
    assert r.status_code == 200
    body = r.json()
    assert body["status"] == "reading"
    assert [t["name"] for t in body["tags"]] == ["baseline", "RAG"]  # case-insensitive dedupe
    tags = ac.get(f"{API}/library/tags").json()
    assert {t["name"]: t["item_count"] for t in tags} == {"baseline": 1, "RAG": 1}


def test_bulk_actions(ac, db):
    papers = [make_paper(title=f"P{i}", doi=f"10.2/{i}") for i in range(3)]
    ids = ac.post(f"{API}/library/items/bulk-save", {"paper_ids": [str(p.id) for p in papers]}, format="json").json()[
        "item_ids"
    ]
    cid = ac.post(f"{API}/library/collections", {"name": "Batch"}, format="json").json()["id"]
    post = lambda action, value="": ac.post(  # noqa: E731
        f"{API}/library/items/bulk", {"item_ids": ids, "action": action, "value": value}, format="json"
    )
    assert post("set_status", "read").json() == {"affected": 3}
    assert post("add_tag", "survey").status_code == 200
    assert post("add_to_collection", cid).status_code == 200
    assert ac.get(f"{API}/library/items", {"collection": cid, "status": "read"}).json()["total"] == 3
    tag = ac.get(f"{API}/library/tags").json()[0]
    assert post("remove_tag", tag["id"]).status_code == 200
    assert post("set_status", "bogus").status_code == 400
    assert post("add_to_collection").status_code == 400
    assert post("delete").json() == {"affected": 3}
    assert ac.get(f"{API}/library/items").json()["total"] == 0
    assert Paper.objects.count() == 3  # public papers stay


def test_collection_tree_cycle_and_delete_keeps_items(ac, paper):
    a = ac.post(f"{API}/library/collections", {"name": "A"}, format="json").json()
    b = ac.post(f"{API}/library/collections", {"name": "B", "parent_id": a["id"]}, format="json").json()
    assert ac.post(f"{API}/library/collections", {"name": "a"}, format="json").status_code == 400  # dup, any case
    r = ac.patch(f"{API}/library/collections/{a['id']}", {"parent_id": b["id"]}, format="json")
    assert r.status_code == 400 and "parent_id" in r.json()["error"]["fields"]
    item = save(ac, paper, collection_id=b["id"]).json()
    assert ac.delete(f"{API}/library/collections/{a['id']}").status_code == 204
    assert Collection.objects.count() == 0
    assert ac.get(f"{API}/library/items/{item['id']}").json()["collections"] == []


def test_list_search_sort_paginate(ac, db):
    for i in range(12):
        save(ac, make_paper(title=f"Graph paper {i:02d}", doi=f"10.3/{i}", year=2000 + i))
    r = ac.get(f"{API}/library/items", {"q": "graph", "sort": "title", "per_page": 10, "page": 2}).json()
    assert r["total"] == 12 and [x["paper"]["title"] for x in r["results"]] == ["Graph paper 10", "Graph paper 11"]
    assert ac.get(f"{API}/library/items", {"sort": "year"}).json()["results"][0]["paper"]["year"] == 2011
    assert ac.get(f"{API}/library/items", {"q": "karpukhin"}).json()["total"] == 12  # author match


def test_summary(ac, paper):
    item = save(ac, paper).json()
    ac.post(f"{API}/notes", {"body": "x", "library_item_id": item["id"]}, format="json")
    s = ac.get(f"{API}/library/summary").json()
    assert s == {"total": 1, "by_status": {"to_read": 1, "reading": 0, "read": 0}, "notes": 1, "collections": 0}


# ---- notes -------------------------------------------------------------------------------------


def test_notes_crud_and_filters(ac, paper):
    item = save(ac, paper).json()
    pid = ac.post(f"{API}/projects", {"title": "P"}, format="json").json()["id"]
    n = ac.post(
        f"{API}/notes",
        {"title": "Key idea", "body": "Dual encoders.", "library_item_id": item["id"], "project_id": pid},
        format="json",
    )
    assert n.status_code == 201
    note = n.json()
    assert note["paper"]["title"] == paper.title and note["project_title"] == "P"
    assert ac.get(f"{API}/notes", {"library_item": item["id"]}).json()[0]["id"] == note["id"]
    assert ac.get(f"{API}/notes", {"project": pid}).json()[0]["id"] == note["id"]
    assert ac.get(f"{API}/library/items/{item['id']}").json()["note_count"] == 1
    r = ac.patch(f"{API}/notes/{note['id']}", {"body": "Edited", "project_id": None}, format="json")
    assert r.json()["body"] == "Edited" and r.json()["project_id"] is None
    assert ac.post(f"{API}/notes", {"body": ""}, format="json").status_code == 400
    assert ac.post(f"{API}/notes", {"body": "x" * 20001}, format="json").status_code == 400
    assert ac.delete(f"{API}/notes/{note['id']}").status_code == 204
    assert Note.objects.count() == 0


def test_deleting_item_keeps_note(ac, paper):
    item = save(ac, paper).json()
    nid = ac.post(f"{API}/notes", {"body": "keep me", "library_item_id": item["id"]}, format="json").json()["id"]
    ac.delete(f"{API}/library/items/{item['id']}")
    assert ac.get(f"{API}/notes/{nid}").json()["library_item_id"] is None


# ---- formats -----------------------------------------------------------------------------------

BIB = r"""
@article{karpukhin2020,
  title = {Dense {Passage} Retrieval for Open-Domain Question Answering},
  author = {Karpukhin, Vladimir and Oguz, Barlas},
  year = {2020}, journal = {EMNLP}, doi = {https://doi.org/10.18653/V1/2020.EMNLP-MAIN.550}
}
@inproceedings{lewis2020,
  title = {Retrieval-Augmented Generation for Knowledge-Intensive {NLP} Tasks},
  author = {Lewis, Patrick and Perez, Ethan}, year = 2020, eprint = {2005.11401}, archivePrefix = {arXiv},
  booktitle = {NeurIPS}
}
@misc{dupe, title = {Retrieval-augmented generation for knowledge-intensive NLP tasks}, year = {2020}}
@misc{notitle, author = {Nobody}, year = {2001}}
@misc{schrodinger, title = {Schr\"odinger's {B}ib \& co}, author = {M\"uller, Anna}, year = {1999}}
"""


def test_parse_bibtex():
    es = formats.parse("bibtex", BIB)
    assert [e["key"] for e in es] == ["karpukhin2020", "lewis2020", "dupe", "notitle", "schrodinger"]
    assert es[0]["doi"] == "10.18653/v1/2020.emnlp-main.550"
    assert es[0]["authors"] == ["Karpukhin, Vladimir", "Oguz, Barlas"]
    assert es[1]["arxiv_id"] == "2005.11401" and es[1]["venue"] == "NeurIPS"
    assert es[3]["error"] == "Missing title."
    assert es[4]["title"] == "Schrödinger's Bib & co" and es[4]["authors"] == ["Müller, Anna"]


def test_parse_errors():
    for fmt, text in [("bibtex", ""), ("bibtex", "not bibtex at all"), ("csv", "a,b\n1,2\n")]:
        with pytest.raises(formats.ImportFormatError):
            formats.parse(fmt, text)


def test_parse_ris_and_csv():
    ris = (
        "TY  - JOUR\nTI  - Hello RIS\nAU  - Doe, Jane\nAU  - Roe, R\nPY  - 2019///\n"
        "DO  - 10.1/X\nJO  - Nature\nER  - \n"
    )
    (e,) = formats.parse("ris", ris)
    assert (e["title"], e["authors"], e["year"], e["doi"], e["venue"]) == (
        "Hello RIS",
        ["Doe, Jane", "Roe, R"],
        2019,
        "10.1/x",
        "Nature",
    )
    (c,) = formats.parse("csv", "﻿Title,Authors,Year,DOI\nA CSV paper,Doe J; Roe R,2018,10.5/y\n")
    assert c["authors"] == ["Doe J", "Roe R"] and c["year"] == 2018 and c["doi"] == "10.5/y"


def _rec(**k):
    base = {
        "title": "T",
        "authors": [],
        "year": None,
        "venue": "",
        "doi": None,
        "arxiv_id": None,
        "type": "",
        "abstract": "",
        "url": "",
        "status": "to_read",
        "tags": [],
    }
    return {**base, **k}


def test_bibtex_export_escapes_and_round_trips():
    recs = [
        _rec(
            title="Costs & 100% of $x_1 {braces}",
            authors=["Müller, Anna"],
            year=2020,
            doi="10.1/a",
            type="article",
            venue="J. #1",
        ),
        _rec(title="Costs again", authors=["Müller, Anna"], year=2020, arxiv_id="2005.11401"),
    ]
    out = formats.to_bibtex(recs)
    assert r"\&" in out and r"\%" in out and r"\$" in out and r"\_" in out and r"\{braces\}" in out
    assert "@article{muller2020costs," in out and "@misc{muller2020costsb," in out
    back = formats.parse("bibtex", out)
    assert back[0]["title"] == "Costs & 100% of $x_1 {braces}"
    assert back[0]["doi"] == "10.1/a" and back[1]["arxiv_id"] == "2005.11401"
    assert back[0]["authors"] == ["Müller, Anna"]


def test_ris_export_round_trips():
    recs = [_rec(title="Line\nbreak", authors=["A, B", "C, D"], year=2001, doi="10.9/z", abstract="abs")]
    back = formats.parse("ris", formats.to_ris(recs))
    assert back[0]["title"] == "Line break" and back[0]["authors"] == ["A, B", "C, D"] and back[0]["doi"] == "10.9/z"


def test_csv_export_blocks_formula_injection():
    out = formats.to_csv([_rec(title='=HYPERLINK("http://evil")', authors=["+cmd"], tags=["@x"])])
    row = list(csv.DictReader(io.StringIO(out)))[0]
    assert row["title"].startswith("'=") and row["authors"] == "'+cmd" and row["tags"] == "'@x"


# ---- import flow -------------------------------------------------------------------------------


def test_import_preview_and_commit(ac, alice, paper):
    r = ac.post(f"{API}/library/imports", {"format": "bibtex", "filename": "refs.bib", "content": BIB}, format="json")
    assert r.status_code == 201
    prev = r.json()
    st = [e["status"] for e in prev["entries"]]
    assert st == ["new", "new", "duplicate_in_file", "error", "new"]
    assert prev["entries"][0]["paper_id"] == str(paper.id)  # DOI matched a known public paper
    assert prev["counts"] == {"new": 3, "duplicate_in_library": 0, "duplicate_in_file": 1, "error": 1}
    pid = ac.post(f"{API}/projects", {"title": "Imported"}, format="json").json()["id"]
    rep = ac.post(f"{API}/library/imports/{prev['id']}/commit", {"skip": [4], "project_id": pid}, format="json").json()
    assert rep["created_papers"] == 1 and rep["linked_existing"] == 1 and rep["skipped"] == 3
    assert ac.get(f"{API}/library/items", {"project": pid}).json()["total"] == 2
    private = Paper.objects.get(title__startswith="Retrieval-Augmented")
    assert private.owner_workspace == alice.workspace and private.identifiers.count() == 0
    assert private.private_identifiers == {"arxiv": "2005.11401"}
    paper.refresh_from_db()
    assert paper.title == "Dense Passage Retrieval"  # the import never rewrites public metadata
    again = ac.post(f"{API}/library/imports/{prev['id']}/commit", {}, format="json")
    assert again.status_code == 400
    # Re-importing the same file now reports library duplicates (by id and by title+year).
    prev2 = ac.post(f"{API}/library/imports", {"format": "bibtex", "content": BIB}, format="json").json()
    assert [e["status"] for e in prev2["entries"]][:2] == ["duplicate_in_library", "duplicate_in_library"]


def test_import_rejects_bad_input(ac, db):
    r = ac.post(f"{API}/library/imports", {"format": "bibtex", "content": "nothing here"}, format="json")
    assert r.status_code == 400 and "content" in r.json()["error"]["fields"]
    r = ac.post(f"{API}/library/imports", {"format": "docx", "content": "x"}, format="json")
    assert r.status_code == 400


def test_export_endpoint(ac, paper):
    item = save(ac, paper).json()
    ac.patch(f"{API}/library/items/{item['id']}", {"tags": ["core"]}, format="json")
    r = ac.get(f"{API}/library/export", {"format": "bibtex"})
    assert r.status_code == 200 and r["Content-Type"].startswith("application/x-bibtex")
    assert 'filename="library.bib"' in r["Content-Disposition"]
    assert "doi = {10.18653/v1/2020.emnlp-main.550}" in r.content.decode()
    r = ac.get(f"{API}/library/export", {"format": "csv", "ids": item["id"]})
    assert "core" in r.content.decode()
    r = ac.get(f"{API}/library/export", {"format": "ris"})
    assert "DO  - 10.18653/v1/2020.emnlp-main.550" in r.content.decode()


def test_export_import_round_trip_through_api(ac, bc, paper):
    save(ac, paper)
    bib = ac.get(f"{API}/library/export", {"format": "bibtex"}).content.decode()
    prev = bc.post(f"{API}/library/imports", {"format": "bibtex", "content": bib}, format="json").json()
    assert prev["entries"][0]["status"] == "new" and prev["entries"][0]["paper_id"] == str(paper.id)


# ---- isolation ---------------------------------------------------------------------------------


@pytest.fixture
def alice_world(ac, alice, paper):
    item = save(ac, paper).json()
    coll = ac.post(f"{API}/library/collections", {"name": "Secret"}, format="json").json()
    ac.patch(f"{API}/library/items/{item['id']}", {"tags": ["private-tag"]}, format="json")
    tag = ac.get(f"{API}/library/tags").json()[0]
    note = ac.post(f"{API}/notes", {"body": "secret", "library_item_id": item["id"]}, format="json").json()
    project = ac.post(f"{API}/projects", {"title": "A"}, format="json").json()
    imp = ac.post(f"{API}/library/imports", {"format": "bibtex", "content": BIB}, format="json").json()
    return {
        "item": item["id"],
        "coll": coll["id"],
        "tag": tag["id"],
        "note": note["id"],
        "project": project["id"],
        "import": imp["id"],
        "paper": str(paper.id),
    }


ISOLATION_CASES = [
    ("get", "library/items/{item}", None),
    ("patch", "library/items/{item}", {"status": "read"}),
    ("delete", "library/items/{item}", None),
    ("post", "library/items/bulk", {"item_ids": ["{item}"], "action": "delete"}),
    ("patch", "library/collections/{coll}", {"name": "mine"}),
    ("delete", "library/collections/{coll}", None),
    ("delete", "library/tags/{tag}", None),
    ("get", "notes/{note}", None),
    ("patch", "notes/{note}", {"body": "pwned"}),
    ("delete", "notes/{note}", None),
    ("post", "library/imports/{import}/commit", {}),
    ("get", "library/items?collection={coll}", None),
    ("get", "library/items?tag={tag}", None),
    ("get", "library/items?project={project}", None),
    ("get", "notes?library_item={item}", None),
    ("get", "notes?project={project}", None),
    ("get", "library/export?format=csv&ids={item}", None),
    ("get", "library/export?format=csv&collection={coll}", None),
    ("post", "library/items", {"paper_id": "{paper}", "collection_id": "{coll}"}),
    ("post", "library/items", {"paper_id": "{paper}", "project_id": "{project}"}),
    ("post", "notes", {"body": "x", "library_item_id": "{item}"}),
    ("post", "notes", {"body": "x", "project_id": "{project}"}),
    ("post", "library/collections", {"name": "x", "parent_id": "{coll}"}),
]


def _fill(v, w):
    if isinstance(v, str):
        return v.format(**w)
    if isinstance(v, list):
        return [_fill(x, w) for x in v]
    if isinstance(v, dict):
        return {k: _fill(x, w) for k, x in v.items()}
    return v


@pytest.mark.parametrize("method,path,body", ISOLATION_CASES)
def test_foreign_library_objects_are_404(bc, alice_world, method, path, body):
    url = f"{API}/" + path.format(**alice_world)
    args = {"format": "json", "data": _fill(body, alice_world)} if body is not None else {}
    r = getattr(bc, method)(url, **args)
    assert r.status_code == 404, (method, path, r.status_code)
    assert r.json()["error"]["code"] == "not_found"


def test_bob_sees_nothing_of_alice(bc, ac, alice_world):
    assert bc.get(f"{API}/library/items").json()["total"] == 0
    assert bc.get(f"{API}/library/collections").json() == []
    assert bc.get(f"{API}/library/tags").json() == []
    assert bc.get(f"{API}/notes").json() == []
    assert bc.get(f"{API}/library/summary").json()["total"] == 0
    assert bc.get(f"{API}/library/export", {"format": "csv"}).content.decode().count("\n") == 1  # header only
    # Alice's state is untouched by Bob's attempts.
    assert ac.get(f"{API}/library/items/{alice_world['item']}").status_code == 200


def test_private_imported_paper_is_invisible_to_others(ac, bc, alice_world):
    ac.post(f"{API}/library/imports/{alice_world['import']}/commit", {}, format="json")
    private = Paper.objects.filter(owner_workspace__isnull=False).first()
    assert private is not None
    assert ac.get(f"{API}/papers/{private.id}").status_code == 200
    assert bc.get(f"{API}/papers/{private.id}").status_code == 404
    assert bc.post(f"{API}/library/items", {"paper_id": str(private.id)}, format="json").status_code == 404
    assert ImportBatch.objects.count() == 1


def test_anonymous_is_rejected(client, db):
    for url in ("library/items", "library/collections", "notes", "library/summary", "library/export?format=csv"):
        assert client.get(f"{API}/{url}").status_code in (401, 403)
