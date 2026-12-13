import uuid

from django.db.models import Count
from django.http import Http404, HttpResponse
from django.shortcuts import get_object_or_404
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import OpenApiResponse, extend_schema
from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView

from . import formats, services
from . import serializers as s
from .models import ImportBatch

# Collection & tag serialisation helpers ------------------------------------------------------


def _collection(c) -> dict:
    return {
        "id": c.id,
        "name": c.name,
        "parent_id": c.parent_id,
        "item_count": getattr(c, "item_count", 0),
        "created_at": c.created_at,
    }


def _opt(ws, getter, value):
    return getter(ws, value) if value else None


def _items_response(qs, page: int, per_page: int) -> dict:
    total = qs.count()
    rows = list(qs.annotate(note_count=Count("notes", distinct=True))[(page - 1) * per_page : page * per_page])
    return {
        "results": s.LibraryItemSerializer(rows, many=True).data,
        "total": total,
        "page": page,
        "per_page": per_page,
    }


class LibraryItemsView(APIView):
    @extend_schema(
        operation_id="library_items_list", parameters=[s.ItemQuerySerializer], responses={200: s.ItemListResponse}
    )
    def get(self, request):
        ws = request.user.workspace
        q = s.ItemQuerySerializer(data=request.query_params)
        q.is_valid(raise_exception=True)
        d = q.validated_data
        coll = d.get("collection")
        if coll and coll != "none":
            try:
                coll = services.get_collection(ws, uuid.UUID(coll))
            except ValueError:
                raise Http404 from None
        qs = services.filtered_items(
            ws,
            q=d.get("q"),
            status=d.get("status"),
            collection=coll,
            tag=_opt(ws, services.get_tag, d.get("tag")),
            project=_opt(ws, services.get_project, d.get("project")),
            sort=d["sort"],
        )
        return Response(_items_response(qs, d["page"], d["per_page"]))

    @extend_schema(request=s.SaveItemSerializer, responses={200: s.LibraryItemSerializer, 201: s.LibraryItemSerializer})
    def post(self, request):
        ws = request.user.workspace
        b = s.SaveItemSerializer(data=request.data)
        b.is_valid(raise_exception=True)
        d = b.validated_data
        items, created = services.save_papers(
            ws,
            [d["paper_id"]],
            project=_opt(ws, services.get_project, d.get("project_id")),
            collection=_opt(ws, services.get_collection, d.get("collection_id")),
            status=d.get("status"),
        )
        item = services.filtered_items(ws).get(pk=items[0].pk)
        return Response(s.LibraryItemSerializer(item).data, status=201 if created else 200)


class BulkSaveView(APIView):
    @extend_schema(request=s.BulkSaveSerializer, responses={200: s.BulkSaveResponse})
    def post(self, request):
        ws = request.user.workspace
        b = s.BulkSaveSerializer(data=request.data)
        b.is_valid(raise_exception=True)
        d = b.validated_data
        items, created = services.save_papers(
            ws,
            d["paper_ids"],
            project=_opt(ws, services.get_project, d.get("project_id")),
            collection=_opt(ws, services.get_collection, d.get("collection_id")),
        )
        return Response({"saved": len(items), "created": created, "item_ids": [i.id for i in items]})


class LibraryItemView(APIView):
    @extend_schema(responses={200: s.LibraryItemSerializer})
    def get(self, request, id):
        services.get_item(request.user.workspace, id)
        item = services.filtered_items(request.user.workspace).get(pk=id)
        return Response(s.LibraryItemSerializer(item).data)

    @extend_schema(request=s.ItemPatchSerializer, responses={200: s.LibraryItemSerializer})
    def patch(self, request, id):
        ws = request.user.workspace
        item = services.get_item(ws, id)
        b = s.ItemPatchSerializer(data=request.data, partial=True)
        b.is_valid(raise_exception=True)
        services.update_item(ws, item, b.validated_data)
        return Response(s.LibraryItemSerializer(services.filtered_items(ws).get(pk=id)).data)

    @extend_schema(responses={204: None})
    def delete(self, request, id):
        services.delete_item(services.get_item(request.user.workspace, id))
        return Response(status=status.HTTP_204_NO_CONTENT)


