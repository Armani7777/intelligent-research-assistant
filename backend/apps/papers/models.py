"""Canonical scholarly metadata (public, shared across workspaces) and private search runs."""

import uuid

from django.contrib.postgres.indexes import GinIndex
from django.contrib.postgres.search import SearchVector, SearchVectorField
from django.db import models

from apps.accounts.models import Workspace


class Paper(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    title = models.TextField()
    abstract = models.TextField(blank=True, default="")
    publication_year = models.PositiveSmallIntegerField(null=True, blank=True)
    publication_date = models.DateField(null=True, blank=True)
    type = models.CharField(max_length=64, blank=True, default="")
    venue = models.CharField(max_length=500, blank=True, default="")
    language = models.CharField(max_length=16, blank=True, default="")
    is_oa = models.BooleanField(null=True)
    oa_url = models.URLField(max_length=1000, blank=True, default="")
    cited_by_count = models.PositiveIntegerField(null=True, blank=True)
    authors_total = models.PositiveIntegerField(default=0)
    # Null = public scholarly metadata. Set = a record the owner imported that matched no public paper:
    # visible only to that workspace, never indexed for others, never enriched by providers (D-029).
    owner_workspace = models.ForeignKey(
        Workspace, on_delete=models.CASCADE, null=True, blank=True, related_name="private_papers"
    )
    # Identifiers of a private paper live here, not in PaperIdentifier, so they can never capture a public match.
    private_identifiers = models.JSONField(default=dict, blank=True)
    # Lexical index: PostgreSQL full-text search (english), title weighted above abstract. Not BM25.
    search_vector = models.GeneratedField(
        expression=SearchVector("title", weight="A", config="english")
        + SearchVector("abstract", weight="B", config="english"),
        output_field=SearchVectorField(),
        db_persist=True,
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        indexes = [GinIndex(fields=["search_vector"]), models.Index(fields=["publication_year"])]

    def __str__(self) -> str:
        return self.title[:80]


class PaperIdentifier(models.Model):
    class Scheme(models.TextChoices):
        DOI = "doi"
        ARXIV = "arxiv"
        OPENALEX = "openalex"
        PMID = "pmid"

    paper = models.ForeignKey(Paper, on_delete=models.CASCADE, related_name="identifiers")
    scheme = models.CharField(max_length=16, choices=Scheme.choices)
    value = models.CharField(max_length=300)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["scheme", "value"], name="unique_identifier")]

    def __str__(self) -> str:
        return f"{self.scheme}:{self.value}"


class Authorship(models.Model):
    """Author as listed on one paper. A shared Author entity (disambiguation) is deferred until needed."""

    paper = models.ForeignKey(Paper, on_delete=models.CASCADE, related_name="authorships")
    position = models.PositiveSmallIntegerField()
    name = models.CharField(max_length=300)
    openalex_author_id = models.CharField(max_length=40, blank=True, default="")
    orcid = models.CharField(max_length=40, blank=True, default="")

    class Meta:
        ordering = ["position"]
        constraints = [models.UniqueConstraint(fields=["paper", "position"], name="unique_author_position")]


class PaperSourceRecord(models.Model):
    """Provenance: which provider said what about a paper, and when."""

    paper = models.ForeignKey(Paper, on_delete=models.CASCADE, related_name="source_records")
    provider = models.CharField(max_length=64)
    external_id = models.CharField(max_length=300)
    raw = models.JSONField()
    licence = models.CharField(max_length=120)
    retrieved_at = models.DateTimeField()

    class Meta:
        constraints = [models.UniqueConstraint(fields=["provider", "external_id"], name="unique_source_record")]


class Corpus(models.Model):
    """A locally imported dataset (e.g. the owner's arXiv corpus). Searchable as the 'local' source."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    name = models.CharField(max_length=120, unique=True)
    file_sha256 = models.CharField(max_length=64)
    record_count = models.PositiveIntegerField(default=0)
    imported_at = models.DateTimeField(auto_now_add=True)
    papers = models.ManyToManyField(Paper, related_name="corpora", blank=True)

    def __str__(self) -> str:
        return self.name


class ProviderUsage(models.Model):
    """Daily spend per provider (UTC day), to enforce the free budget before calling."""

    provider = models.CharField(max_length=32)
    day = models.DateField()
    cost_usd = models.DecimalField(max_digits=10, decimal_places=5, default=0)
    requests = models.PositiveIntegerField(default=0)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["provider", "day"], name="unique_provider_day")]


class ProviderCacheEntry(models.Model):
    key = models.CharField(max_length=64, unique=True)
    provider = models.CharField(max_length=32)
    payload = models.JSONField()
    fetched_at = models.DateTimeField()


class SearchRun(models.Model):
    """Private record of each search (FR-08-style reproducibility for retrieval)."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    workspace = models.ForeignKey(Workspace, on_delete=models.CASCADE, related_name="search_runs")
    query = models.CharField(max_length=300)
    source = models.CharField(max_length=32)
    filters = models.JSONField(default=dict)
    algorithm = models.CharField(max_length=64)
    status = models.CharField(max_length=16)  # ok | error
    error_code = models.CharField(max_length=64, blank=True, default="")
    result_count = models.PositiveIntegerField(default=0)
    total = models.PositiveIntegerField(null=True)
    cost_usd = models.DecimalField(max_digits=10, decimal_places=5, default=0)
    cached = models.BooleanField(default=False)
    latency_ms = models.PositiveIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)
