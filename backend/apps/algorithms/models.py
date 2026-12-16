from django.db import models

from apps.accounts.models import Workspace


class AlgorithmRun(models.Model):
    """One call of a registered algorithm: enough to reproduce or audit what produced a result."""

    workspace = models.ForeignKey(Workspace, on_delete=models.CASCADE, related_name="algorithm_runs")
    capability = models.CharField(max_length=32)
    algorithm_id = models.CharField(max_length=64)
    version = models.PositiveIntegerField()
    contract_version = models.PositiveIntegerField()
    params = models.JSONField()
    corpus_snapshot = models.JSONField()
    result_count = models.PositiveIntegerField(default=0)
    latency_ms = models.PositiveIntegerField(default=0)
    error = models.CharField(max_length=300, blank=True, default="")
    # Algorithm-specific diagnostics (graph size, provider calls, parameters actually used).
    stats = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        indexes = [models.Index(fields=["workspace", "-created_at"])]


class EmbeddingCache(models.Model):
    """bge-small vectors of public paper texts (title [SEP] abstract), keyed by SHA-256 of (model revision, text).
    Holds no user text: project text is encoded per request and never stored."""

    key = models.CharField(max_length=64, primary_key=True)
    vector = models.BinaryField()  # 384 float32
    created_at = models.DateTimeField(auto_now_add=True)
