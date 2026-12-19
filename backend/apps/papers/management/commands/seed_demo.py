"""Demo account for presentations: `python manage.py seed_demo [--reset] [--no-pdfs]`.

Creates demo@example.com with one thesis project, 11 real papers (OpenAlex records, CC0, from
apps/papers/fixtures/demo_seed.json), tags, a collection, notes, open-access arXiv PDFs (downloaded from arxiv.org,
skipped when offline), a literature review with decisions and extraction columns, and a draft with citations.
Everything goes through the public API, so the data is exactly what a user could have created by hand.
AlphaFold is in the project on purpose, as an off-topic paper to exclude in the review.
"""

import json
import uuid
from datetime import UTC, datetime
from pathlib import Path

import httpx
from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management.base import BaseCommand, CommandError
from rest_framework.test import APIClient

from apps.accounts.services import register_user
from apps.papers.providers.openalex import to_dto
from apps.papers.services import upsert_paper

EMAIL = "demo@example.com"
PASSWORD = "Demo-predefence-2026"  # noqa: S105 - local demo account, printed on purpose
FIXTURE = Path(__file__).resolve().parents[2] / "fixtures" / "demo_seed.json"

# title prefix -> (in project?, tags, arXiv id for the open-access PDF)
PLAN = {
    "Content-Based Citation Recommendation": (True, ["must-cite", "method"], None),
    "Context-aware citation recommendation": (True, ["method"], None),
    "Citation recommendation: approaches and datasets": (True, ["survey"], None),
    "SPECTER": (True, ["method", "must-cite"], "2004.07180"),
    "Sentence-BERT": (True, ["embeddings"], "1908.10084"),
    "Dense Passage Retrieval": (True, ["embeddings", "must-cite"], "2004.04906"),
    "Highly accurate protein structure prediction": (True, ["off-topic test"], None),
    "BERT": (False, ["background"], None),
    "ColBERT": (False, ["background"], None),
    "The Probabilistic Relevance Framework": (False, ["background", "bm25"], None),
    "Retrieval-Augmented Generation": (False, ["background"], "2005.11401"),
}


