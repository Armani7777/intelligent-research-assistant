from django.http import FileResponse
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import OpenApiResponse, extend_schema
from rest_framework.parsers import MultiPartParser
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.library import services as library

from . import serializers as s
from . import services, storage
from .models import Highlight


class ItemFilesView(APIView):
    parser_classes = [MultiPartParser]

    @extend_schema(responses={200: s.PaperFileSerializer(many=True)})
    def get(self, request, item_id):
        item = library.get_item(request.user.workspace, item_id)
        return Response(s.PaperFileSerializer(item.files.order_by("created_at"), many=True).data)

    @extend_schema(
        request={"multipart/form-data": s.UploadSerializer},
        responses={200: s.PaperFileSerializer, 201: s.PaperFileSerializer},
    )
    def post(self, request, item_id):
        ws = request.user.workspace
        item = library.get_item(ws, item_id)
        b = s.UploadSerializer(data=request.data)
        b.is_valid(raise_exception=True)
        f, created = services.attach_pdf(ws, item, b.validated_data["file"])
        f.refresh_from_db()
        return Response(s.PaperFileSerializer(f).data, status=201 if created else 200)


class FileView(APIView):
    @extend_schema(responses={200: s.PaperFileSerializer})
    def get(self, request, id):
        return Response(s.PaperFileSerializer(services.get_file(request.user.workspace, id)).data)

    @extend_schema(responses={204: None})
    def delete(self, request, id):
        services.delete_file(services.get_file(request.user.workspace, id))
        return Response(status=204)


class FileContentView(APIView):
    @extend_schema(responses={200: OpenApiResponse(response=OpenApiTypes.BINARY, description="application/pdf")})
    def get(self, request, id):
        f = services.get_file(request.user.workspace, id)
        resp = FileResponse(storage.open_file(f.storage_key), content_type="application/pdf")
        resp["Content-Disposition"] = 'inline; filename="document.pdf"'
        resp["Content-Length"] = str(f.size_bytes)
        resp["X-Content-Type-Options"] = "nosniff"
        resp["Cache-Control"] = "private, no-store"
        resp["Content-Security-Policy"] = "sandbox"
        return resp


class ReparseView(APIView):
    @extend_schema(request=None, responses={202: s.PaperFileSerializer})
    def post(self, request, id):
        f = services.reparse(services.get_file(request.user.workspace, id))
        return Response(s.PaperFileSerializer(f).data, status=202)


class FileSearchView(APIView):
    @extend_schema(parameters=[s.FileSearchQuerySerializer], responses={200: s.FileSearchResponseSerializer})
    def get(self, request, id):
        f = services.get_file(request.user.workspace, id)
        q = s.FileSearchQuerySerializer(data=request.query_params)
        q.is_valid(raise_exception=True)
        results, total = services.search(f, q.validated_data["q"])
        return Response({"results": results, "total": total})


class HighlightsView(APIView):
    @extend_schema(responses={200: s.HighlightSerializer(many=True)})
    def get(self, request, id):
        f = services.get_file(request.user.workspace, id)
        rows = sorted(f.highlights.all(), key=lambda h: (h.page, h.rects[0][1], h.rects[0][0]))
        return Response(s.HighlightSerializer(rows, many=True).data)

    @extend_schema(request=s.HighlightSerializer, responses={201: s.HighlightSerializer})
    def post(self, request, id):
        ws = request.user.workspace
        f = services.get_file(ws, id)
        b = s.HighlightSerializer(data=request.data)
        b.is_valid(raise_exception=True)
        if f.page_count and b.validated_data["page"] > f.page_count:
            return Response(
                {
                    "error": {
                        "code": "validation_error",
                        "message": "Invalid input.",
                        "fields": {"page": [f"This file has {f.page_count} pages."]},
                        "request_id": getattr(request, "request_id", None),
                    }
                },
                status=400,
            )
        h = Highlight.objects.create(workspace=ws, file=f, **b.validated_data)
        return Response(s.HighlightSerializer(h).data, status=201)


class HighlightView(APIView):
    @extend_schema(request=s.HighlightPatchSerializer, responses={200: s.HighlightSerializer})
    def patch(self, request, id):
        h = services.get_highlight(request.user.workspace, id)
        b = s.HighlightPatchSerializer(data=request.data, partial=True)
        b.is_valid(raise_exception=True)
        for k, v in b.validated_data.items():
            setattr(h, k, v)
        h.save()
        return Response(s.HighlightSerializer(h).data)

    @extend_schema(responses={204: None})
    def delete(self, request, id):
        services.get_highlight(request.user.workspace, id).delete()
        return Response(status=204)
