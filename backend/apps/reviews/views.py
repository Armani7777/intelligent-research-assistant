from django.http import HttpResponse
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import OpenApiResponse, extend_schema
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.documents.views import _filename
from apps.library import services as library

from . import serializers as s
from . import services


def _review(ws, rid):
    return s.ReviewSerializer(services.reviews_for(ws).get(pk=rid)).data


class ReviewsView(APIView):
    @extend_schema(parameters=[s.ReviewListQuery], responses={200: s.ReviewSerializer(many=True)})
    def get(self, request):
        q = s.ReviewListQuery(data=request.query_params)
        q.is_valid(raise_exception=True)
        qs = services.reviews_for(request.user.workspace).order_by("-updated_at")
        if q.validated_data.get("project"):
            qs = qs.filter(project_id=q.validated_data["project"])
        return Response(s.ReviewSerializer(qs, many=True).data)


class ProjectReviewsView(APIView):
    @extend_schema(request=s.ReviewWriteSerializer, responses={201: s.ReviewSerializer})
    def post(self, request, project_id):
        ws = request.user.workspace
        project = library.get_project(ws, project_id)
        b = s.ReviewWriteSerializer(data=request.data)
        b.is_valid(raise_exception=True)
        r = services.create_review(ws, project, dict(b.validated_data))
        return Response(_review(ws, r.pk), status=201)


class ReviewView(APIView):
    @extend_schema(responses={200: s.ReviewSerializer})
    def get(self, request, id):
        return Response(s.ReviewSerializer(services.get_review(request.user.workspace, id)).data)

    @extend_schema(request=s.ReviewWriteSerializer, responses={200: s.ReviewSerializer})
    def patch(self, request, id):
        ws = request.user.workspace
        r = services.get_review(ws, id)
        b = s.ReviewWriteSerializer(data=request.data, partial=True)
        b.is_valid(raise_exception=True)
        services.update_review(r, dict(b.validated_data))
        return Response(_review(ws, r.pk))

    @extend_schema(responses={204: None})
    def delete(self, request, id):
        services.get_review(request.user.workspace, id).delete()
        return Response(status=204)


class EntriesView(APIView):
    @extend_schema(parameters=[s.EntryQuery], responses={200: s.EntrySerializer(many=True)})
    def get(self, request, id):
        r = services.get_review(request.user.workspace, id)
        q = s.EntryQuery(data=request.query_params)
        q.is_valid(raise_exception=True)
        qs = services.entries(r, q.validated_data.get("decision"), q.validated_data.get("q"))
        return Response(s.EntrySerializer(qs, many=True).data)

    @extend_schema(request=s.AddEntriesSerializer, responses={200: s.AddEntriesResult})
    def post(self, request, id):
        ws = request.user.workspace
        r = services.get_review(ws, id)
        b = s.AddEntriesSerializer(data=request.data)
        b.is_valid(raise_exception=True)
        return Response(services.add_entries(ws, r, b.validated_data.get("item_ids"), b.validated_data["from_project"]))


class EntryView(APIView):
    @extend_schema(request=s.EntryPatchSerializer, responses={200: s.EntrySerializer})
    def patch(self, request, id):
        e = services.get_entry(request.user.workspace, id)
        b = s.EntryPatchSerializer(data=request.data)
        b.is_valid(raise_exception=True)
        services.decide(e, b.validated_data)
        return Response(s.EntrySerializer(services.entries(e.review).get(pk=e.pk)).data)

    @extend_schema(responses={204: None})
    def delete(self, request, id):
        services.get_entry(request.user.workspace, id).delete()
        return Response(status=204)


class ColumnsView(APIView):
    @extend_schema(responses={200: s.ColumnSerializer(many=True)})
    def get(self, request, id):
        r = services.get_review(request.user.workspace, id)
        return Response(s.ColumnSerializer(r.columns.all(), many=True).data)

    @extend_schema(request=s.ColumnWriteSerializer, responses={201: s.ColumnSerializer})
    def post(self, request, id):
        r = services.get_review(request.user.workspace, id)
        b = s.ColumnWriteSerializer(data=request.data)
        b.is_valid(raise_exception=True)
        return Response(s.ColumnSerializer(services.add_column(r, b.validated_data)).data, status=201)


class ColumnView(APIView):
    @extend_schema(request=s.ColumnWriteSerializer, responses={200: s.ColumnSerializer})
    def patch(self, request, id):
        c = services.get_column(request.user.workspace, id)
        b = s.ColumnWriteSerializer(data=request.data, partial=True)
        b.is_valid(raise_exception=True)
        return Response(s.ColumnSerializer(services.update_column(c, b.validated_data)).data)

    @extend_schema(responses={204: None})
    def delete(self, request, id):
        services.get_column(request.user.workspace, id).delete()
        return Response(status=204)


class CellView(APIView):
    @extend_schema(request=s.CellPutSerializer, responses={200: s.CellSerializer, 204: None})
    def put(self, request, id, column_id):
        ws = request.user.workspace
        e = services.get_entry(ws, id)
        c = services.get_column(ws, column_id)
        b = s.CellPutSerializer(data=request.data)
        b.is_valid(raise_exception=True)
        cell = services.set_cell(e, c, b.validated_data["value"], b.validated_data.get("evidence"))
        return Response(s.CellSerializer(cell).data) if cell else Response(status=204)


class ExportView(APIView):
    @extend_schema(
        parameters=[s.ExportQuery], responses={200: OpenApiResponse(response=OpenApiTypes.STR, description="text/csv")}
    )
    def get(self, request, id):
        r = services.get_review(request.user.workspace, id)
        s.ExportQuery(data=request.query_params).is_valid(raise_exception=True)
        resp = HttpResponse(services.export_csv(r), content_type="text/csv; charset=utf-8")
        resp["Content-Disposition"] = f'attachment; filename="{_filename(r.title, "csv")}"'
        resp["Cache-Control"] = "private, no-store"
        return resp