class Command(BaseCommand):
    help = "Create the demo account and its data (for presentations)."

    def add_arguments(self, parser):
        parser.add_argument("--reset", action="store_true", help="Delete the demo account first.")
        parser.add_argument("--no-pdfs", action="store_true", help="Do not download arXiv PDFs.")

    def handle(self, *args, **opts):
        User = get_user_model()
        old = User.objects.filter(email=EMAIL).first()
        if old and not opts["reset"]:
            self.stdout.write(f"Demo account exists. Log in as {EMAIL} / {PASSWORD} (use --reset to rebuild).")
            return
        if old:
            old.delete()
        user = register_user(email=EMAIL, password=PASSWORD, display_name="Demo")
        c = APIClient(SERVER_NAME="localhost")
        c.force_authenticate(user)
        data = json.loads(FIXTURE.read_text())

        def call(method, url, body=None, ok=(200, 201), **kw):
            r = getattr(c, method)(f"/api/v1{url}", body, format=kw.pop("fmt", "json"), **kw)
            if r.status_code not in ok:
                raise CommandError(f"{method.upper()} {url} -> {r.status_code}: {r.content[:300]!r}")
            return r.json() if r.content else None

        project = call("post", "/projects", data["project"])
        background = call("post", "/library/collections", {"name": "Retrieval background"})
        now = datetime.now(UTC)
        items: dict[str, dict] = {}
        for w in data["results"]:
            key = next(k for k in PLAN if w["title"].startswith(k))
            in_project, tags, _ = PLAN[key]
            paper, _ = upsert_paper(to_dto(w, now))
            body = {"paper_ids": [str(paper.id)]}
            body |= {"project_id": project["id"]} if in_project else {"collection_id": background["id"]}
            item_id = call("post", "/library/items/bulk-save", body)["item_ids"][0]
            call("patch", f"/library/items/{item_id}", {"tags": tags, "status": "read" if in_project else "to_read"})
            items[key] = {"id": item_id, "paper_id": str(paper.id)}
        self.stdout.write(f"Library: {len(items)} papers, project '{project['title']}'")

        # Open-access PDFs (arXiv). Parsing runs in the Celery worker.
        pdfs = 0
        if not opts["no_pdfs"]:
            for key, (_, _, arxiv) in PLAN.items():
                if not arxiv:
                    continue
                try:
                    r = httpx.get(f"https://arxiv.org/pdf/{arxiv}", follow_redirects=True, timeout=60,
                                  headers={"User-Agent": "ira-demo-seed"})  # fmt: skip
                    r.raise_for_status()
                except httpx.HTTPError as e:
                    self.stdout.write(self.style.WARNING(f"PDF {arxiv} skipped: {e}"))
                    continue
                f = SimpleUploadedFile(f"{arxiv}.pdf", r.content, content_type="application/pdf")
                call("post", f"/library/items/{items[key]['id']}/files", {"file": f}, fmt="multipart")
                pdfs += 1
        self.stdout.write(f"PDFs attached: {pdfs}")

        call("post", "/notes", {
            "title": "Why this thesis",
            "body": "Search engines rank by similarity to a query. A student needs the papers that are missing from "
                    "an existing bibliography: same problem, linked by citations, not just the same words.",
            "project_id": project["id"],
        })  # fmt: skip
        call("post", "/notes", {
            "title": "SPECTER: what to reuse",
            "body": "Citation-informed document embeddings. Compare with our text channel (BM25 + bge-small).",
            "library_item_id": items["SPECTER"]["id"],
        })  # fmt: skip

        review = call("post", f"/projects/{project['id']}/reviews", {
            "title": "Citation recommendation methods",
            "question": "Which approaches recommend missing citations for a draft, and on which data?",
            "criteria": "Include: citation or literature recommendation, or a component we use (text or graph). "
                        "Exclude: unrelated domains.",
        })  # fmt: skip
        call("post", f"/reviews/{review['id']}/entries", {"from_project": True})
        signals = ["text", "graph", "text + graph", "survey"]
        kind = call(
            "post", f"/reviews/{review['id']}/columns", {"name": "Signal", "kind": "choice", "choices": signals}
        )
        entries = {e["item"]["title"]: e for e in call("get", f"/reviews/{review['id']}/entries")}
        decisions = {
            "Content-Based Citation Recommendation": ("included", "text"),
            "Context-aware citation recommendation": ("included", "text"),
            "Citation recommendation: approaches and datasets": ("included", "survey"),
            "SPECTER": ("included", "text + graph"),
            "Sentence-BERT": ("maybe", "text"),
            "Dense Passage Retrieval": ("maybe", "text"),
        }
        for title, e in entries.items():
            key = next(k for k in PLAN if title.startswith(k))
            if key in decisions:
                dec, signal = decisions[key]
                call("patch", f"/review-entries/{e['id']}", {"decision": dec})
                call("put", f"/review-entries/{e['id']}/cells/{kind['id']}", {"value": signal})
            else:
                call("patch", f"/review-entries/{e['id']}", {"decision": "excluded", "reason": "Off-topic"})

        doc = call(
            "post", f"/projects/{project['id']}/documents", {"title": "Related work (draft)", "citation_style": "ieee"}
        )

        def cite(*keys):
            refs = [{"item_id": items[k]["id"]} for k in keys]
            return {"type": "citation", "attrs": {"id": str(uuid.uuid4()), "items": refs}}

        def para(*parts):
            return {"type": "paragraph",
                    "content": [p if isinstance(p, dict) else {"type": "text", "text": p} for p in parts]}  # fmt: skip

        content = {"type": "doc", "content": [
            {"type": "heading", "attrs": {"level": 2}, "content": [{"type": "text", "text": "Related work"}]},
            para("Citation recommendation has been studied with text similarity ",
                 cite("Content-Based Citation Recommendation", "Context-aware citation recommendation"),
                 " and surveyed in ", cite("Citation recommendation: approaches and datasets"), "."),
            para("Document embeddings trained with citations ", cite("SPECTER"),
                 " and sentence embeddings ", cite("Sentence-BERT"),
                 " capture topical similarity, while dense retrieval ", cite("Dense Passage Retrieval"),
                 " shows that learned representations can outperform BM25 ",
                 cite("The Probabilistic Relevance Framework"), "."),
            para("Our model adds citation-graph evidence from the papers a student has already collected."),
        ]}  # fmt: skip
        call("patch", f"/documents/{doc['id']}", {"base_revision": doc["revision"], "content": content})

        self.stdout.write(self.style.SUCCESS(f"Demo ready. Log in as {EMAIL} / {PASSWORD}"))