class BulkActionView(APIView):
    @extend_schema(request=s.BulkActionSerializer, responses={200: s.CountResponse})
    def post(self, request):
        b = s.BulkActionSerializer(data=request.data)
        b.is_valid(raise_exception=True)
        d = b.validated_data
        if d["action"] not in ("delete",) and not d["value"]:
            return Response(
                {
                    "error": {
                        "code": "validation_error",
                        "message": "Invalid input.",
                        "fields": {"value": ["This field is required for this action."]},
                        "request_id": getattr(request, "request_id", None),
                    }
                },
                status=400,
            )
        value = d["value"]
        if d["action"] in (
            "remove_tag",
            "add_to_collection",
            "remove_from_collection",
            "add_to_project",
            "remove_from_project",
        ):
            try:
                value = uuid.UUID(value)
            except ValueError:
                raise Http404 from None
        n = services.bulk(request.user.workspace, d["item_ids"], d["action"], value)
        return Response({"affected": n})


class SummaryView(APIView):
    @extend_schema(responses={200: s.SummarySerializer})
    def get(self, request):
        return Response(services.summary(request.user.workspace))


class CollectionsView(APIView):
    @extend_schema(responses={200: s.CollectionSerializer(many=True)})
    def get(self, request):
        return Response([_collection(c) for c in services.collections_with_counts(request.user.workspace)])

    @extend_schema(request=s.CollectionSerializer, responses={201: s.CollectionSerializer})
    def post(self, request):
        b = s.CollectionSerializer(data=request.data)
        b.is_valid(raise_exception=True)
        c = services.save_collection(request.user.workspace, None, b.validated_data)
        return Response(_collection(c), status=201)


class CollectionView(APIView):
    @extend_schema(request=s.CollectionPatchSerializer, responses={200: s.CollectionSerializer})
    def patch(self, request, id):
        ws = request.user.workspace
        c = services.get_collection(ws, id)
        b = s.CollectionPatchSerializer(data=request.data, partial=True)
        b.is_valid(raise_exception=True)
        c = services.save_collection(ws, c, b.validated_data)
        return Response(_collection(services.collections_with_counts(ws).get(pk=c.pk)))

    @extend_schema(responses={204: None})
    def delete(self, request, id):
        # Items stay in the library; only the grouping (and its sub-collections) is removed.
        services.get_collection(request.user.workspace, id).delete()
        return Response(status=204)


class TagsView(APIView):
    @extend_schema(responses={200: s.TagSerializer(many=True)})
    def get(self, request):
        tags = services.tags_with_counts(request.user.workspace)
        return Response([{"id": t.id, "name": t.name, "item_count": t.item_count} for t in tags])


class TagView(APIView):
    @extend_schema(responses={204: None})
    def delete(self, request, id):
        services.get_tag(request.user.workspace, id).delete()
        return Response(status=204)


class NotesView(APIView):
    @extend_schema(parameters=[s.NoteQuerySerializer], responses={200: s.NoteSerializer(many=True)})
    def get(self, request):
        ws = request.user.workspace
        q = s.NoteQuerySerializer(data=request.query_params)
        q.is_valid(raise_exception=True)
        d = q.validated_data
        notes = services.notes_for(
            ws,
            project=_opt(ws, services.get_project, d.get("project")),
            item=_opt(ws, services.get_item, d.get("library_item")),
        )
        return Response(s.NoteSerializer(notes[:500], many=True).data)

    @extend_schema(request=s.NoteSerializer, responses={201: s.NoteSerializer})
    def post(self, request):
        b = s.NoteSerializer(data=request.data)
        b.is_valid(raise_exception=True)
        n = services.save_note(request.user.workspace, None, b.validated_data)
        return Response(s.NoteSerializer(n).data, status=201)


