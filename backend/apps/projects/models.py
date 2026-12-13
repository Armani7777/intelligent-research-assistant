import uuid

from django.db import models

from apps.accounts.models import Workspace


class Project(models.Model):
    class Status(models.TextChoices):
        ACTIVE = "active"
        ARCHIVED = "archived"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    workspace = models.ForeignKey(Workspace, on_delete=models.CASCADE, related_name="projects")
    title = models.CharField(max_length=200)
    question = models.TextField(max_length=2000, blank=True, default="")
    description = models.TextField(max_length=10000, blank=True, default="")
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.ACTIVE)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    archived_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        indexes = [models.Index(fields=["workspace", "status", "-updated_at"])]
        constraints = [models.CheckConstraint(condition=~models.Q(title=""), name="project_title_not_empty")]

    def __str__(self) -> str:
        return self.title
