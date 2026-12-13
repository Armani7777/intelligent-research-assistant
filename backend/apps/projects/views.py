from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import mixins, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from apps.core.pagination import UpdatedCursorPagination

from . import services
from .models import Project
from .serializers import ProjectSerializer


class ProjectViewSet(
    mixins.CreateModelMixin,
    mixins.ListModelMixin,
    mixins.RetrieveModelMixin,
    mixins.UpdateModelMixin,
    viewsets.GenericViewSet,
):
    serializer_class = ProjectSerializer
    pagination_class = UpdatedCursorPagination
    http_method_names = ["get", "post", "patch", "head", "options"]
    lookup_value_regex = "[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}"

    def get_queryset(self):
        qs = services.projects_for(self.request.user.workspace)
        if self.action == "list":
            status = self.request.query_params.get("status", Project.Status.ACTIVE)
            if status not in Project.Status.values:
                status = Project.Status.ACTIVE
            qs = qs.filter(status=status)
        return qs

    def get_object(self):
        return services.get_project(self.request.user.workspace, self.kwargs["pk"])

    def perform_create(self, serializer):
        serializer.instance = services.create_project(self.request.user.workspace, **serializer.validated_data)

    @extend_schema(parameters=[OpenApiParameter("status", enum=Project.Status.values, required=False)])
    def list(self, request, *args, **kwargs):
        return super().list(request, *args, **kwargs)

    @extend_schema(request=None, responses=ProjectSerializer)
    @action(detail=True, methods=["post"])
    def archive(self, request, pk=None):
        return Response(ProjectSerializer(services.archive_project(self.get_object())).data)

    @extend_schema(request=None, responses=ProjectSerializer)
    @action(detail=True, methods=["post"])
    def restore(self, request, pk=None):
        return Response(ProjectSerializer(services.restore_project(self.get_object())).data)
