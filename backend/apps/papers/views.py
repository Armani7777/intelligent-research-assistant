from django.db.models import Q
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.core.errors import envelope
from apps.library.services import library_ids_for_papers

from . import search as search_service
from .models import Paper
from .providers.base import ProviderError
from .serializers import PaperDetailSerializer, PaperSummarySerializer, SearchQuerySerializer, SearchResponseSerializer

UUID_RX = "[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}"


class PaperSearchView(APIView):
    @extend_schema(parameters=[SearchQuerySerializer], responses={200: SearchResponseSerializer})
    def get(self, request):
        qs = SearchQuerySerializer(data=request.query_params)
        qs.is_valid(raise_exception=True)
        p = dict(qs.validated_data)
        q, source, page, per_page = p.pop("q"), p.pop("source"), p.pop("page"), p.pop("per_page")
        try:
            r = search_service.search(request.user.workspace, q, source=source, page=page, per_page=per_page, **p)
        except ProviderError as e:
            return Response(envelope(e.code, str(e)), status=e.status)
        return Response(
            {
                "results": PaperSummarySerializer(
                    r.papers,
                    many=True,
                    context={"library_ids": library_ids_for_papers(request.user.workspace, [p.id for p in r.papers])},
                ).data,
                "page": page,
                "per_page": per_page,
                "total": r.total,
                "source": r.source,
                "algorithm": r.algorithm,
                "cached": r.cached,
                "cost_usd": r.cost_usd,
                "budget": r.budget,
                "search_run_id": r.run.id,
            }
        )


class PaperDetailView(APIView):
    @extend_schema(
        parameters=[OpenApiParameter("id", str, OpenApiParameter.PATH)], responses={200: PaperDetailSerializer}
    )
    def get(self, request, id):
        paper = (
            Paper.objects.filter(pk=id)
            .filter(Q(owner_workspace__isnull=True) | Q(owner_workspace=request.user.workspace))
            .prefetch_related("authorships", "identifiers", "corpora", "source_records")
            .first()
        )
        if paper is None:
            return Response(envelope("not_found", "Not found."), status=status.HTTP_404_NOT_FOUND)
        ctx = {"library_ids": library_ids_for_papers(request.user.workspace, [paper.id])}
        return Response(PaperDetailSerializer(paper, context=ctx).data)