class NoteView(APIView):
    @extend_schema(responses={200: s.NoteSerializer})
    def get(self, request, id):
        return Response(s.NoteSerializer(services.get_note(request.user.workspace, id)).data)

    @extend_schema(request=s.NotePatchSerializer, responses={200: s.NoteSerializer})
    def patch(self, request, id):
        ws = request.user.workspace
        n = services.get_note(ws, id)
        b = s.NotePatchSerializer(data=request.data, partial=True)
        b.is_valid(raise_exception=True)
        if "body" in b.validated_data and not b.validated_data["body"].strip():
            b.validated_data.pop("body")
        return Response(s.NoteSerializer(services.save_note(ws, n, b.validated_data)).data)

    @extend_schema(responses={204: None})
    def delete(self, request, id):
        services.get_note(request.user.workspace, id).delete()
        return Response(status=204)


def _preview(batch: ImportBatch) -> dict:
    return {
        "id": batch.id,
        "format": batch.format,
        "filename": batch.filename,
        "counts": services.counts(batch.entries),
        "entries": batch.entries,
    }


class ImportPreviewView(APIView):
    @extend_schema(request=s.ImportPreviewRequest, responses={201: s.ImportPreviewResponse})
    def post(self, request):
        b = s.ImportPreviewRequest(data=request.data)
        b.is_valid(raise_exception=True)
        d = b.validated_data
        batch = services.preview_import(request.user.workspace, d["format"], d["filename"], d["content"])
        return Response(_preview(batch), status=201)


class ImportCommitView(APIView):
    @extend_schema(request=s.ImportCommitRequest, responses={200: s.ImportReport})
    def post(self, request, id):
        ws = request.user.workspace
        batch = get_object_or_404(ImportBatch.objects.filter(workspace=ws), pk=id)
        b = s.ImportCommitRequest(data=request.data)
        b.is_valid(raise_exception=True)
        d = b.validated_data
        report = services.commit_import(
            ws,
            batch,
            skip=d["skip"],
            project=_opt(ws, services.get_project, d.get("project_id")),
            collection=_opt(ws, services.get_collection, d.get("collection_id")),
        )
        return Response(report)


EXPORT = {
    "bibtex": (formats.to_bibtex, "application/x-bibtex; charset=utf-8", "bib"),
    "ris": (formats.to_ris, "application/x-research-info-systems; charset=utf-8", "ris"),
    "csv": (formats.to_csv, "text/csv; charset=utf-8", "csv"),
}


class ExportView(APIView):
    @extend_schema(
        parameters=[s.ExportQuerySerializer],
        responses={200: OpenApiResponse(response=OpenApiTypes.BINARY, description="Reference file")},
    )
    def get(self, request):
        ws = request.user.workspace
        q = s.ExportQuerySerializer(data=request.query_params)
        q.is_valid(raise_exception=True)
        d = q.validated_data
        qs = services.filtered_items(
            ws,
            collection=_opt(ws, services.get_collection, d.get("collection")),
            tag=_opt(ws, services.get_tag, d.get("tag")),
            project=_opt(ws, services.get_project, d.get("project")),
            sort="title",
        )
        if d.get("ids"):
            try:
                ids = [uuid.UUID(x.strip()) for x in d["ids"].split(",") if x.strip()]
            except ValueError:
                raise Http404 from None
            services._owned(services.LibraryItem, ws, ids)
            qs = qs.filter(pk__in=ids)
        fn, ctype, ext = EXPORT[d["format"]]
        resp = HttpResponse(fn(services.export_records(qs)), content_type=ctype)
        resp["Content-Disposition"] = f'attachment; filename="library.{ext}"'
        resp["X-Content-Type-Options"] = "nosniff"
        return resp
