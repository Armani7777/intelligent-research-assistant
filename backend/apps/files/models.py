"""Private PDF files attached to library items, their extracted text and the owner's highlights."""

import uuid

from django.contrib.postgres.indexes import GinIndex
from django.contrib.postgres.search import SearchVector, SearchVectorField
from django.db import models

from apps.accounts.models import Workspace
from apps.library.models import LibraryItem


class PaperFile(models.Model):
    class Status(models.TextChoices):
        QUEUED = "queued"
        PROCESSING = "processing"
        READY = "ready"
        NO_TEXT = "no_text"  # opened fine, but no page has extractable text (usually a scan); no OCR is attempted
        FAILED = "failed"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    workspace = models.ForeignKey(Workspace, on_delete=models.CASCADE, related_name="files")
    library_item = models.ForeignKey(LibraryItem, on_delete=models.CASCADE, related_name="files")
    filename = models.CharField(max_length=255)
    size_bytes = models.PositiveBigIntegerField()
    sha256 = models.CharField(max_length=64)
    storage_key = models.CharField(max_length=200)
    page_count = models.PositiveIntegerField(null=True, blank=True)
    text_pages = models.PositiveIntegerField(null=True, blank=True)
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.QUEUED)
    status_detail = models.CharField(max_length=500, blank=True, default="")
    parser = models.CharField(max_length=40, blank=True, default="")
    attempts = models.PositiveSmallIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)
    parsed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["library_item", "sha256"], name="unique_file_per_item")]
        indexes = [models.Index(fields=["workspace", "status"])]


class Chunk(models.Model):
    """A span of extracted text on one page. (file, page, char_start, char_end) is the provenance of any quote."""

    file = models.ForeignKey(PaperFile, on_delete=models.CASCADE, related_name="chunks")
    page = models.PositiveIntegerField()  # 1-based
    index = models.PositiveIntegerField()  # order within the file
    text = models.TextField()
    char_start = models.PositiveIntegerField()  # offsets within the page's extracted text
    char_end = models.PositiveIntegerField()
    search_vector = models.GeneratedField(
        expression=SearchVector("text", config="english"), output_field=SearchVectorField(), db_persist=True
    )

    class Meta:
        ordering = ["index"]
        constraints = [models.UniqueConstraint(fields=["file", "index"], name="unique_chunk_index")]
        indexes = [GinIndex(fields=["search_vector"])]


class Highlight(models.Model):
    class Color(models.TextChoices):
        YELLOW = "yellow"
        GREEN = "green"
        BLUE = "blue"
        PINK = "pink"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    workspace = models.ForeignKey(Workspace, on_delete=models.CASCADE, related_name="highlights")
    file = models.ForeignKey(PaperFile, on_delete=models.CASCADE, related_name="highlights")
    page = models.PositiveIntegerField()
    rects = models.JSONField()
    quote = models.TextField(max_length=5000)
    color = models.CharField(max_length=8, choices=Color.choices, default=Color.YELLOW)
    comment = models.TextField(max_length=5000, blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        indexes = [models.Index(fields=["file", "page"])]
