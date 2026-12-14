"""Grounded assistant: consent, conversations and answered questions with their sources and cost."""

import uuid

from django.db import models

from apps.accounts.models import Workspace
from apps.projects.models import Project


class AIConsent(models.Model):
    workspace = models.ForeignKey(Workspace, on_delete=models.CASCADE, related_name="ai_consents")
    provider = models.CharField(max_length=32)
    accepted_at = models.DateTimeField()
    revoked_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["workspace", "provider"], name="one_consent_per_provider")]


class Conversation(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    workspace = models.ForeignKey(Workspace, on_delete=models.CASCADE, related_name="conversations")
    project = models.ForeignKey(Project, on_delete=models.CASCADE, null=True, blank=True, related_name="conversations")
    title = models.CharField(max_length=200, default="New conversation")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)


class AssistantMessage(models.Model):
    class Status(models.TextChoices):
        PENDING = "pending"
        ANSWERED = "answered"
        INSUFFICIENT = "insufficient_evidence"
        REFUSED = "refused"
        ERROR = "error"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    conversation = models.ForeignKey(Conversation, on_delete=models.CASCADE, related_name="messages")
    question = models.TextField(max_length=2000)
    scope = models.JSONField(default=dict)
    status = models.CharField(max_length=24, choices=Status.choices, default=Status.PENDING)
    answer = models.JSONField(default=list)
    sources = models.JSONField(default=list)
    provider = models.CharField(max_length=32, default="none")
    model = models.CharField(max_length=64, blank=True, default="")
    prompt_version = models.CharField(max_length=32, default="")
    input_tokens = models.PositiveIntegerField(default=0)
    output_tokens = models.PositiveIntegerField(default=0)
    # While pending, cost_usd holds the reservation (worst case); afterwards the actual cost.
    cost_usd = models.DecimalField(max_digits=10, decimal_places=6, default=0)
    request_id = models.CharField(max_length=128, blank=True, default="")
    error = models.TextField(blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        indexes = [models.Index(fields=["created_at"])]
