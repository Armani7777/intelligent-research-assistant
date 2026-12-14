import re
import unicodedata

from django.http import HttpResponse
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import OpenApiResponse, extend_schema
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.core.errors import envelope
from apps.library import services as library

from . import serializers as s
from . import services
from .models import Snapshot


def _conflict(current: int) -> Response:
    return Response(
        envelope(
            "revision_conflict",
            "This document was changed somewhere else since you opened it.",
            {"current_revision": [str(current)]},
        ),
        status=409,
    )


class DocumentsView(APIView):
    @extend_schema(parameters=[s.DocumentListQuerySerializer], responses={200: s.DocumentSummarySerializer(many=True)})
    def get(self, request):
        q = s.DocumentListQuerySerializer(data=request.query_params)
        q.is_valid(raise_exception=True)
        qs = services.documents_for(request.user.workspace).order_by("-updated_at")
        if q.validated_data.get("project"):
            qs = qs.filter(project_id=q.validated_data["project"])
        return Response(s.DocumentSummarySerializer(qs, many=True).data)


class ProjectDocumentsView(APIView):
    @extend_schema(request=s.DocumentCreateSerializer, responses={201: s.DocumentSerializer})
    def post(self, request, project_id):
        ws = request.user.workspace
        project = library.get_project(ws, project_id)
        b = s.DocumentCreateSerializer(data=request.data)
        b.is_valid(raise_exception=True)
        doc = services.create_document(ws, project, b.validated_data["title"], b.validated_data["citation_style"])
        return Response(s.DocumentSerializer(services.get_document(ws, doc.pk)).data, status=201)


class DocumentView(APIView):
    @extend_schema(responses={200: s.DocumentSerializer})
    def get(self, request, id):
        return Response(s.DocumentSerializer(services.get_document(request.user.workspace, id)).data)

    @extend_schema(request=s.DocumentPatchSerializer, responses={200: s.DocumentSummarySerializer})
    def patch(self, request, id):
        ws = request.user.workspace
        doc = services.get_document(ws, id)
        b = s.DocumentPatchSerializer(data=request.data)
        b.is_valid(raise_exception=True)
        d = b.validated_data
        if d.pop("keep_mine") and doc.revision == d["base_revision"]:
            services.keep_mine_snapshot(doc)
        try:
            doc = services.save(ws, doc, d.pop("base_revision"), d)
        except services.RevisionConflict as e:
            return _conflict(e.current)
        return Response(s.DocumentSummarySerializer(doc).data)

    @extend_schema(responses={204: None})
    def delete(self, request, id):
        services.get_document(request.user.workspace, id).delete()
        return Response(status=204)


class SnapshotsView(APIView):
    @extend_schema(responses={200: s.SnapshotSerializer(many=True)})
    def get(self, request, id):
        doc = services.get_document(request.user.workspace, id)
        return Response(s.SnapshotSerializer(Snapshot.objects.filter(document=doc).defer("content"), many=True).data)

    @extend_schema(request=s.SnapshotCreateSerializer, responses={201: s.SnapshotSerializer})
    def post(self, request, id):
        doc = services.get_document(request.user.workspace, id)
        b = s.SnapshotCreateSerializer(data=request.data)
        b.is_valid(raise_exception=True)
        return Response(s.SnapshotSerializer(services.manual_snapshot(doc, b.validated_data["label"])).data, status=201)


class SnapshotView(APIView):
    @extend_schema(responses={200: s.SnapshotDetailSerializer})
    def get(self, request, id):
        return Response(s.SnapshotDetailSerializer(services.get_snapshot(request.user.workspace, id)).data)


class RestoreView(APIView):
    @extend_schema(request=s.RestoreSerializer, responses={200: s.DocumentSerializer})
    def post(self, request, id):
        ws = request.user.workspace
        snap = services.get_snapshot(ws, id)
        b = s.RestoreSerializer(data=request.data)
        b.is_valid(raise_exception=True)
        try:
            doc = services.restore(ws, snap, b.validated_data["base_revision"])
        except services.RevisionConflict as e:
            return _conflict(e.current)
        return Response(s.DocumentSerializer(doc).data)


class BibliographyView(APIView):
    @extend_schema(parameters=[s.StyleQuerySerializer], responses={200: s.BibliographySerializer})
    def get(self, request, id):
        ws = request.user.workspace
        doc = services.get_document(ws, id)
        q = s.StyleQuerySerializer(data=request.query_params)
        q.is_valid(raise_exception=True)
        return Response(services.bibliography(ws, doc, q.validated_data.get("style") or doc.citation_style))


def _filename(title: str, ext: str) -> str:
    base = unicodedata.normalize("NFKD", title).encode("ascii", "ignore").decode()
    base = re.sub(r"[^A-Za-z0-9]+", "-", base).strip("-").lower()[:80] or "document"
    return f"{base}.{ext}"


class ExportView(APIView):
    @extend_schema(
        parameters=[s.ExportQuerySerializer],
        responses={
            200: OpenApiResponse(response=OpenApiTypes.STR, description="text/markdown or text/html attachment")
        },
    )
    def get(self, request, id):
        ws = request.user.workspace
        doc = services.get_document(ws, id)
        q = s.ExportQuerySerializer(data=request.query_params)
        q.is_valid(raise_exception=True)
        fmt = q.validated_data["format"]
        body = services.export(ws, doc, fmt, q.validated_data.get("style") or doc.citation_style)
        ctype, ext = ("text/markdown", "md") if fmt == "markdown" else ("text/html", "html")
        resp = HttpResponse(body, content_type=f"{ctype}; charset=utf-8")
        resp["Content-Disposition"] = f'attachment; filename="{_filename(doc.title, ext)}"'
        resp["X-Content-Type-Options"] = "nosniff"
        resp["Cache-Control"] = "private, no-store"
        return resp


class CitationMetadataView(APIView):
    def _item(self, request, item_id):
        from apps.library.models import LibraryItem

        library.get_item(request.user.workspace, item_id)
        return (
            LibraryItem.objects.select_related("paper", "citation_metadata")
            .prefetch_related("paper__authorships", "paper__identifiers")
            .get(pk=item_id)
        )

    @extend_schema(responses={200: s.CitationMetadataSerializer})
    def get(self, request, item_id):
        return Response(services.citation_metadata(self._item(request, item_id)))

    @extend_schema(request=s.CitationMetadataPutSerializer, responses={200: s.CitationMetadataSerializer})
    def put(self, request, item_id):
        item = self._item(request, item_id)
        b = s.CitationMetadataPutSerializer(data=request.data)
        b.is_valid(raise_exception=True)
        return Response(services.set_citation_metadata(item, b.validated_data["overrides"]))
