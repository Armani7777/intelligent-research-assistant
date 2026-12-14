"""Citation edges reported by providers (public, like papers) and per-workspace saved graph snapshots."""

import uuid

from django.db import models

from apps.accounts.models import Workspace
from apps.library.models import LibraryItem
from apps.papers.models import Paper
from apps.projects.models import Project


class CitationEdge(models.Model):
    """`citing` lists `cited` among its references, according to `provider` at `retrieved_at`."""

    citing = models.ForeignKey(Paper, on_delete=models.CASCADE, related_name="references_out")
    cited = models.ForeignKey(Paper, on_delete=models.CASCADE, related_name="citations_in")
    provider = models.CharField(max_length=32)
    retrieved_at = models.DateTimeField()

    class Meta:
        constraints = [models.UniqueConstraint(fields=["citing", "cited", "provider"], name="unique_citation_edge")]


class SavedGraph(models.Model):
    class Direction(models.TextChoices):
        BOTH = "both"
        REFERENCES = "references"
        CITATIONS = "citations"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    workspace = models.ForeignKey(Workspace, on_delete=models.CASCADE, related_name="graphs")
    project = models.ForeignKey(Project, on_delete=models.CASCADE, related_name="graphs")
    title = models.CharField(max_length=200)
    seed_item = models.ForeignKey(LibraryItem, on_delete=models.SET_NULL, null=True, related_name="+")
    seed_paper = models.ForeignKey(Paper, on_delete=models.SET_NULL, null=True, related_name="+")
    direction = models.CharField(max_length=12, choices=Direction.choices)
    limit = models.PositiveSmallIntegerField()
    node_ids = models.JSONField()  # [paper uuid] with relation: [{"paper_id", "relation"}]
    created_at = models.DateTimeField(auto_now_add=True)
