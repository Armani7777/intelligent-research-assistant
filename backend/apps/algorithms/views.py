from dataclasses import asdict

from drf_spectacular.utils import extend_schema
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.core.errors import envelope
from apps.library import services as library
from apps.papers.models import Paper
from apps.papers.providers.base import ProviderError
from apps.papers.serializers import PaperSummarySerializer

from . import registry
from . import serializers as s
from .contracts import PassageQuery, RecommendationRequest


class AlgorithmsView(APIView):
    @extend_schema(responses={200: s.AlgorithmSerializer(many=True)})
    def get(self, request):
        return Response(registry.available())


class PassagesView(APIView):
    @extend_schema(parameters=[s.PassageQuerySerializer], responses={200: s.PassageResponseSerializer})
    def get(self, request):
        ws = request.user.workspace
        q = s.PassageQuerySerializer(data=request.query_params)
        q.is_valid(raise_exception=True)
        d = q.validated_data
        if d.get("project"):
            library.get_project(ws, d["project"])
        if d.get("item"):
            library.get_item(ws, d["item"])
        req = PassageQuery(
            workspace_id=ws.id, q=d["q"], k=d["k"], project_id=d.get("project"), library_item_id=d.get("item")
        )
        reg, log, (passages, total) = registry.run("retrieval", d.get("algorithm"), ws, req, "retrieve")
        return Response(
            {
                "results": [asdict(p) for p in passages],
                "algorithm": {"id": reg.id, "version": reg.version},
                "run_id": log.id,
                "total_candidates": total,
            }
        )


class RecommendationsView(APIView):
    @extend_schema(request=s.RecommendationRequestSerializer, responses={200: s.RecommendationResponseSerializer})
    def post(self, request):
        ws = request.user.workspace
        b = s.RecommendationRequestSerializer(data=request.data)
        b.is_valid(raise_exception=True)
        d = b.validated_data
        reg = registry.resolve("recommendation", d.get("algorithm"))
        manuscript = ""
        if d.get("project_id"):
            project = library.get_project(ws, d["project_id"])
            seed_papers = list(library.items_for(ws).filter(projects=project).values_list("paper_id", flat=True))
            manuscript = "\n".join(x for x in (project.title, project.question, project.description) if x)
        else:
            items = library._owned(library.LibraryItem, ws, d["seed_item_ids"])
            seed_papers = [i.paper_id for i in items]
        manuscript_only = getattr(reg.factory, "accepts_no_seeds", False) and manuscript.strip()
        if not seed_papers and not manuscript_only:
            return Response(
                {
                    "error": {
                        "code": "validation_error",
                        "message": "Invalid input.",
                        "fields": {"seed_item_ids": ["There are no papers to use as seeds."]},
                        "request_id": getattr(request, "request_id", None),
                    }
                },
                status=400,
            )
        req = RecommendationRequest(
            workspace_id=ws.id, seed_paper_ids=tuple(sorted(seed_papers, key=str)), k=d["k"], manuscript=manuscript
        )
        try:
            reg, log, recs = registry.run("recommendation", d.get("algorithm"), ws, req, "recommend")
        except ProviderError as e:
            return Response(envelope(e.code, str(e)), status=e.status)
        papers = {
            p.id: p
            for p in Paper.objects.filter(id__in=[r.paper_id for r in recs]).prefetch_related(
                "authorships", "identifiers", "corpora"
            )
        }
        return Response(
            {
                "results": [
                    {
                        "paper": PaperSummarySerializer(papers[r.paper_id]).data,
                        "score": r.score,
                        "reasons": list(r.reasons),
                    }
                    for r in recs
                ],
                "algorithm": {"id": reg.id, "version": reg.version},
                "run_id": log.id,
                "seeds": len(seed_papers),
                "scope": getattr(reg.factory, "scope", "local-corpus"),
                "seed_warnings": getattr(log.impl, "seed_warnings", []),
            }
        )
