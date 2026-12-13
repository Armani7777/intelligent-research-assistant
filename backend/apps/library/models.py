"""Private library: what a workspace saved, how it is organised, and what the owner wrote about it.

Every row carries (or reaches through a FK) exactly one workspace. Papers themselves are shared public metadata.
"""

import uuid

from django.db import models
from django.db.models.functions import Lower

from apps.accounts.models import Workspace
from apps.papers.models import Paper
from apps.projects.models import Project


class Collection(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    workspace = models.ForeignKey(Workspace, on_delete=models.CASCADE, related_name="collections")
    parent = models.ForeignKey("self", on_delete=models.CASCADE, null=True, blank=True, related_name="children")
    name = models.CharField(max_length=120)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = [Lower("name")]
        constraints = [
            models.UniqueConstraint(
                "workspace", "parent", Lower("name"), name="unique_collection_name", nulls_distinct=False
            ),
            models.CheckConstraint(condition=~models.Q(name=""), name="collection_name_not_empty"),
        ]


class Tag(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    workspace = models.ForeignKey(Workspace, on_delete=models.CASCADE, related_name="tags")
    name = models.CharField(max_length=60)

    class Meta:
        ordering = [Lower("name")]
        constraints = [models.UniqueConstraint("workspace", Lower("name"), name="unique_tag_name")]


class LibraryItem(models.Model):
    class Status(models.TextChoices):
        TO_READ = "to_read"
        READING = "reading"
        READ = "read"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    workspace = models.ForeignKey(Workspace, on_delete=models.CASCADE, related_name="library_items")
    paper = models.ForeignKey(Paper, on_delete=models.PROTECT, related_name="library_items")
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.TO_READ)
    collections = models.ManyToManyField(Collection, related_name="items", blank=True)
    tags = models.ManyToManyField(Tag, related_name="items", blank=True)
    projects = models.ManyToManyField(Project, related_name="library_items", blank=True)
    added_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["workspace", "paper"], name="unique_library_paper")]
        indexes = [models.Index(fields=["workspace", "-added_at"]), models.Index(fields=["workspace", "status"])]


class Note(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    workspace = models.ForeignKey(Workspace, on_delete=models.CASCADE, related_name="notes")
    project = models.ForeignKey(Project, on_delete=models.SET_NULL, null=True, blank=True, related_name="notes")
    library_item = models.ForeignKey(
        LibraryItem, on_delete=models.SET_NULL, null=True, blank=True, related_name="notes"
    )
    title = models.CharField(max_length=200, blank=True, default="")
    body = models.TextField(max_length=20000)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        indexes = [models.Index(fields=["workspace", "-updated_at"])]


class ImportBatch(models.Model):
    class State(models.TextChoices):
        PREVIEW = "preview"
        COMMITTED = "committed"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    workspace = models.ForeignKey(Workspace, on_delete=models.CASCADE, related_name="imports")
    format = models.CharField(max_length=8)
    filename = models.CharField(max_length=255, blank=True, default="")
    state = models.CharField(max_length=16, choices=State.choices, default=State.PREVIEW)
    entries = models.JSONField()  # parsed, normalised entries with their preview status
    report = models.JSONField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    committed_at = models.DateTimeField(null=True, blank=True)
