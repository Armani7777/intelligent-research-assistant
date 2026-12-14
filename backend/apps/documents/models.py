"""Writing workspace: documents (ProseMirror JSON), snapshots and per-workspace citation metadata corrections."""

import uuid

from django.db import models

from apps.accounts.models import Workspace
from apps.library.models import LibraryItem
from apps.projects.models import Project


def empty_doc() -> dict:
    return {"type": "doc", "content": [{"type": "paragraph"}]}


class Document(models.Model):
    class Style(models.TextChoices):
        APA = "apa"
        IEEE = "ieee"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    workspace = models.ForeignKey(Workspace, on_delete=models.CASCADE, related_name="documents")
    project = models.ForeignKey(Project, on_delete=models.CASCADE, related_name="documents")
    title = models.CharField(max_length=300)
    content = models.JSONField(default=empty_doc)
    revision = models.PositiveIntegerField(default=1)
    citation_style = models.CharField(max_length=8, choices=Style.choices, default=Style.APA)
    word_count = models.PositiveIntegerField(default=0)
    citation_count = models.PositiveIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        indexes = [models.Index(fields=["workspace", "-updated_at"])]

    def __str__(self) -> str:
        return self.title


class DocumentCitation(models.Model):
    """Derived index of which library items a document cites (rebuilt on every save)."""

    document = models.ForeignKey(Document, on_delete=models.CASCADE, related_name="cited")
    # SET_NULL keeps the record so a deleted source shows up as missing instead of vanishing.
    item = models.ForeignKey(LibraryItem, on_delete=models.SET_NULL, null=True, related_name="document_citations")
    item_ref = models.UUIDField()
    count = models.PositiveIntegerField(default=1)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["document", "item_ref"], name="unique_document_item_ref")]


class Snapshot(models.Model):
    class Kind(models.TextChoices):
        MANUAL = "manual"
        AUTO = "auto"
        BEFORE_RESTORE = "before_restore"
        CONFLICT = "conflict"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    document = models.ForeignKey(Document, on_delete=models.CASCADE, related_name="snapshots")
    revision = models.PositiveIntegerField()
    kind = models.CharField(max_length=16, choices=Kind.choices)
    label = models.CharField(max_length=120, blank=True, default="")
    title = models.CharField(max_length=300)
    content = models.JSONField()
    word_count = models.PositiveIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["document", "-created_at"])]


class CitationMetadata(models.Model):
    """The owner's corrections to how one library item is cited. The shared Paper is never modified."""

    item = models.OneToOneField(LibraryItem, on_delete=models.CASCADE, related_name="citation_metadata")
    overrides = models.JSONField(default=dict)
    updated_at = models.DateTimeField(auto_now=True)
