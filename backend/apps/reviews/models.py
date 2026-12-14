"""Literature review: screening decisions with reasons and a manually filled extraction matrix with evidence."""

import uuid

from django.db import models

from apps.accounts.models import Workspace
from apps.files.models import PaperFile
from apps.library.models import LibraryItem
from apps.projects.models import Project

DEFAULT_REASONS = ["Off-topic", "Wrong study type", "Wrong population or data", "Duplicate", "No full text"]


def default_reasons() -> list[str]:
    return list(DEFAULT_REASONS)


class Review(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    workspace = models.ForeignKey(Workspace, on_delete=models.CASCADE, related_name="reviews")
    project = models.ForeignKey(Project, on_delete=models.CASCADE, related_name="reviews")
    title = models.CharField(max_length=200)
    question = models.TextField(max_length=2000, blank=True, default="")
    criteria = models.TextField(max_length=5000, blank=True, default="")
    exclusion_reasons = models.JSONField(default=default_reasons)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)


class Column(models.Model):
    class Kind(models.TextChoices):
        TEXT = "text"
        NUMBER = "number"
        CHOICE = "choice"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    review = models.ForeignKey(Review, on_delete=models.CASCADE, related_name="columns")
    name = models.CharField(max_length=80)
    kind = models.CharField(max_length=8, choices=Kind.choices, default=Kind.TEXT)
    choices = models.JSONField(default=list, blank=True)
    position = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["position", "id"]
        constraints = [models.UniqueConstraint(fields=["review", "name"], name="unique_review_column_name")]


class Entry(models.Model):
    class Decision(models.TextChoices):
        PENDING = "pending"
        INCLUDED = "included"
        EXCLUDED = "excluded"
        MAYBE = "maybe"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    review = models.ForeignKey(Review, on_delete=models.CASCADE, related_name="entries")
    item = models.ForeignKey(LibraryItem, on_delete=models.CASCADE, related_name="review_entries")
    decision = models.CharField(max_length=10, choices=Decision.choices, default=Decision.PENDING)
    reason = models.CharField(max_length=80, blank=True, default="")
    note = models.TextField(max_length=2000, blank=True, default="")
    decided_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["created_at", "id"]
        constraints = [models.UniqueConstraint(fields=["review", "item"], name="unique_review_item")]


class Cell(models.Model):
    entry = models.ForeignKey(Entry, on_delete=models.CASCADE, related_name="cells")
    column = models.ForeignKey(Column, on_delete=models.CASCADE, related_name="cells")
    value = models.TextField(max_length=5000, blank=True, default="")
    evidence_file = models.ForeignKey(PaperFile, on_delete=models.SET_NULL, null=True, blank=True, related_name="+")
    evidence_page = models.PositiveIntegerField(null=True, blank=True)
    evidence_quote = models.TextField(max_length=1000, blank=True, default="")
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["entry", "column"], name="unique_entry_column")]
