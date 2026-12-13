"""Project domain services. Every function takes the caller's workspace: there is no unscoped access path."""

from django.db.models import QuerySet
from django.shortcuts import get_object_or_404
from django.utils import timezone

from apps.accounts.models import Workspace

from .models import Project


def projects_for(workspace: Workspace) -> QuerySet[Project]:
    return Project.objects.filter(workspace=workspace)


def get_project(workspace: Workspace, project_id) -> Project:
    # Foreign ids raise 404 exactly like missing ids, so ids cannot be probed.
    return get_object_or_404(projects_for(workspace), pk=project_id)


def create_project(workspace: Workspace, **fields) -> Project:
    return Project.objects.create(workspace=workspace, **fields)


def archive_project(project: Project) -> Project:
    if project.status != Project.Status.ARCHIVED:
        project.status = Project.Status.ARCHIVED
        project.archived_at = timezone.now()
        project.save(update_fields=["status", "archived_at", "updated_at"])
    return project


def restore_project(project: Project) -> Project:
    if project.status != Project.Status.ACTIVE:
        project.status = Project.Status.ACTIVE
        project.archived_at = None
        project.save(update_fields=["status", "archived_at", "updated_at"])
    return project
