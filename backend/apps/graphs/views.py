from drf_spectacular.utils import extend_schema
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.core.errors import envelope
from apps.library import services as library
from apps.papers.providers.base import ProviderError

from . import serializers as s
from . import services


def _client():
    """Seam for tests: patched to inject a recorded transport."""
    from apps.papers.providers.openalex import OpenAlexClient

    return OpenAlexClient()


class BuildView(APIView):
    @extend_schema(request=s.BuildSerializer, responses={200: s.GraphSerializer})
    def post(self, request):
        ws = request.user.workspace
        b = s.BuildSerializer(data=request.data)
        b.is_valid(raise_exception=True)
        item = library.get_item(ws, b.validated_data["seed_item_id"])
        try:
            g = services.build(ws, item, b.validated_data["direction"], b.validated_data["limit"], _client())
        except ProviderError as e:
            return Response(envelope(e.code, str(e)), status=e.status)
        return Response(s.GraphSerializer(g).data)


class GraphsView(APIView):
    @extend_schema(parameters=[s.GraphListQuery], responses={200: s.SavedGraphSummarySerializer(many=True)})
    def get(self, request):
        q = s.GraphListQuery(data=request.query_params)
        q.is_valid(raise_exception=True)
        qs = services.graphs_for(request.user.workspace).order_by("-created_at")
        if q.validated_data.get("project"):
            qs = qs.filter(project_id=q.validated_data["project"])
        return Response(s.SavedGraphSummarySerializer(qs, many=True).data)


class ProjectGraphsView(APIView):
    @extend_schema(request=s.SaveGraphSerializer, responses={201: s.SavedGraphSerializer})
    def post(self, request, project_id):
        ws = request.user.workspace
        project = library.get_project(ws, project_id)
        b = s.SaveGraphSerializer(data=request.data)
        b.is_valid(raise_exception=True)
        item = library.get_item(ws, b.validated_data["seed_item_id"])
        g = services.save_graph(ws, project, b.validated_data, item)
        return Response(_saved(ws, g), status=201)


def _saved(ws, g):
    r = services.render_saved(ws, g)
    return {
        **s.SavedGraphSummarySerializer(g).data,
        "nodes": s.GraphNodeSerializer(r["nodes"], many=True).data,
        "edges": s.GraphEdgeSerializer(r["edges"], many=True).data,
    }


class GraphView(APIView):
    @extend_schema(responses={200: s.SavedGraphSerializer})
    def get(self, request, id):
        ws = request.user.workspace
        return Response(_saved(ws, services.get_graph(ws, id)))

    @extend_schema(responses={204: None})
    def delete(self, request, id):
        services.get_graph(request.user.workspace, id).delete()
        return Response(status=204)
